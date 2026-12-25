"""Settings: built-in defaults < repo config.json < user config.json (or IMAGEGEN_CONFIG)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS = {
    "backend": "comfyui",
    "comfy_url": "http://127.0.0.1:8188",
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


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    for path in (ROOT / "config.json", user_config_path()):
        if path.is_file():
            # utf-8-sig: Notepad may save a BOM
            cfg.update(json.loads(path.read_text(encoding="utf-8-sig")))
    if env_flag("MOCK"):
        cfg["mock"] = True
    for key in ("output_dir", "workflow_dir"):
        path = Path(cfg[key]).expanduser()
        cfg[key] = str(path if path.is_absolute() else ROOT / path)
    cfg["data_dir"] = cfg["data_dir"] or str(user_config_path().parent)
    return cfg
