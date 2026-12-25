"""ComfyUI client. Each workflows/*.json file is offered as one selectable model."""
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

import workflow
from engine import BaseEngine, EngineError, GenRequest, JobCancelled


class ComfyEngine(BaseEngine):
    name = "comfyui"

    def __init__(self, url: str, workflow_dir: str, poll: float = 1.0):
        parts = urlsplit(url)
        if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("comfy_url must be a local http address such as http://127.0.0.1:8188")
        self.url = url.rstrip("/")
        self.dir = Path(workflow_dir)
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
        workflow.validate(wf)
        return wf

    def models(self) -> list[dict]:
        found = []
        for path in sorted(self.dir.glob("*.json")):
            info = {"id": path.stem, "name": path.stem, "min_images": 0, "max_images": 0, "error": None}
            try:
                info["min_images"], info["max_images"] = workflow.image_range(self._load(path.stem))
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

    def _generate(self, req: GenRequest, progress, cancelled) -> Image.Image:
        wf = self._load(req.model)
        self._free_previous(req.model)
        names = [self._upload(img) for img in req.images]
        graph = workflow.fill(wf, req.prompt, names, req.seed, req.steps, req.width, req.height)
        sock = self._connect()
        try:
            res = self.http.post("/prompt", json={"prompt": graph, "client_id": self.client_id})
            if res.status_code == 400:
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
            raise EngineError("out_of_memory" if memory else "comfy_error", text.strip()[:1000])
    raise EngineError("comfy_error")
