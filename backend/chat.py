"""Chat with local language models through Ollama or LM Studio. Conversations are kept on disk."""
from __future__ import annotations

import base64
import json
import logging
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit

import httpx
from PIL import Image

from engine import EngineError
from library import read_json, write_json

log = logging.getLogger("imagegen")
SYSTEM = "You are a helpful assistant. Answer in the language the user writes in, unless asked otherwise."
HIDDEN_IMAGE = "[The user attached an image here that you cannot see.]"
IMAGE_TOKENS = 1700  # upper estimate for one picture of MAX_SIDE
MAX_SIDE = 1280
MAX_IMAGES = 10
THINK = re.compile(r"<think>.*?(?:</think>\s*|$)", re.S)
LOADING = httpx.Timeout(10, read=600)  # the first answer waits for the model to load from disk


def local_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError(f"{url!r} must be a local http address such as http://127.0.0.1:11434")
    return url.rstrip("/")


class Ollama:
    prefix = "ollama:"
    source = "Ollama"

    def __init__(self, url: str, context: int):
        self.context = context
        self.http = httpx.Client(base_url=local_url(url), timeout=5, trust_env=False)
        self.known: dict[str, list[str]] = {}

    def _capabilities(self, model: dict) -> list[str]:
        if model.get("capabilities"):
            return model["capabilities"]
        key = f"{model['name']} {model.get('digest')}"
        if key not in self.known:
            info = self.http.post("/api/show", json={"model": model["name"]}).raise_for_status().json()
            self.known[key] = info.get("capabilities") or ["completion"]
        return self.known[key]

    def models(self) -> list[dict]:
        found = []
        for m in self.http.get("/api/tags", timeout=2).raise_for_status().json().get("models") or []:
            if m.get("remote_host") or m.get("remote_model"):
                continue  # Ollama's cloud models would send the conversation to the internet
            try:
                abilities = self._capabilities(m)
            except httpx.HTTPStatusError:
                continue  # one broken model must not hide the others
            if "completion" in abilities:
                found.append({"id": self.prefix + m["name"], "name": m["name"], "vision": "vision" in abilities,
                              "context": self.context})
        return found

    def stream(self, model: str, messages: list[dict]) -> Iterator[tuple[str, str]]:
        body = {"model": model, "stream": True, "options": {"num_ctx": self.context}, "messages": [
            {"role": m["role"], "content": m["text"], **({"images": m["images"]} if m["images"] else {})}
            for m in messages]}
        with self.http.stream("POST", "/api/chat", json=body, timeout=LOADING) as res:
            check(res)
            for line in res.iter_lines():
                if not line.strip():
                    continue
                part = json.loads(line)
                if part.get("error"):
                    raise EngineError("chat_error", str(part["error"])[:500])
                message = part.get("message") or {}
                yield message.get("thinking") or "", message.get("content") or ""
                if part.get("done"):
                    return

    def unload(self, model: str) -> None:
        self.http.post("/api/generate", json={"model": model, "keep_alive": 0}, timeout=15)


class LMStudio:
    prefix = "lmstudio:"
    source = "LM Studio"

    def __init__(self, url: str):
        self.http = httpx.Client(base_url=local_url(url), timeout=5, trust_env=False)

    def _list(self) -> list[dict]:
        return self.http.get("/api/v1/models", timeout=2).raise_for_status().json()["models"]

    def models(self) -> list[dict]:
        try:
            listed = self._list()
        except (httpx.HTTPStatusError, KeyError):  # LM Studio before 0.4
            data = self.http.get("/api/v0/models", timeout=2).raise_for_status().json()["data"]
            return [{"id": self.prefix + m["id"], "name": m["id"], "vision": m["type"] == "vlm", "context": 4096}
                    for m in data if m.get("type") in ("llm", "vlm")]
        found = []
        for m in listed:
            if m.get("type") == "llm":
                loaded = m.get("loaded_instances") or [{}]
                found.append({
                    "id": self.prefix + m["key"], "name": m.get("display_name") or m["key"],
                    "vision": bool((m.get("capabilities") or {}).get("vision")),
                    "context": (loaded[0].get("config") or {}).get("context_length") or 4096,
                })
        return found

    def stream(self, model: str, messages: list[dict]) -> Iterator[tuple[str, str]]:
        def content(m: dict):
            if not m["images"]:
                return m["text"]
            pictures = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + i}} for i in m["images"]]
            return [{"type": "text", "text": m["text"]}, *pictures]

        body = {"model": model, "stream": True,
                "messages": [{"role": m["role"], "content": content(m)} for m in messages]}
        with self.http.stream("POST", "/v1/chat/completions", json=body, timeout=LOADING) as res:
            check(res)
            for line in res.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    return
                part = json.loads(data)
                if part.get("error"):
                    error = part["error"]
                    raise EngineError("chat_error", str(error.get("message") if isinstance(error, dict) else error)[:500])
                delta = (part.get("choices") or [{}])[0].get("delta") or {}
                yield delta.get("reasoning_content") or "", delta.get("content") or ""

    def unload(self, model: str) -> None:
        for m in self._list():
            if m.get("key") == model:
                for instance in m.get("loaded_instances") or []:
                    self.http.post("/api/v1/models/unload", json={"instance_id": instance["id"]}, timeout=15)


class MockChat:
    """Stands in for a real program in mock mode."""

    prefix = "mock:"
    source = "Mock"

    def __init__(self, delay: float = 0.04):
        self.delay = delay

    def models(self) -> list[dict]:
        return [{"id": "mock:vision", "name": "Mock VL", "vision": True, "context": 8192},
                {"id": "mock:text", "name": "Mock Text", "vision": False, "context": 8192}]

    def stream(self, model: str, messages: list[dict]) -> Iterator[tuple[str, str]]:
        asked = [m["text"] for m in messages if m["role"] == "user"]
        pictures = sum(len(m["images"]) for m in messages)
        text = (f"Mock javob ({model}). Savol: {asked[-1]}\n\n**Eslab qolingan savollar:** {len(asked)}. "
                f"Ko'ringan rasmlar: {pictures}.")
        for word in re.findall(r"\S+\s*", text):
            time.sleep(self.delay)
            yield "", word

    def unload(self, model: str) -> None:
        pass


def check(res: httpx.Response) -> None:
    if res.status_code < 400:
        return
    res.read()
    try:
        error = res.json()["error"]
        detail = str(error.get("message") if isinstance(error, dict) else error)
    except (ValueError, KeyError, TypeError):
        detail = res.text
    raise EngineError("chat_error", detail[:500] or f"HTTP {res.status_code}")


def fit_context(messages: list[dict], context: int) -> tuple[list[dict], bool]:
    """The newest messages that fit the model's memory, starting with a question. True if some were left out."""
    room = context * 3 // 4 - 100  # the rest is for the answer
    start = len(messages) - 1
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        room -= int(len(m["text"]) / 2.5) + 8 + IMAGE_TOKENS * len(m["images"])
        if room < 0:
            break
        if m["role"] == "user":
            start = i
    return messages[start:], start > 0


class ChatService:
    def __init__(self, folder: str | Path, providers: list, before_reply=lambda: None):
        self.dir = Path(folder)
        self.providers = providers
        self.before_reply = before_reply
        self.lock = threading.RLock()
        self.current: dict | None = None  # the chat that is being answered; one model works at a time
        self.cancel = threading.Event()
        self.loaded = ""

    # ---- models ----
    def models(self) -> list[dict]:
        found = []
        for provider in self.providers:
            try:
                found += [{**m, "source": provider.source} for m in provider.models()]
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                continue  # not running
        return found

    def _model(self, model: str) -> tuple[object, dict]:
        provider = next((p for p in self.providers if model.startswith(p.prefix)), None)
        if provider is None:
            raise EngineError("no_model" if not model else "unknown_model", model)
        try:
            info = next((m for m in provider.models() if m["id"] == model), None)
        except httpx.HTTPError as err:
            raise EngineError("chat_offline", provider.source) from err
        if info is None:
            raise EngineError("unknown_model", model.removeprefix(provider.prefix))
        return provider, info

    # ---- storage ----
    def _path(self, chat_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", chat_id):
            raise EngineError("unknown_chat")
        return self.dir / chat_id / "chat.json"

    def get(self, chat_id: str) -> dict:
        with self.lock:
            if self.current and self.current["id"] == chat_id:
                return json.loads(json.dumps(self.current))
            chat = read_json(self._path(chat_id), {})
            if not chat:
                raise EngineError("unknown_chat")
            for m in chat["messages"]:
                if m["status"] == "running":  # the app was closed in the middle of an answer
                    m["status"] = "stopped"
            return chat

    def _save(self, chat: dict) -> None:
        write_json(self._path(chat["id"]), chat)

    def list(self) -> list[dict]:
        chats = [read_json(p, {}) for p in self.dir.glob("*/chat.json")]
        return sorted(({k: c[k] for k in ("id", "title", "model", "updated")} for c in chats if c),
                      key=lambda c: c["updated"], reverse=True)

    def rename(self, chat_id: str, title: str) -> None:
        with self.lock:
            chat = self.current if self.current and self.current["id"] == chat_id else self.get(chat_id)
            chat["title"] = " ".join(title.split())[:80] or chat["title"]
            self._save(chat)

    def delete(self, chat_id: str) -> None:
        with self.lock:
            self.get(chat_id)
            self.stop(chat_id)
            shutil.rmtree(self._path(chat_id).parent)

    def image_path(self, chat_id: str, name: str) -> Path | None:
        path = self._path(chat_id).parent / name
        return path if re.fullmatch(r"[0-9a-f]{32}\.jpg", name) and path.is_file() else None

    # ---- talking ----
    def busy(self) -> bool:
        return self.current is not None

    def send(self, chat_id: str, model: str, text: str, images: list[Image.Image]) -> dict:
        text = text.strip()
        if not text and not images:
            raise EngineError("empty_message")
        provider, info = self._model(model)
        if images and not info["vision"]:
            raise EngineError("no_vision", info["name"])
        with self.lock:
            if self.busy():
                raise EngineError("chat_busy")
            now = time.time()
            chat = self.get(chat_id) if chat_id else {
                "id": uuid.uuid4().hex, "title": " ".join(text.split())[:50], "created": now, "messages": []}
            folder = self._path(chat["id"]).parent
            folder.mkdir(parents=True, exist_ok=True)
            names = []
            for image in images:
                names.append(f"{uuid.uuid4().hex}.jpg")
                image.save(folder / names[-1], quality=92)
            chat["messages"].append({"role": "user", "text": text, "images": names, "status": "done"})
            return self._answer(chat, provider, info)

    def retry(self, chat_id: str, model: str) -> dict:
        """Answer the last question again, possibly with another model."""
        provider, info = self._model(model)
        with self.lock:
            if self.busy():
                raise EngineError("chat_busy")
            chat = self.get(chat_id)
            if chat["messages"][-1]["role"] == "assistant":
                chat["messages"].pop()
            if chat["messages"][-1]["images"] and not info["vision"]:
                raise EngineError("no_vision", info["name"])
            return self._answer(chat, provider, info)

    def _answer(self, chat: dict, provider, info: dict) -> dict:
        history = [m for m in chat["messages"] if m["text"] or m["images"]]
        reply = {"role": "assistant", "text": "", "images": [], "status": "running", "thinking": False,
                 "model": info["name"], "trimmed": False, "error": None}
        chat["messages"].append(reply)
        chat.update(model=info["id"], updated=time.time())
        self._save(chat)
        self.current, self.cancel = chat, threading.Event()
        threading.Thread(target=self._work, args=(chat, reply, history, provider, info, self.cancel), daemon=True).start()
        return self.get(chat["id"])

    def _prompt(self, chat: dict, history: list[dict], info: dict) -> tuple[list[dict], bool]:
        messages = []
        for m in history:
            text = m["text"]
            if m["images"] and not info["vision"]:
                text = f"{HIDDEN_IMAGE}\n{text}".strip()
            messages.append({"role": m["role"], "text": text, "images": m["images"] if info["vision"] else []})
        messages, trimmed = fit_context(messages, info["context"])
        folder = self._path(chat["id"]).parent
        for m in messages:
            m["images"] = [base64.b64encode((folder / name).read_bytes()).decode() for name in m["images"]]
        return [{"role": "system", "text": SYSTEM, "images": []}, *messages], trimmed

    def _work(self, chat: dict, reply: dict, history: list[dict], provider, info: dict, cancel: threading.Event) -> None:
        error, raw = None, ""
        try:
            messages, reply["trimmed"] = self._prompt(chat, history, info)
            if self.loaded != info["id"]:
                self.unload()
            self.before_reply()
            self.loaded = info["id"]
            for thinking, text in provider.stream(info["id"].removeprefix(provider.prefix), messages):
                if cancel.is_set():
                    return  # stop() has already closed the reply; leaving the stream ends the model's work
                raw += text
                with self.lock:
                    reply["text"] = THINK.sub("", raw).lstrip()
                    reply["thinking"] = not reply["text"] and bool(thinking or raw.strip() or reply["thinking"])
            if not reply["text"]:
                error = {"code": "chat_empty", "detail": ""}
        except EngineError as err:
            error = err.as_dict()
        except httpx.ConnectError:
            error = {"code": "chat_offline", "detail": provider.source}
        except httpx.HTTPError as err:
            error = {"code": "chat_error", "detail": str(err) or type(err).__name__}
        except Exception as err:
            log.exception("chat failed")
            error = {"code": "internal", "detail": str(err)}
        self._finish(chat, cancel, "error" if error else "done", error)

    def _finish(self, chat: dict, cancel: threading.Event, status: str, error: dict | None = None) -> None:
        with self.lock:
            if cancel.is_set():
                return
            cancel.set()
            chat["messages"][-1].update(status=status, error=error, thinking=False)
            chat["updated"] = time.time()
            self.current = None
            self._save(chat)

    def stop(self, chat_id: str = "") -> None:
        with self.lock:
            if self.current and chat_id in ("", self.current["id"]):
                self._finish(self.current, self.cancel, "stopped")

    def unload(self) -> None:
        """Give the video memory back, for another chat model or for image generation."""
        model, self.loaded = self.loaded, ""
        provider = next((p for p in self.providers if model.startswith(p.prefix)), None) if model else None
        if provider:
            try:
                provider.unload(model.removeprefix(provider.prefix))
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                log.warning("could not unload %s", model)


def make_chat(cfg: dict, before_reply=lambda: None) -> ChatService:
    if cfg.get("mock"):
        providers = [MockChat()]
    else:
        providers = [Ollama(cfg["ollama_url"], int(cfg["chat_context"])), LMStudio(cfg["lmstudio_url"])]
    return ChatService(Path(cfg["data_dir"]) / "chats", providers, before_reply)
