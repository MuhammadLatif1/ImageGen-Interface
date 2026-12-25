"""Workflow templates: how to run a model file of a known family without a user-made workflow.

workflows/templates/<name>/manifest.json says which families it runs, which extra files (roles) it
needs and where file names go; workflow.json is the ComfyUI API-format graph.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import comfy_graph
from config import ROOT

PREFIX = "file:"
IMAGE_MODELS = ("diffusion", "checkpoint", "diffusers")


@lru_cache(maxsize=1)
def registry() -> dict[str, dict]:
    """family -> {"manifest", "workflow", "images"}"""
    found = {}
    for path in sorted((ROOT / "workflows" / "templates").glob("*/manifest.json")):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        graph = json.loads(path.with_name("workflow.json").read_text(encoding="utf-8"))
        entry = {"manifest": manifest, "workflow": graph, "images": comfy_graph.image_range(graph)}
        found.update(dict.fromkeys(manifest["families"], entry))
    return found


def model_id(item: dict) -> str:
    return PREFIX + item["id"]


def _has_mmproj(item: dict, items: list[dict]) -> bool:
    folder = Path(item["path"]).parent
    return any(i["family"] == "mmproj" and Path(i["path"]).parent == folder for i in items)


def _pick(kind: str, role: dict, items: list[dict]) -> dict | None:
    """Smallest matching file, .safetensors first: they load without extra nodes."""
    matches = [
        i for i in items
        if i["kind"] == kind and i.get("comfy_folder") in role["folders"] and i["family"] in role["families"]
        and (i["format"] != "gguf" or ("gguf_node" in role and _has_mmproj(i, items)))
    ]
    return min(matches, key=lambda i: (i["format"] == "gguf", i["size_bytes"]), default=None)


def plan(item: dict, items: list[dict]) -> tuple[dict | None, dict | None]:
    """(plan, None) if the file can run, otherwise (None, {"code", "detail"})."""

    def no(code: str, detail: str = ""):
        return None, {"code": code, "detail": detail}

    if item["kind"] == "llm":
        return no("not_image_model")
    if item["kind"] == "unknown":
        return no("unknown_type")
    if item["kind"] not in IMAGE_MODELS:
        return no("helper_file")
    entry = registry().get(item["family"])
    if entry is None or item["kind"] == "diffusers":
        return no("no_template")
    if item["source"] != "comfyui":
        return no("not_in_comfyui")
    manifest = entry["manifest"]
    main = manifest["model"]
    if item["kind"] != main["kind"]:
        return no("no_template")
    if item.get("comfy_folder") not in main["folders"]:
        return no("wrong_folder", "models/" + main["folders"][0])
    if item["format"] == "gguf" and "gguf_node" not in main:
        return no("no_template")
    files = [(main, item)]
    for name, role in manifest["roles"].items():
        part = _pick(name, role, items)
        if part is None:
            return no(f"missing_{name}", role["suggest"])
        files.append((role, part))
    return {**entry, "item": item, "files": files}, None


def describe(item: dict, plan: dict) -> dict:
    manifest = plan["manifest"]
    low, high = plan["images"]
    return {
        "id": model_id(item), "name": Path(item["name"]).stem, "min_images": low, "max_images": high, "error": None,
        "steps": manifest.get("steps"), "fixed_steps": manifest.get("fixed_steps"),
        "size": (manifest.get("sizes") or {}).get(item["family"]),
        "non_commercial": bool(manifest.get("non_commercial")),
    }


def build(plan: dict, edit: bool) -> dict:
    """The template with this PC's file names. `edit`: the output follows image 1."""
    graph = json.loads(json.dumps(plan["workflow"]))
    for role, item in plan["files"]:
        node = graph[role["node"]]
        node["inputs"][role["input"]] = item["comfy_name"]
        if item["format"] == "gguf":
            node["class_type"] = role["gguf_node"]
            for extra in ("weight_dtype", "device"):
                node["inputs"].pop(extra, None)
    latent = plan["manifest"].get("edit_latent")
    if edit and latent:
        graph[latent["node"]]["inputs"][latent["input"]] = latent["link"]
    return graph


def tag_images(prompt: str, plan: dict | None, count: int) -> str:
    """`image 2` in the UI becomes the notation the model was trained on, e.g. `<image2>`."""
    tag = plan and plan["manifest"].get("image_tag")
    if not tag:
        return prompt

    def swap(match: re.Match) -> str:
        n = int(match[1])
        return tag.replace("{n}", str(n)) if 1 <= n <= count else match[0]

    return re.sub(r"(?<![<\w])image ?(\d{1,2})\b(?!>)", swap, prompt, flags=re.I)
