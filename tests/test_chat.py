import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

import chat as chat_module
from chat import ChatService, LMStudio, MockChat, Ollama, fit_context
from engine import MockEngine


def png():
    buffer = io.BytesIO()
    Image.new("RGB", (2000, 1000), "red").save(buffer, "PNG")
    return ("images", ("a.png", buffer.getvalue(), "image/png"))


class Script(MockChat):
    """Records what the model was given and answers with fixed parts."""

    def __init__(self, parts=(("", "ok"),), context=8192):
        self.parts, self.context = parts, context
        self.seen, self.unloaded = [], []
        self.gate = threading.Event()
        self.gate.set()

    def models(self):
        return [{**m, "context": self.context} for m in super().models()]

    def stream(self, model, messages):
        self.seen.append((model, messages))
        for part in self.parts:
            yield part
            self.gate.wait(5)

    def unload(self, model):
        self.unloaded.append(model)


@pytest.fixture
def talk(tmp_path, make_client):
    class Talk:
        def __init__(self, provider=None, engine=None):
            self.provider = provider or Script()
            self.service = ChatService(tmp_path / "chats", [self.provider])
            self.client = make_client(engine=engine, chat=self.service)

        def send(self, text="salom", chat="", model="mock:vision", files=(), wait=True):
            res = self.client.post("/api/chats/send", data={"chat_id": chat, "model": model, "text": text}, files=list(files))
            return self.wait(res.json()["id"]) if wait and res.status_code == 200 else res

        def wait(self, chat):
            for _ in range(200):
                body = self.client.get(f"/api/chats/{chat}").json()
                if body["messages"][-1]["status"] != "running":
                    return body
                time.sleep(0.01)
            raise AssertionError("no answer")

    return Talk


def code(res):
    assert res.status_code == 400
    return res.json()["error"]["code"]


def test_remembers_the_conversation_after_a_restart(talk, tmp_path):
    first = talk()
    chat = first.send("mening ismim Ali")["id"]
    second = talk()
    second.send("ismim nima?", chat)
    texts = [(m["role"], m["text"]) for m in second.provider.seen[0][1]]
    assert texts[1:] == [("user", "mening ismim Ali"), ("assistant", "ok"), ("user", "ismim nima?")]


def test_chats_are_separate_and_can_be_renamed_and_deleted(talk):
    t = talk()
    a, b = t.send("birinchi", files=[png()])["id"], t.send("ikkinchi")["id"]
    assert [m["text"] for m in t.provider.seen[1][1]][1:] == ["ikkinchi"]
    assert [c["title"] for c in t.client.get("/api/chats").json()] == ["ikkinchi", "birinchi"]
    t.client.post(f"/api/chats/{a}/rename", json={"title": " Yangi  nom "})
    assert t.client.get(f"/api/chats/{a}").json()["title"] == "Yangi nom"
    t.client.delete(f"/api/chats/{a}")
    assert [c["id"] for c in t.client.get("/api/chats").json()] == [b]
    assert not (t.service.dir / a).exists()
    assert code(t.client.get(f"/api/chats/{a}")) == "unknown_chat"
    assert code(t.client.get("/api/chats/..%5C..")) == "unknown_chat"


def test_images_go_to_vision_models_only(talk):
    t = talk()
    assert code(t.send(files=[png()], model="mock:text")) == "no_vision"
    chat = t.send("bu nima", files=[png()])
    name = chat["messages"][0]["images"][0]
    served = t.client.get(f"/api/chats/{chat['id']}/images/{name}")
    assert Image.open(io.BytesIO(served.content)).size == (1280, 640)
    assert t.client.get(f"/api/chats/{chat['id']}/images/chat.json").status_code == 404
    assert len(t.provider.seen[0][1][1]["images"]) == 1
    # the same chat goes on with a text model, which is told about the picture
    t.send("davom et", chat["id"], "mock:text")
    asked = t.provider.seen[1][1][1]
    assert asked["images"] == [] and asked["text"].startswith("[The user attached an image")
    assert t.provider.unloaded == ["vision"]


def test_thinking_is_hidden(talk):
    t = talk(Script([("hmm", ""), ("", "<think>ichki"), ("", " fikr</think>\n\nJa"), ("", "vob")]))
    assert t.send()["messages"][-1]["text"] == "Javob"


def test_empty_answer_and_retry_with_another_model(talk):
    t = talk(Script([("", "")]))
    chat = t.send()
    assert chat["messages"][-1]["error"]["code"] == "chat_empty"
    t.provider.parts = [("", "endi bor")]
    t.client.post(f"/api/chats/{chat['id']}/retry", json={"model": "mock:text"})
    chat = t.wait(chat["id"])
    assert [m["text"] for m in chat["messages"]] == ["salom", "endi bor"]
    assert chat["model"] == "mock:text"


def test_stop_keeps_the_partial_answer_and_ignores_the_rest(talk):
    t = talk(Script([("", "yarim "), ("", "butun")]))
    t.provider.gate.clear()
    chat = t.send(wait=False).json()["id"]
    while not t.client.get(f"/api/chats/{chat}").json()["messages"][-1]["text"]:
        time.sleep(0.01)
    assert code(t.send(wait=False)) == "chat_busy"
    form = {"prompt": "x", "model": "mock-text"}
    assert code(t.client.post("/api/generate", data=form)) == "chat_busy"
    t.client.post(f"/api/chats/{chat}/stop")
    t.provider.gate.set()
    time.sleep(0.05)
    last = t.client.get(f"/api/chats/{chat}").json()["messages"][-1]
    assert (last["status"], last["text"]) == ("stopped", "yarim ")


def test_chat_and_image_generation_share_the_gpu(talk):
    t = talk(engine=MockEngine(step_delay=0.02))
    t.send()
    job = t.client.post("/api/generate", data={"prompt": "x", "model": "mock-text", "steps": "100"}).json()
    assert t.provider.unloaded == ["vision"]
    assert code(t.send(wait=False)) == "image_busy"
    t.client.post(f"/api/jobs/{job['id']}/cancel")


def test_bad_requests(talk):
    t = talk()
    assert code(t.send("  ")) == "empty_message"
    assert code(t.send(model="")) == "no_model"
    assert code(t.send(model="mock:gone")) == "unknown_model"
    assert code(t.send(chat="0" * 32)) == "unknown_chat"


def test_long_chat_keeps_the_newest_questions():
    messages = [{"role": r, "text": f"{i}{r}" + "x" * 500, "images": []} for i in range(20) for r in ("user", "assistant")]
    messages.append({"role": "user", "text": "oxirgi", "images": []})
    kept, trimmed = fit_context(messages, 2048)
    assert trimmed and kept[0]["role"] == "user" and kept[-1]["text"] == "oxirgi" and 3 <= len(kept) < 10
    assert fit_context(messages[-1:], 10) == (messages[-1:], False)


@pytest.fixture
def fake_server():
    """A local HTTP server with canned replies: {path: (status, body)}."""
    servers = []

    def make(replies):
        log = []

        class Handler(BaseHTTPRequestHandler):
            def reply(self):
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                log.append((self.path, body))
                status, text = replies.get(self.path, (404, "{}"))
                if callable(text):
                    text = text(body)
                self.send_response(status)
                self.end_headers()
                self.wfile.write((text if isinstance(text, str) else json.dumps(text)).encode())

            do_GET = do_POST = reply

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"http://127.0.0.1:{server.server_port}", log

    yield make
    for server in servers:
        server.shutdown()
        server.server_close()


QUESTION = [{"role": "user", "text": "salom", "images": ["QUJD"]}]


def test_ollama(fake_server):
    abilities = {"vl": ["completion", "vision"], "text": ["completion"], "embed": ["embedding"]}
    tags = [{"name": n, "digest": n} for n in abilities] + [{"name": "big:cloud", "remote_host": "https://ollama.com"}]
    lines = [{"message": {"thinking": "h", "content": ""}}, {"message": {"content": "Sa"}},
             {"message": {"content": "lom"}, "done": True}]
    url, log = fake_server({
        "/api/tags": (200, {"models": tags}), "/api/show": (200, lambda b: {"capabilities": abilities[b["model"]]}),
        "/api/chat": (200, "\n".join(map(json.dumps, lines))), "/api/generate": (200, {}),
    })
    ollama = Ollama(url, 8192)
    assert [(m["id"], m["vision"]) for m in ollama.models()] == [("ollama:vl", True), ("ollama:text", False)]
    ollama.models()
    assert sum(path == "/api/show" for path, _ in log) == 3  # asked once per model
    assert list(ollama.stream("vl", QUESTION)) == [("h", ""), ("", "Sa"), ("", "lom")]
    assert log[-1][1]["messages"] == [{"role": "user", "content": "salom", "images": ["QUJD"]}]
    assert log[-1][1]["options"] == {"num_ctx": 8192}
    ollama.unload("vl")
    assert log[-1] == ("/api/generate", {"model": "vl", "keep_alive": 0})


def test_lm_studio(fake_server):
    models = [
        {"type": "llm", "key": "q/vl", "display_name": "Qwen VL", "capabilities": {"vision": True},
         "loaded_instances": [{"id": "q/vl:2", "config": {"context_length": 6000}}]},
        {"type": "llm", "key": "q/text", "capabilities": {"vision": False}, "loaded_instances": []},
        {"type": "embedding", "key": "e"}]
    events = ['data: {"choices":[{"delta":{"reasoning_content":"h"}}]}', 'data: {"choices":[{"delta":{"content":"Salom"}}]}',
              "data: [DONE]"]
    url, log = fake_server({"/api/v1/models": (200, {"models": models}), "/v1/chat/completions": (200, "\n\n".join(events)),
                            "/api/v1/models/unload": (200, {})})
    studio = LMStudio(url)
    assert [(m["name"], m["vision"], m["context"]) for m in studio.models()] == [("Qwen VL", True, 6000), ("q/text", False, 4096)]
    assert list(studio.stream("q/vl", QUESTION)) == [("h", ""), ("", "Salom")]
    content = log[-1][1]["messages"][0]["content"]
    assert content[1]["image_url"]["url"] == "data:image/jpeg;base64,QUJD"
    studio.unload("q/vl")
    assert log[-1] == ("/api/v1/models/unload", {"instance_id": "q/vl:2"})


def test_old_lm_studio(fake_server):
    data = [{"id": "vl", "type": "vlm"}, {"id": "t", "type": "llm"}, {"id": "e", "type": "embeddings"}]
    url, _ = fake_server({"/api/v0/models": (200, {"data": data})})
    assert [(m["id"], m["vision"]) for m in LMStudio(url).models()] == [("lmstudio:vl", True), ("lmstudio:t", False)]


def test_errors_from_the_model_program_are_shown(fake_server, tmp_path, make_client):
    url, _ = fake_server({
        "/api/tags": (200, {"models": [{"name": "m", "capabilities": ["completion"]}]}),
        "/api/chat": (500, {"error": "model requires more system memory"})})
    service = ChatService(tmp_path / "chats", [Ollama(url, 4096), LMStudio("http://127.0.0.1:9")])
    client = make_client(chat=service)
    assert [m["id"] for m in client.get("/api/chat/models").json()] == ["ollama:m"]
    chat = client.post("/api/chats/send", data={"model": "ollama:m", "text": "x"}).json()["id"]
    while service.busy():
        time.sleep(0.01)
    last = client.get(f"/api/chats/{chat}").json()["messages"][-1]
    assert last["error"] == {"code": "chat_error", "detail": "model requires more system memory"}
    assert code(client.post("/api/chats/send", data={"model": "lmstudio:x", "text": "x"})) == "chat_offline"


def test_only_local_addresses():
    with pytest.raises(ValueError):
        chat_module.local_url("http://example.com:11434")
