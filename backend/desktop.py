"""Entry point of the installed Windows app: local server plus a native window.

--browser     use the default browser instead of a window
--selftest    start with the mock engine, check the main features, exit with 0 or 1
--windowtest  open the real window, check that the UI loads, exit with 0 or 1
"""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import socket
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from pathlib import Path

import httpx
import uvicorn

from app import create_app
from config import load_config

TITLE = "Local ImageGen"
MUTEX = "LocalImageGen"
IDLE_SECONDS = 300
log = logging.getLogger("imagegen")


def setup_logging(data_dir: Path) -> None:
    folder = data_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        folder / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    logging.getLogger("httpx").setLevel(logging.WARNING)


def listen(host: str, port: int) -> socket.socket:
    """The configured port, or any free one if another program holds it."""
    for candidate in (port, 0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform == "win32":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, candidate))
            return sock
        except OSError:
            sock.close()
    raise OSError("no free port")


class Server:
    def __init__(self, cfg: dict):
        self.app = create_app(cfg)
        self.last_request = time.monotonic()

        @self.app.middleware("http")
        async def note_activity(request, call_next):
            self.last_request = time.monotonic()
            return await call_next(request)

        sock = listen("127.0.0.1", int(cfg["port"]))
        self.url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        # log_config=None: a windowed exe has no console for uvicorn's own handlers
        self.server = uvicorn.Server(uvicorn.Config(self.app, log_config=None, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [sock]}, daemon=True)

    def start(self) -> None:
        self.thread.start()
        deadline = time.monotonic() + 30
        while not self.server.started:
            if not self.thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("server did not start")
            time.sleep(0.05)

    def stop(self) -> None:
        """Cancel running work first, so ComfyUI does not keep generating for a closed app."""
        self.app.state.library.cancel()
        self.app.state.chat.stop()
        jobs = self.app.state.jobs
        for job in jobs.active():
            job.cancel.set()
        deadline = time.monotonic() + 5
        while jobs.active() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.server.should_exit = True
        self.thread.join(5)

    def wait_until_idle(self) -> None:
        """Browser mode has no window to close: stop when the page has been gone for a while."""
        while time.monotonic() - self.last_request < IDLE_SECONDS or self.app.state.jobs.active():
            time.sleep(1)


def window_library():
    """pywebview, but only with WebView2: its Internet Explorer fallback cannot run this UI."""
    try:
        import webview

        if sys.platform == "win32":
            from webview.platforms import winforms

            if winforms.renderer != "edgechromium":
                log.warning("WebView2 not found, using the browser")
                return None
        return webview
    except Exception:
        log.exception("native window is not available")
        return None


def open_window(webview, url: str, data_dir: Path, on_start=None) -> None:
    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window(TITLE, url, width=1440, height=900, min_size=(420, 500), background_color="#0b0b0d")
    webview.start(
        on_start, window if on_start else None, private_mode=False, storage_path=str(data_dir / "webview"))


# ---- one running copy ----
def claim_single_instance():
    """A named mutex; also lets the installer see that the app is running. None if already claimed."""
    if sys.platform != "win32":
        return True
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, False, MUTEX)
    return None if ctypes.get_last_error() == 183 else handle


def show_running_copy(runtime: Path) -> None:
    import ctypes

    user = ctypes.WinDLL("user32")
    user.FindWindowW.restype = ctypes.c_void_p
    window = user.FindWindowW(None, TITLE)
    if window:
        user.ShowWindow(ctypes.c_void_p(window), 9)
        user.SetForegroundWindow(ctypes.c_void_p(window))
        return
    try:
        webbrowser.open(json.loads(runtime.read_text(encoding="utf-8"))["url"])
    except (OSError, ValueError, KeyError):
        log.warning("already running, but its address is unknown")


# ---- checks for the packaged build ----
def check_config(folder: str) -> dict:
    return {**load_config(), "mock": True, "port": 0, "comfy_dir": "", "data_dir": folder,
            "output_dir": str(Path(folder) / "out"), "workflow_dir": str(Path(folder) / "wf")}


def selftest(folder: str) -> None:
    import templates

    assert "qwen-image-2.1" in templates.registry(), "workflow templates are missing"
    if sys.platform == "win32":
        from webview.platforms import winforms  # noqa: F401  proves pythonnet was bundled
    server = Server(check_config(folder))
    server.start()
    with httpx.Client(base_url=server.url, trust_env=False, timeout=20) as client:
        status = client.get("/api/status").raise_for_status().json()
        assert status["engine"] == "mock" and status["ready"]
        assert "app.js" in client.get("/").raise_for_status().text
        client.get("/app.js").raise_for_status()
        client.get("/api/models").raise_for_status()
        form = {"prompt": "test", "model": "mock-text", "steps": "2"}
        job = client.post("/api/generate", data=form).raise_for_status().json()
        for _ in range(100):
            job = client.get(f"/api/jobs/{job['id']}").json()
            if job["status"] not in ("queued", "running"):
                break
            time.sleep(0.1)
        assert job["status"] == "done", job
        assert client.get(job["results"][0]["url"]).content.startswith(b"\x89PNG")
    server.stop()


def windowtest(folder: str) -> None:
    webview = window_library()
    assert webview, "no WebView2 window available"
    server = Server(check_config(folder))
    server.start()
    seen = []

    def check(window):
        try:
            for _ in range(60):
                seen[:] = [window.evaluate_js("document.querySelectorAll('.model').length + '|' + document.title")]
                if str(seen[0]).startswith("3|"):
                    break
                time.sleep(0.5)
        finally:
            window.destroy()

    open_window(webview, server.url, Path(folder), check)
    server.stop()
    assert seen and seen[0] == f"3|{TITLE}", f"UI did not load: {seen}"


def run_check(check) -> int:
    """The exe has no console, so the outcome also goes to the file named in IMAGEGEN_TEST_LOG."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        try:
            check(folder)
            text, code = "OK", 0
        except BaseException:
            text, code = traceback.format_exc(), 1
    print(text)
    if target := os.environ.get("IMAGEGEN_TEST_LOG"):
        Path(target).write_text(text, encoding="utf-8")
    return code


def main(args: list[str]) -> int:
    if sys.stdout is None or sys.stderr is None:  # windowed exe
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if "--selftest" in args:
        return run_check(selftest)
    if "--windowtest" in args:
        return run_check(windowtest)

    cfg = load_config()
    data = Path(cfg["data_dir"])
    setup_logging(data)
    runtime = data / "runtime.json"
    instance = claim_single_instance()
    if instance is None:
        show_running_copy(runtime)
        return 0
    try:
        server = Server(cfg)
        server.start()
        runtime.write_text(json.dumps({"url": server.url}), encoding="utf-8")
        server.app.state.library.start(search_disks=False)
        webview = None if "--browser" in args else window_library()
        if webview:
            open_window(webview, server.url, data)
        else:
            webbrowser.open(server.url)
            server.wait_until_idle()
        server.stop()
        return 0
    except Exception:
        log.exception("the app stopped with an error")
        show_error(f"Dastur ishga tushmadi. Tafsilotlar:\n{data / 'logs' / 'app.log'}")
        return 1


def show_error(text: str) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)


if __name__ == "__main__":
    # os._exit: pythonnet can hang on normal interpreter shutdown
    code = main(sys.argv[1:])
    logging.shutdown()
    if sys.stdout:
        sys.stdout.flush()
    os._exit(code)
