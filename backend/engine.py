"""Engine interface and the GPU-free mock engine."""
from __future__ import annotations

import colorsys
import random
import time
from dataclasses import dataclass, field
from typing import Callable

from PIL import Image, ImageDraw

Progress = Callable[[int, int], None]
Cancelled = Callable[[], bool]


class EngineError(Exception):
    """`code` is translated by the frontend, `detail` is shown as is."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail

    def as_dict(self) -> dict:
        return {"code": self.code, "detail": self.detail}


class JobCancelled(Exception):
    pass


@dataclass
class GenRequest:
    prompt: str
    model: str
    width: int
    height: int
    steps: int
    seed: int
    images: list[Image.Image] = field(default_factory=list)
    auto_size: bool = False


class BaseEngine:
    name = "base"

    def status(self) -> dict:
        """{"ready": bool, "error": {"code", "detail"} | None}"""
        raise NotImplementedError

    def models(self) -> list[dict]:
        """[{"id", "name", "min_images", "max_images", "error"}]

        Optional keys: "steps" (recommended), "fixed_steps", "size" [w, h], "non_commercial".
        """
        raise NotImplementedError

    def annotate(self, items: list[dict]) -> list[dict]:
        """Add {"runnable", "model", "reason"} to models found on disk; "model" is an id from models()."""
        return [{**i, "runnable": False, "model": "", "reason": {"code": "mock_mode", "detail": ""}} for i in items]

    def check(self, model: str, image_count: int) -> dict:
        """Raise EngineError if this model cannot run with that many images."""
        info = next((m for m in self.models() if m["id"] == model), None)
        if info is None:
            raise EngineError("unknown_model", model)
        if info["error"]:
            raise EngineError(info["error"]["code"], info["error"]["detail"])
        if image_count < info["min_images"]:
            raise EngineError("too_few_images", str(info["min_images"]))
        if image_count > info["max_images"]:
            raise EngineError("too_many_images", str(info["max_images"]))
        return info

    def generate(self, req: GenRequest, progress: Progress, cancelled: Cancelled) -> Image.Image:
        raise NotImplementedError

    def release(self) -> None:
        """Free the video memory for a chat model."""


class MockEngine(BaseEngine):
    name = "mock"

    def __init__(self, step_delay: float = 0.04):
        self.step_delay = step_delay

    def status(self) -> dict:
        return {"ready": True, "error": None}

    def models(self) -> list[dict]:
        return [
            {"id": "mock-edit", "name": "Mock Edit", "min_images": 0, "max_images": 10, "error": None},
            {"id": "mock-fast", "name": "Mock Fast", "min_images": 0, "max_images": 3, "error": None},
            {"id": "mock-text", "name": "Mock Text", "min_images": 0, "max_images": 0, "error": None},
        ]

    def generate(self, req: GenRequest, progress: Progress, cancelled: Cancelled) -> Image.Image:
        for step in range(1, req.steps + 1):
            if cancelled():
                raise JobCancelled
            time.sleep(self.step_delay)
            progress(step, req.steps)
        rnd = random.Random(f"{req.model}:{req.seed}")
        r, g, b = colorsys.hsv_to_rgb(rnd.random(), 0.45, 0.45)
        img = Image.new("RGB", (req.width, req.height), (int(r * 255), int(g * 255), int(b * 255)))
        draw = ImageDraw.Draw(img)
        if req.images:
            tile = max(32, min(req.width // len(req.images), req.height // 2))
            for i, src in enumerate(req.images):
                thumb = src.convert("RGB")
                thumb.thumbnail((tile - 8, tile - 8))
                img.paste(thumb, (i * req.width // len(req.images) + 4, req.height // 4))
        draw.text((16, 16), f"MOCK  {req.model}\nseed {req.seed}", fill="white")
        return img


def make_engine(cfg: dict, library=None) -> BaseEngine:
    if cfg.get("mock"):
        return MockEngine()
    if cfg.get("backend") == "comfyui":
        from comfy_engine import ComfyEngine

        return ComfyEngine(cfg["comfy_url"], cfg["workflow_dir"], library, max_side=cfg["max_input_side"])
    raise ValueError(f"Unsupported backend: {cfg.get('backend')!r} (use \"comfyui\")")
