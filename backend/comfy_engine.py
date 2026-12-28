"""ComfyUI client. Offers models found on disk that have a template, plus each workflows/*.json file."""
from __future__ import annotations

import io
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import websocket
from PIL import Image

import comfy_graph
import templates
from engine import BaseEngine, EngineError, GenRequest, JobCancelled


class ComfyEngine(BaseEngine):
    name = "comfyui"

    def __init__(self, url: str, workflow_dir: str, library=None, max_side: int = 1024, poll: float = 1.0):
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("comfy_url must be a local http address such as http://127.0.0.1:8188")
        self.url = url.rstrip("/")
        self.dir = Path(workflow_dir)
        self.library = library
        self.max_side = max_side
        self.poll = poll
        self.client_id = uuid.uuid4().hex
        # trust_env=False: a system proxy must never see local traffic
        self.http = httpx.Client(base_url=self.url, timeout=60, trust_env=False)
        self.last_model: str | None = None

    # ---- models ----
    def _load(self, model: str) -> dict:
        path = next((p for p in self.dir.glob("*.json") if p.stem == model), None)
        if path is None:
            raise EngineError("unknown_model", model)
        try:
            wf = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as err:
            raise EngineError("workflow_invalid", str(err)) from err
        comfy_graph.validate(wf)
        return wf

    def _found(self) -> list[dict]:
        return self.library.items if self.library else []

    def annotate(self, items: list[dict]) -> list[dict]:
        used = {}
        for path in self.dir.glob("*.json"):
            try:
                names = comfy_graph.file_names(self._load(path.stem))
            except EngineError:
                continue
            for name in names:
                used.setdefault(name, path.stem)
        out = []
        for item in items:
            plan, reason = templates.plan(item, items)
            stem = used.get(Path(item["path"]).name) if item["source"] == "comfyui" else None
            main = item["kind"] in ("diffusion", "checkpoint")
            model = templates.model_id(item) if plan else stem if main and stem else ""
            out.append({**item, "runnable": bool(model), "model": model, "reason": None if model else reason})
        return out

    def models(self) -> list[dict]:
        items = self._found()
        found = [templates.describe(item, plan) for item in items if (plan := templates.plan(item, items)[0])]
        for path in sorted(self.dir.glob("*.json")):
            info = {"id": path.stem, "name": path.stem, "min_images": 0, "max_images": 0, "error": None}
            try:
                info["min_images"], info["max_images"] = comfy_graph.image_range(self._load(path.stem))
            except EngineError as err:
                info["error"] = err.as_dict()
            found.append(info)
        return found

    def status(self) -> dict:
        try:
            self.http.get("/system_stats", timeout=2).raise_for_status()
            return {"ready": True, "error": None}
        except httpx.HTTPError:
            return {"ready": False, "error": {"code": "comfy_offline", "detail": self.url}}

    # ---- generation ----
    def generate(self, req: GenRequest, progress, cancelled) -> Image.Image:
        try:
            return self._generate(req, progress, cancelled)
        except httpx.HTTPStatusError as err:
            raise EngineError("comfy_error", f"HTTP {err.response.status_code}: {err.response.text[:500]}") from err
        except httpx.HTTPError as err:
            raise EngineError("comfy_offline", str(err)) from err

    def _free_previous(self, model: str) -> None:
        """Only one model fits in VRAM: unload the old one when the user switches."""
        if self.last_model not in (None, model):
            self.http.post("/free", json={"unload_models": True, "free_memory": True})
        self.last_model = model

    def release(self) -> None:
        if self.last_model is not None:
            self.last_model = None
            try:
                self.http.post("/free", json={"unload_models": True, "free_memory": True}, timeout=10)
            except httpx.HTTPError:
                pass  # ComfyUI was closed, so its memory is free already

    def _generate(self, req: GenRequest, progress, cancelled) -> Image.Image:
        plan = None
        if req.model.startswith(templates.PREFIX):
            items = self._found()
            item = next((i for i in items if templates.model_id(i) == req.model), None)
            plan = templates.plan(item, items)[0] if item else None
            if plan is None:
                raise EngineError("unknown_model", req.model)
            wf = templates.build(plan, edit=req.auto_size and bool(req.images))
        else:
            wf = self._load(req.model)
        keep_size = plan and plan["manifest"].get("keeps_input_size")
        prompt = templates.tag_images(req.prompt, plan, len(req.images))
        self._free_previous(req.model)
        names = [self._upload(img if keep_size else _shrink(img, self.max_side)) for img in req.images]
        graph = comfy_graph.fill(wf, prompt, names, req.seed, req.steps, req.width, req.height)
        sock = self._connect()
        try:
            res = self.http.post("/prompt", json={"prompt": graph, "client_id": self.client_id})
            if res.status_code == 400:
                if missing := _missing_node(res):
                    raise EngineError("missing_node", missing)
                raise EngineError("comfy_rejected", _rejection(res))
            res.raise_for_status()
            entry = self._wait(res.json()["prompt_id"], sock, progress, cancelled)
        finally:
            if sock:
                sock.close()
        return self._fetch(entry)

    def _upload(self, img: Image.Image) -> str:
        buf = io.BytesIO()
        img.save(buf, "PNG")
        res = self.http.post(
            "/upload/image",
            files={"image": (f"imagegen_{uuid.uuid4().hex}.png", buf.getvalue(), "image/png")},
            data={"overwrite": "true"},
        )
        res.raise_for_status()
        info = res.json()
        return f"{info['subfolder']}/{info['name']}" if info.get("subfolder") else info["name"]

    def _connect(self):
        """Progress socket; generation still works by polling without it."""
        try:
            return websocket.create_connection(
                f"{self.url.replace('http', 'ws', 1)}/ws?clientId={self.client_id}",
                timeout=self.poll,
                http_no_proxy=["127.0.0.1", "localhost", "::1"],
            )
        except (OSError, websocket.WebSocketException):
            return None

    def _wait(self, prompt_id: str, sock, progress, cancelled) -> dict:
        next_poll = 0.0
        missing = 0
        while True:
            if cancelled():
                self._cancel(prompt_id)
                raise JobCancelled
            if time.monotonic() >= next_poll:
                next_poll = time.monotonic() + self.poll
                entry = self.http.get(f"/history/{prompt_id}").json().get(prompt_id)
                if entry:
                    _raise_on_error(entry)
                    return entry
                missing = 0 if self._queue_state(prompt_id) else missing + 1
                if missing >= 5:
                    raise EngineError("comfy_lost")
            if sock is None:
                time.sleep(self.poll / 4)
                continue
            try:
                raw = sock.recv()
            except websocket.WebSocketTimeoutException:
                continue
            except (OSError, websocket.WebSocketException):
                sock = None
                continue
            if not isinstance(raw, str) or not raw:
                continue  # binary previews
            msg = json.loads(raw)
            data = msg.get("data") or {}
            if msg.get("type") == "progress" and data.get("prompt_id", prompt_id) == prompt_id:
                progress(int(data["value"]), int(data["max"]))

    def _queue_state(self, prompt_id: str) -> str | None:
        queue = self.http.get("/queue").json()
        for key in ("queue_running", "queue_pending"):
            if any(prompt_id in item for item in queue.get(key, [])):
                return key
        return None

    def _cancel(self, prompt_id: str) -> None:
        self.http.post("/queue", json={"delete": [prompt_id]})
        # only interrupt our own prompt, never something started in ComfyUI itself
        if self._queue_state(prompt_id) == "queue_running":
            self.http.post("/interrupt", json={"prompt_id": prompt_id})

    def _fetch(self, entry: dict) -> Image.Image:
        images = [i for out in entry.get("outputs", {}).values() for i in out.get("images", [])]
        images.sort(key=lambda i: i.get("type") != "output")
        if not images:
            raise EngineError("comfy_no_image")
        ref = images[0]
        res = self.http.get("/view", params={k: ref.get(k, "") for k in ("filename", "subfolder", "type")})
        res.raise_for_status()
        img = Image.open(io.BytesIO(res.content))
        img.load()
        return img


def _shrink(img: Image.Image, side: int) -> Image.Image:
    small = img.copy()
    small.thumbnail((side, side), Image.Resampling.LANCZOS)
    return small


def _missing_node(res: httpx.Response) -> str:
    try:
        error = res.json()["error"]
        if error["type"] != "missing_node_type":
            return ""
        return str((error.get("extra_info") or {}).get("class_type") or error.get("message"))
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""


def _rejection(res: httpx.Response) -> str:
    try:
        body = res.json()
        lines = [body["error"]["message"]]
        for node in (body.get("node_errors") or {}).values():
            lines += [f"{node.get('class_type')}: {e.get('message')} {e.get('details', '')}" for e in node["errors"]]
        return "\n".join(lines)[:1000]
    except (ValueError, KeyError, TypeError, AttributeError):
        return res.text[:500]


def _raise_on_error(entry: dict) -> None:
    status = entry.get("status") or {}
    if status.get("status_str") != "error":
        return
    for kind, data in status.get("messages", []):
        if kind == "execution_interrupted":
            raise EngineError("comfy_interrupted")
        if kind == "execution_error":
            text = str(data.get("exception_message", ""))
            memory = "out of memory" in text.lower() or "OutOfMemory" in str(data.get("exception_type"))
            if "architecture type in GGUF" in text or "requires a matching mmproj" in text:
                raise EngineError("gguf_unsupported", text.strip()[:300])
            raise EngineError("out_of_memory" if memory else "comfy_error", text.strip()[:1000])
    raise EngineError("comfy_error")
