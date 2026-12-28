"""Settings: built-in defaults < repo config.json < user config.json (or IMAGEGEN_CONFIG)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))  # running as the installed exe
# Program files: the repository, or PyInstaller's bundle folder
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent

DEFAULTS = {
    "backend": "comfyui",
    "comfy_url": "http://127.0.0.1:8188",
    "ollama_url": "http://127.0.0.1:11434",
    "lmstudio_url": "http://127.0.0.1:1234",
    "chat_context": 8192,  # tokens of conversation an Ollama model remembers; more needs more video memory
    "steps": 40,
    "max_input_side": 1024,
    "default_width": 768,
    "default_height": 1024,
    "comfy_dir": "",
    "data_dir": "",
    "output_dir": "outputs",
    "workflow_dir": "workflows",
    "host": "127.0.0.1",
    "port": 7860,
    "mock": False,
}


def env_flag(name: str) -> bool:
    """IMAGEGEN_<name>, with the older TRYON_<name> kept as an alias."""
    value = os.environ.get(f"IMAGEGEN_{name}", os.environ.get(f"TRYON_{name}", ""))
    return value.strip().lower() in {"1", "true", "yes", "on"}


def user_config_path() -> Path:
    override = os.environ.get("IMAGEGEN_CONFIG")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "LocalImageGen" / "config.json"
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "LocalImageGen" / "config.json"


def pictures_dir() -> Path:
    """The user's Pictures folder, which OneDrive or the user may have moved."""
    if sys.platform == "win32":
        import ctypes

        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x27, None, 0, buffer) == 0 and buffer.value:
            return Path(buffer.value)
    return Path.home() / "Pictures"


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    for path in (ROOT / "config.json", user_config_path()):
        if path.is_file():
            # utf-8-sig: Notepad may save a BOM
            cfg.update(json.loads(path.read_text(encoding="utf-8-sig")))
    if env_flag("MOCK"):
        cfg["mock"] = True
    cfg["data_dir"] = cfg["data_dir"] or str(user_config_path().parent)
    # The installed app must not write next to the exe
    base = Path(cfg["data_dir"]) if FROZEN else ROOT
    if FROZEN and cfg["output_dir"] == DEFAULTS["output_dir"]:
        cfg["output_dir"] = str(pictures_dir() / "LocalImageGen")
    for key in ("output_dir", "workflow_dir"):
        path = Path(cfg[key]).expanduser()
        cfg[key] = str(path if path.is_absolute() else base / path)
    Path(cfg["workflow_dir"]).mkdir(parents=True, exist_ok=True)
    return cfg
