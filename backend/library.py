"""Finds models already installed on this PC and remembers the result."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import string
import struct
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Iterator

import httpx

from engine import EngineError
from headers import MODEL_EXT, classify_gguf, identify, long_path, read_gguf

log = logging.getLogger("imagegen")

SKIP_DIRS = {
    "windows", "$recycle.bin", "system volume information", "programdata", "recovery", "perflogs", "appdata",
    "node_modules", "__pycache__", "site-packages", "proc", "sys", "dev",
}
SEARCH_DEPTH = 4
SEARCH_SECONDS = 20
SHARD = re.compile(r"-(\d{5})-of-(\d{5})(?=\.\w+$)")


class ScanCancelled(Exception):
    pass


def fixed_drives() -> list[Path]:
    if sys.platform != "win32":
        return []
    import ctypes

    return [Path(f"{c}:\\") for c in string.ascii_uppercase if ctypes.windll.kernel32.GetDriveTypeW(f"{c}:\\") == 3]


def is_comfyui(path: Path) -> bool:
    return (path / "main.py").is_file() and (path / "comfy").is_dir() or (
        (path / "models" / "checkpoints").is_dir() and (path / "custom_nodes").is_dir()
    )


def is_webui(path: Path) -> bool:
    return (path / "models" / "Stable-diffusion").is_dir()


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def read_json(path: Path, fallback):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, type(fallback)) else fallback
    except (OSError, ValueError):
        return fallback


class ModelLibrary:
    def __init__(self, data_dir: str | Path, comfy_dir: str = "", home: Path | None = None,
                 drives: list[Path] | None = None, ollama_url: str = "http://127.0.0.1:11434"):
        self.data = Path(data_dir)
        self.home = home or Path.home()
        self.drives = fixed_drives() if drives is None else drives
        self.comfy_dir = comfy_dir
        self.ollama_url = ollama_url
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.state = {"running": False, "found": 0, "folder": "", "error": "", "truncated": False}

        self.settings = {"folders": [], "model": "", **read_json(self.data / "settings.json", {})}
        cache = read_json(self.data / "scan.json", {})
        self.items: list[dict] = cache.get("items", [])
        self.installs: list[list[str]] = cache.get("installs", [])  # [[source, path]] found by the disk search
        self.finished: float = cache.get("finished", 0)

    # ---- settings ----
    def save_settings(self) -> None:
        write_json(self.data / "settings.json", self.settings)

    def change_folder(self, path: str, remove: bool) -> None:
        path = path.strip().strip('"')
        folders = self.settings["folders"]
        if remove:
            self.settings["folders"] = [f for f in folders if f != path]
            self.installs = [i for i in self.installs if not Path(i[1]).is_relative_to(path)]
        else:
            folder = Path(path)
            if not path or not folder.is_absolute() or not folder.is_dir():
                raise EngineError("bad_folder", path)
            if str(folder) not in folders:
                folders.append(str(folder))
        self.save_settings()

    # ---- scan control ----
    def status(self) -> dict:
        return {**self.state, "total": len(self.items), "finished": self.finished}

    def start(self, search_disks: bool = True) -> bool:
        with self.lock:
            if self.state["running"]:
                return False
            self.stop.clear()
            self.state = {"running": True, "found": 0, "folder": "", "error": "", "truncated": False}
        threading.Thread(target=self._run, args=(search_disks,), daemon=True).start()
        return True

    def cancel(self) -> None:
        self.stop.set()

    def _run(self, search_disks: bool) -> None:
        try:
            self.scan(search_disks)
        except ScanCancelled:
            pass  # keep the previous result
        except Exception as err:
            log.exception("model scan failed")
            self.state["error"] = str(err)
        self.state["running"] = False

    def _tick(self, folder) -> None:
        if self.stop.is_set():
            raise ScanCancelled
        self.state["folder"] = str(folder)

    # ---- scanning ----
    def scan(self, search_disks: bool = True) -> None:
        folders = [Path(f) for f in self.settings["folders"]]
        if search_disks or not self.installs:
            self.installs = self._find_installs([*folders, self.home, *self.drives])
        else:
            self.installs += [i for i in self._find_installs(folders) if i not in self.installs]
        known = {i["path"]: i for i in self.items}
        found: list[dict] = []
        seen: set[str] = set()

        def add(source: str, path: Path, size: int, name: str = "", info: dict | None = None, **extra) -> None:
            real = os.path.realpath(path)
            if real in seen:
                return
            seen.add(real)
            try:
                mtime = os.stat(long_path(path)).st_mtime
            except OSError:
                return
            old = known.get(str(path))
            if info is None:
                fresh = old and old.get("mtime") == mtime and old["size_bytes"] == size
                info = {k: old[k] for k in ("kind", "family", "format", "quant")} if fresh else identify(path)
            found.append({
                "id": hashlib.sha1(str(path).encode("utf-8", "surrogatepass")).hexdigest()[:16],
                "name": name or path.name, "size_bytes": size, "path": str(path), "source": source,
                "mtime": mtime, **info, **extra,
            })
            self.state["found"] = len(found)

        for source, root in self._roots():
            base = root / "models" if source in ("comfyui", "webui") else root
            for path, size in self._walk(base):
                extra = {}
                if source == "comfyui":
                    parts = path.relative_to(base).parts
                    if len(parts) > 1:
                        # the name ComfyUI itself uses: relative to the category folder
                        extra = {"comfy_folder": parts[0].lower(), "comfy_name": str(Path(*parts[1:]))}
                if path.name == "model_index.json":
                    self._add_diffusers(source, path.parent, add)
                else:
                    add(source, path, size, **extra)
        self._ollama_disk(add)
        found = self._merge_shards(found)
        found += self._ollama_api({i["name"] for i in found if i["source"] == "ollama"})
        self._tick("")
        self.items, self.finished = found, time.time()
        write_json(self.data / "scan.json", {"items": found, "installs": self.installs, "finished": self.finished})

    def _roots(self) -> Iterator[tuple[str, Path]]:
        env = os.environ
        yield from ((source, Path(path)) for source, path in self.installs)
        yield "lmstudio", self.home / ".lmstudio" / "models"
        yield "lmstudio", self.home / ".cache" / "lm-studio" / "models"
        hf = Path(env["HF_HOME"]) if env.get("HF_HOME") else self.home / ".cache" / "huggingface"
        yield "huggingface", hf / "hub"
        yield from (("folder", Path(f)) for f in self.settings["folders"])

    def _find_installs(self, starts: list[Path]) -> list[list[str]]:
        """Breadth-first search for ComfyUI and A1111/Forge, bounded in depth and time."""
        result: list[list[str]] = []
        if self.comfy_dir and Path(self.comfy_dir).is_dir():
            result.append(["comfyui", str(Path(self.comfy_dir))])
        queue = deque((p, 0) for p in starts)
        visited: set[str] = set()
        deadline = time.monotonic() + SEARCH_SECONDS
        while queue:
            folder, depth = queue.popleft()
            self._tick(folder)
            if time.monotonic() > deadline:
                self.state["truncated"] = True
                break
            real = os.path.realpath(folder)
            if real in visited:
                continue
            visited.add(real)
            try:
                source = "comfyui" if is_comfyui(folder) else "webui" if is_webui(folder) else None
                if source:
                    if [source, str(folder)] not in result:
                        result.append([source, str(folder)])
                    continue
                if depth < SEARCH_DEPTH:
                    with os.scandir(long_path(folder)) as entries:
                        queue.extend(
                            (folder / e.name, depth + 1) for e in entries
                            if e.name.lower() not in SKIP_DIRS and not e.name.startswith(".")
                            and e.is_dir(follow_symlinks=False)
                        )
            except OSError:
                continue
        return result

    def _walk(self, root: Path) -> Iterator[tuple[Path, int]]:
        stack, visited = [root], set()
        while stack:
            folder = stack.pop()
            self._tick(folder)
            real = os.path.realpath(folder)
            if real in visited:  # links and junctions may form loops
                continue
            visited.add(real)
            try:
                with os.scandir(long_path(folder)) as entries:
                    entries = sorted(entries, key=lambda e: e.name)
            except OSError:
                continue
            if any(e.name == "model_index.json" for e in entries):
                yield folder / "model_index.json", 0  # a diffusers model is one item, not many files
                continue
            for entry in entries:
                try:
                    if entry.is_dir():
                        if entry.name.lower() not in SKIP_DIRS:
                            stack.append(folder / entry.name)
                    elif os.path.splitext(entry.name)[1].lower() in MODEL_EXT:
                        yield folder / entry.name, entry.stat().st_size
                except OSError:
                    continue

    def _add_diffusers(self, source: str, folder: Path, add) -> None:
        size = 0
        for base, _, files in os.walk(long_path(folder)):
            for name in files:
                try:
                    size += os.path.getsize(os.path.join(base, name))
                except OSError:
                    pass
        index = read_json(folder / "model_index.json", {})
        repo = next((p for p in folder.parts if p.startswith("models--")), "")
        name = repo[len("models--"):].replace("--", "/") if repo else folder.name
        cls = str(index.get("_class_name", ""))
        family = next((f for start, f in (
            ("QwenImage21", "qwen-image-2.1"), ("QwenImage", "qwen-image"), ("StableDiffusionXL", "sdxl"),
            ("StableDiffusion3", "sd3"), ("StableDiffusion", "sd15"), ("Flux", "flux"),
        ) if cls.startswith(start)), "unknown")
        add(source, folder, size, name=name,
            info={"kind": "diffusers", "family": family, "format": "diffusers", "quant": ""})

    @staticmethod
    def _merge_shards(items: list[dict]) -> list[dict]:
        """model-00001-of-00003.safetensors and its siblings are one model."""
        result, groups = [], {}
        for item in sorted(items, key=lambda i: i["path"]):
            if not SHARD.search(item["path"]):
                result.append(item)
                continue
            key = SHARD.sub("", item["path"])
            if key in groups:
                groups[key]["size_bytes"] += item["size_bytes"]
            else:
                item["name"] = SHARD.sub("", item["name"])
                groups[key] = item
                result.append(item)
        return sorted(result, key=lambda i: i["name"].lower())

    # ---- Ollama ----
    def _ollama_disk(self, add) -> None:
        root = Path(os.environ.get("OLLAMA_MODELS") or self.home / ".ollama" / "models")
        manifests = root / "manifests"
        if not manifests.is_dir():
            return
        for path in sorted(p for p in manifests.rglob("*") if p.is_file()):
            self._tick(path.parent)
            parts = path.relative_to(manifests).parts
            if len(parts) < 4:
                continue
            owner = "" if parts[1] == "library" else parts[1] + "/"
            layers = read_json(path, {}).get("layers") or []
            layer = next((x for x in layers if str(x.get("mediaType", "")).endswith("image.model")), None)
            if layer:
                blob = root / "blobs" / str(layer.get("digest", "")).replace(":", "-")
                if blob.is_file():
                    try:
                        info = classify_gguf(read_gguf(blob), "", None)
                    except (OSError, ValueError, KeyError, struct.error):
                        info = {"kind": "unknown", "family": "unknown", "quant": ""}
                    add("ollama", blob, blob.stat().st_size, name=f"{owner}{parts[-2]}:{parts[-1]}",
                        info={**info, "format": "gguf"})

    def _ollama_api(self, known: set[str]) -> list[dict]:
        try:
            with httpx.Client(trust_env=False, timeout=1.5) as client:
                models = client.get(f"{self.ollama_url}/api/tags").raise_for_status().json()["models"]
            return [{
                "id": hashlib.sha1(("ollama:" + m["name"]).encode()).hexdigest()[:16], "name": m["name"],
                "size_bytes": m.get("size", 0), "path": "", "source": "ollama", "mtime": 0, "kind": "llm",
                "family": (m.get("details") or {}).get("family") or "unknown", "format": "gguf",
                "quant": (m.get("details") or {}).get("quantization_level") or "",
            } for m in models if m["name"] not in known]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return []
