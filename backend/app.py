"""Local ImageGen server: serves the UI and the local generation API."""
from __future__ import annotations

import io
import logging
import random
import re
import subprocess
import sys
import threading
import webbrowser
from urllib.parse import urlsplit

from fastapi import Body, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError

from chat import MAX_IMAGES as MAX_CHAT_IMAGES, MAX_SIDE as CHAT_SIDE, ChatService, make_chat
from config import ROOT, env_flag, load_config
from engine import BaseEngine, EngineError, make_engine
from jobs import Job, JobQueue
from library import ModelLibrary

MAX_IMAGES = 10
MAX_UPLOAD = 50 * 1024 * 1024
MAX_INPUT_SIDE = 2048
MAX_SEED = 2**32 - 1
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def read_image(data: bytes, max_side: int) -> Image.Image:
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        img = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as err:
        raise EngineError("bad_image") from err
    if img.mode == "RGBA":
        # ComfyUI drops alpha on load, which would expose hidden colours; put it on white instead
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img).convert("RGB")
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return img


def read_uploads(uploads: list[UploadFile], max_side: int) -> list[Image.Image]:
    pictures = []
    for upload in uploads:
        data = upload.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise EngineError("image_too_big")
        pictures.append(read_image(data, max_side))
    return pictures


def fit_size(img: Image.Image, max_side: int) -> tuple[int, int]:
    """Output size with the proportions of `img`: longest side max_side, multiples of 32."""
    scale = max_side / max(img.size)
    width, height = (max(256, round(side * scale / 32) * 32) for side in img.size)
    return width, height


def reveal(path: str) -> None:
    """Show a file in Windows Explorer."""
    subprocess.Popen(f'explorer /select,"{path}"')


def create_app(cfg: dict, engine: BaseEngine | None = None, library: ModelLibrary | None = None,
               chat: ChatService | None = None) -> FastAPI:
    app = FastAPI(title="Local ImageGen", docs_url=None, redoc_url=None, openapi_url=None)
    library = library or ModelLibrary(cfg["data_dir"], cfg["comfy_dir"], ollama_url=cfg["ollama_url"])
    engine = engine or make_engine(cfg, library)
    app.state.library = library
    jobs = JobQueue(engine, cfg["output_dir"])
    app.state.jobs = jobs
    chat = chat or make_chat(cfg, engine.release)
    app.state.chat = chat

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        """Other websites open in the browser must not be able to drive this server."""
        origin = request.headers.get("origin")
        if request.url.hostname not in LOCAL_HOSTS or (
            origin and urlsplit(origin).netloc != request.headers.get("host")
        ):
            return JSONResponse({"error": {"code": "forbidden", "detail": ""}}, 403)
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.exception_handler(EngineError)
    async def engine_error(_: Request, err: EngineError):
        return JSONResponse({"error": err.as_dict()}, 400)

    @app.get("/api/status")
    def status():
        return {
            **engine.status(),
            "engine": engine.name,
            "models": engine.models(),
            "queue": len(jobs.active()),
            "steps": cfg["steps"],
            "active": library.settings["model"],
            "scan": library.status(),
            "can_reveal": sys.platform == "win32",
        }

    @app.post("/api/generate")
    def generate(
        prompt: str = Form(""),
        model: str = Form(""),
        images: list[UploadFile] = File([]),
        width: int = Form(0),
        height: int = Form(0),
        steps: int = Form(0),
        seed: str = Form(""),
        variants: int = Form(1),
    ):
        seed = seed.strip()
        auto = not (width or height)
        if not prompt.strip():
            raise EngineError("no_prompt")
        if not model:
            raise EngineError("no_model")
        if len(images) > MAX_IMAGES:
            raise EngineError("too_many_images", str(MAX_IMAGES))
        if (
            not 0 <= steps <= 150
            or variants not in (1, 2, 4)
            or not (auto or all(256 <= v <= 2752 and v % 16 == 0 for v in (width, height)))
            or (seed and not (re.fullmatch(r"[0-9]{1,10}", seed) and int(seed) <= MAX_SEED))
        ):
            raise EngineError("bad_settings")
        info = engine.check(model, len(images))
        steps = info.get("fixed_steps") or steps or info.get("steps") or cfg["steps"]

        if chat.busy():
            raise EngineError("chat_busy")
        pictures = read_uploads(images, MAX_INPUT_SIDE)
        if auto:
            width, height = (
                fit_size(pictures[0], cfg["max_input_side"]) if pictures
                else info.get("size") or (cfg["default_width"], cfg["default_height"])
            )
        chat.unload()  # the image model needs the video memory
        return jobs.submit(Job(
            prompt=prompt.strip(), model=model, images=pictures, width=width, height=height, steps=steps,
            seed=int(seed) if seed else random.randrange(MAX_SEED), variants=variants, auto_size=auto,
        )).public()

    def find(job_id: str) -> Job:
        job = jobs.jobs.get(job_id)
        if job is None:
            raise EngineError("unknown_job")
        return job

    @app.get("/api/jobs")
    def active_jobs():
        return [j.public() for j in jobs.active()]

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        return find(job_id).public()

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel(job_id: str):
        job = find(job_id)
        job.cancel.set()
        return job.public()

    # ---- models on disk ----
    @app.get("/api/models")
    def list_models():
        items = [{k: v for k, v in i.items() if k != "mtime"} for i in engine.annotate(library.items)]
        return {"items": items, "folders": library.settings["folders"], "scan": library.status()}

    @app.post("/api/models/scan")
    def start_scan():
        library.start()
        return library.status()

    @app.get("/api/models/scan/status")
    def scan_status():
        return library.status()

    @app.post("/api/models/scan/cancel")
    def cancel_scan():
        library.cancel()
        return library.status()

    @app.post("/api/models/folders")
    def folders(path: str = Body(), remove: bool = Body(False)):
        library.change_folder(path, remove)
        library.start(search_disks=False)
        return {"folders": library.settings["folders"], "scan": library.status()}

    @app.post("/api/models/select")
    def select(model: str = Body(embed=True)):
        if model not in {m["id"] for m in engine.models()}:
            raise EngineError("unknown_model", model)
        library.settings["model"] = model
        library.save_settings()
        return {"active": model}

    @app.post("/api/models/reveal")
    def show_in_folder(id: str = Body(embed=True)):
        item = next((i for i in library.items if i["id"] == id and i["path"]), None)
        if item is None or sys.platform != "win32":
            raise EngineError("unknown_model")
        reveal(item["path"])
        return {}

    # ---- chat ----
    def not_generating() -> None:
        if jobs.active():
            raise EngineError("image_busy")

    @app.get("/api/chat/models")
    def chat_models():
        return chat.models()

    @app.get("/api/chats")
    def chats():
        return chat.list()

    @app.post("/api/chats/send")
    def chat_send(chat_id: str = Form(""), model: str = Form(""), text: str = Form(""),
                  images: list[UploadFile] = File([])):
        not_generating()
        if len(images) > MAX_CHAT_IMAGES:
            raise EngineError("too_many_images", str(MAX_CHAT_IMAGES))
        return chat.send(chat_id, model, text, read_uploads(images, CHAT_SIDE))

    @app.get("/api/chats/{chat_id}")
    def chat_get(chat_id: str):
        return chat.get(chat_id)

    @app.delete("/api/chats/{chat_id}")
    def chat_delete(chat_id: str):
        chat.delete(chat_id)
        return {}

    @app.post("/api/chats/{chat_id}/retry")
    def chat_retry(chat_id: str, model: str = Body(embed=True)):
        not_generating()
        return chat.retry(chat_id, model)

    @app.post("/api/chats/{chat_id}/stop")
    def chat_stop(chat_id: str):
        chat.stop(chat_id)
        return chat.get(chat_id)

    @app.post("/api/chats/{chat_id}/rename")
    def chat_rename(chat_id: str, title: str = Body(embed=True)):
        chat.rename(chat_id, title)
        return {}

    @app.get("/api/chats/{chat_id}/images/{name}")
    def chat_image(chat_id: str, name: str):
        path = chat.image_path(chat_id, name)
        if path is None:
            return JSONResponse({"error": {"code": "not_found", "detail": ""}}, 404)
        return FileResponse(path, media_type="image/jpeg")

    @app.get("/api/gallery")
    def gallery():
        return jobs.gallery()

    @app.get("/api/images/{name}")
    def image(name: str):
        path = jobs.out / name
        if not re.fullmatch(r"[\w-]+\.png", name) or not path.is_file():
            return JSONResponse({"error": {"code": "not_found", "detail": ""}}, 404)
        return FileResponse(path, media_type="image/png")

    app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True))
    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    cfg = load_config()
    app = create_app(cfg)
    app.state.library.start(search_disks=False)  # quick refresh; searches the disks only the first time
    if not env_flag("NO_BROWSER"):
        timer = threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{cfg['port']}"])
        timer.daemon = True
        timer.start()
    uvicorn.run(app, host=cfg["host"], port=int(cfg["port"]), log_level="warning")


if __name__ == "__main__":
    main()
