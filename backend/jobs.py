"""Single-worker job queue: one model, one image at a time."""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from engine import BaseEngine, EngineError, GenRequest, JobCancelled

log = logging.getLogger("imagegen")
ACTIVE = ("queued", "running")
KEEP_JOBS = 50


@dataclass
class Job:
    prompt: str
    model: str
    images: list[Image.Image]
    width: int
    height: int
    steps: int
    seed: int
    variants: int
    auto_size: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    status: str = "queued"
    progress: float = 0.0
    error: dict | None = None
    results: list[dict] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)

    def public(self) -> dict:
        return {k: getattr(self, k) for k in ("id", "model", "status", "progress", "error", "results", "variants")}


class JobQueue:
    def __init__(self, engine: BaseEngine, output_dir: str):
        self.engine = engine
        self.out = Path(output_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.jobs: dict[str, Job] = {}
        self.queue: queue.Queue[Job] = queue.Queue()
        threading.Thread(target=self._work, daemon=True).start()

    def submit(self, job: Job) -> Job:
        finished = [j for j in list(self.jobs.values()) if j.status not in ACTIVE]
        for old in finished[:-KEEP_JOBS]:
            self.jobs.pop(old.id, None)
        self.jobs[job.id] = job
        self.queue.put(job)
        return job

    def active(self) -> list[Job]:
        return [j for j in list(self.jobs.values()) if j.status in ACTIVE]

    def _work(self) -> None:
        while True:
            job = self.queue.get()
            try:
                self._run(job)
                job.status = "done"
            except JobCancelled:
                job.status = "cancelled"
            except EngineError as err:
                job.error, job.status = err.as_dict(), "error"
            except Exception as err:  # keep the worker alive for the next job
                log.exception("generation failed")
                job.error, job.status = {"code": "internal", "detail": str(err)}, "error"
            job.images = []

    def _run(self, job: Job) -> None:
        for i in range(job.variants):
            if job.cancel.is_set():
                raise JobCancelled
            job.status = "running"
            req = GenRequest(job.prompt, job.model, job.width, job.height, job.steps, job.seed + i, job.images,
                             job.auto_size)

            def progress(step: int, total: int, done: int = i) -> None:
                job.progress = round((done + step / max(1, total)) / job.variants, 4)

            image = self.engine.generate(req, progress, job.cancel.is_set)
            job.results.append(self._save(image, req))
            job.progress = (i + 1) / job.variants

    def _save(self, image: Image.Image, req: GenRequest) -> dict:
        now = time.time()
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
        name = f"{stamp}-{int(now * 1000) % 1000:03d}-{uuid.uuid4().hex[:6]}"
        image.save(self.out / f"{name}.png")
        meta = {
            "file": f"{name}.png", "model": req.model, "prompt": req.prompt, "seed": req.seed,
            "steps": req.steps, "width": image.width, "height": image.height, "created": now,
        }
        (self.out / f"{name}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return self._public(meta)

    @staticmethod
    def _public(meta: dict) -> dict:
        return {**meta, "url": f"/api/images/{meta['file']}"}

    def gallery(self, limit: int = 200) -> list[dict]:
        items = []
        for path in sorted(self.out.glob("*.json"), reverse=True):
            try:
                meta = json.loads(path.read_text(encoding="utf-8"))
                if (self.out / meta["file"]).is_file():
                    items.append(self._public(meta))
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if len(items) >= limit:
                break
        return items
