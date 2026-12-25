"""ComfyEngine against a small fake ComfyUI HTTP server (no websocket: polling path)."""
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from comfy_engine import ComfyEngine
from engine import EngineError, GenRequest, JobCancelled
from test_comfy_graph import EDIT, SDXL


class Fake(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.calls, self.graphs, self.mode = [], [], "ok"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        srv, path = self.server, self.path.split("?")[0]
        if path == "/history/p1":
            if srv.mode == "stuck" or srv.mode == "lost":
                return self.reply({})
            if srv.mode == "oom":
                err = {"exception_type": "torch.OutOfMemoryError", "exception_message": "Allocation failed"}
                return self.reply({"p1": {"outputs": {}, "status": {"status_str": "error", "messages": [["execution_error", err]]}}})
            temp, out = ({"filename": f"{t}.png", "subfolder": "", "type": t} for t in ("temp", "output"))
            return self.reply({"p1": {"outputs": {"1": {"images": [temp]}, "2": {"images": [out]}}, "status": {"status_str": "success"}}})
        if path == "/queue":
            running = [[0, "p1", {}, {}, []]] if srv.mode == "stuck" else []
            return self.reply({"queue_running": running, "queue_pending": []})
        if path == "/view":
            buf = io.BytesIO()
            Image.new("RGB", (8, 8), "blue" if "type=output" in self.path else "red").save(buf, "PNG")
            return self.reply(buf.getvalue())
        self.reply({}, 200 if path == "/system_stats" else 404)

    def do_POST(self):
        srv, body = self.server, self.rfile.read(int(self.headers["Content-Length"]))
        srv.calls.append(self.path)
        if self.path == "/upload/image":
            return self.reply({"name": f"up{srv.calls.count(self.path)}.png", "subfolder": "sub", "type": "input"})
        if self.path == "/prompt":
            srv.graphs.append(json.loads(body)["prompt"])
            if srv.mode == "reject":
                errors = {"4": {"class_type": "UnetLoaderGGUF", "errors": [{"message": "Value not in list", "details": "x.gguf"}]}}
                return self.reply({"error": {"type": "prompt_outputs_failed_validation", "message": "Validation failed"}, "node_errors": errors}, 400)
            if srv.mode == "old":
                extra = {"class_type": "TextEncodeQwenImage21"}
                return self.reply({"error": {"type": "missing_node_type", "message": "Node not found", "extra_info": extra}}, 400)
            return self.reply({"prompt_id": "p1"})
        self.reply({})


@pytest.fixture
def fake():
    srv = Fake()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def engine(fake, tmp_path):
    for name, wf in (("edit", EDIT), ("sdxl", SDXL), ("ui", {"nodes": [], "links": []})):
        (tmp_path / f"{name}.json").write_text(json.dumps(wf), encoding="utf-8")
    return ComfyEngine(f"http://127.0.0.1:{fake.server_port}", str(tmp_path), poll=0.02)


def run(engine, model="sdxl", images=0, cancelled=lambda: False):
    pictures = [Image.new("RGB", (8, 8))] * images
    return engine.generate(GenRequest("hi", model, 512, 512, 5, 1, pictures), lambda *_: None, cancelled)


def test_models_and_status(engine):
    found = {m["id"]: m for m in engine.models()}
    assert (found["edit"]["max_images"], found["sdxl"]["max_images"]) == (3, 0)
    assert found["ui"]["error"]["code"] == "workflow_ui_format"
    assert engine.status()["ready"]


def test_generate_with_images(engine, fake):
    img = run(engine, "edit", 2)
    assert img.getpixel((0, 0)) == (0, 0, 255)  # final output preferred over preview
    assert fake.graphs[0]["1"]["inputs"]["image"] == "sub/up1.png"
    assert fake.graphs[0]["2"]["inputs"]["image"] == "sub/up2.png"


def test_switching_model_frees_memory(engine, fake):
    for model in ("sdxl", "sdxl", "edit"):
        run(engine, model)
    assert fake.calls.count("/free") == 1


@pytest.mark.parametrize("mode,code", [("oom", "out_of_memory"), ("reject", "comfy_rejected"), ("old", "missing_node: TextEncodeQwenImage21"), ("lost", "comfy_lost")])
def test_errors(engine, fake, mode, code):
    fake.mode = mode
    with pytest.raises(EngineError, match=code):
        run(engine)


def test_cancel_interrupts_own_prompt(engine, fake):
    fake.mode = "stuck"
    answers = iter([False, False, True])
    with pytest.raises(JobCancelled):
        run(engine, cancelled=lambda: next(answers))
    assert "/interrupt" in fake.calls


def test_offline_and_remote_urls(tmp_path):
    offline = ComfyEngine("http://127.0.0.1:9", str(tmp_path))
    assert offline.status()["error"]["code"] == "comfy_offline"
    with pytest.raises(ValueError):
        ComfyEngine("http://example.com:8188", str(tmp_path))


def test_websocket_progress(engine, monkeypatch):
    class Sock:
        frames = [b"preview", json.dumps({"type": "status", "data": {}}),
                  json.dumps({"type": "progress", "data": {"value": 3, "max": 5, "prompt_id": "p1"}}),
                  json.dumps({"type": "progress", "data": {"value": 9, "max": 9, "prompt_id": "other"}})]

        def recv(self):
            if self.frames:
                return self.frames.pop(0)
            raise OSError("closed")  # must fall back to polling

        def close(self):
            pass

    monkeypatch.setattr(engine, "_connect", Sock)
    engine.poll = 0.05
    seen = []
    real = engine._queue_state
    monkeypatch.setattr(engine, "_queue_state", lambda p: real(p) or "queue_running")
    history = engine.http.get
    hits = iter([True])
    monkeypatch.setattr(engine.http, "get", lambda url, **k: history("/history/none" if "history" in url and next(hits, False) else url, **k))
    # /history/none is a 404 with an empty body object, i.e. "not finished yet"
    engine.generate(GenRequest("hi", "sdxl", 512, 512, 5, 1), lambda *a: seen.append(a), lambda: False)
    assert seen == [(3, 5)]
