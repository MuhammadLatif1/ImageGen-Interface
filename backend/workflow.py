"""Fill ComfyUI API-format workflows with a prompt, images, seed, steps and size.

Nodes are found automatically. Node titles PROMPT, IMG1..IMG10 and SIZE override that.
"""
from __future__ import annotations

import copy
import re

from engine import EngineError

TEXT_FIELDS = ("text", "prompt", "value", "string")
OUTPUT_CLASSES = ("SaveImage", "PreviewImage")


def is_link(value) -> bool:
    return isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], int)


def _title(node: dict) -> str:
    return str((node.get("_meta") or {}).get("title", "")).strip().upper()


def _order(node_id: str):
    return (0, int(node_id), "") if node_id.isdigit() else (1, 0, node_id)


def validate(wf) -> None:
    if isinstance(wf, dict) and "nodes" in wf and "links" in wf:
        raise EngineError("workflow_ui_format")
    if not isinstance(wf, dict) or not wf or not all(
        isinstance(n, dict) and "class_type" in n and isinstance(n.get("inputs"), dict) for n in wf.values()
    ):
        raise EngineError("workflow_invalid")


def image_nodes(wf: dict) -> list[str]:
    titled = [(int(m[1]), i) for i, n in wf.items() if (m := re.fullmatch(r"IMG(\d+)", _title(n)))]
    if titled:
        return [i for _, i in sorted(titled)]
    return sorted((i for i, n in wf.items() if n["class_type"] == "LoadImage"), key=_order)


def file_names(wf: dict) -> set[str]:
    """Base names of model files mentioned in loader nodes."""
    values = (v for n in wf.values() for v in n["inputs"].values() if isinstance(v, str))
    return {re.split(r"[\\/]", v)[-1] for v in values if re.search(r"\.(gguf|safetensors|ckpt|pth?|onnx)$", v, re.I)}


def _optional_input(node: dict, name: str) -> bool:
    cls = node["class_type"]
    return (
        ("TextEncode" in cls and name.startswith("image"))
        or (cls == "ReferenceLatent" and name == "latent")
        or (cls == "ImageStitch" and name == "image2")
    )


def _remove_node(wf: dict, node_id: str) -> None:
    """Drop an unused image loader and every node that cannot work without it."""
    pending = [node_id]
    while pending:
        gone = pending.pop()
        if wf.pop(gone, None) is None:
            continue
        for other_id, node in list(wf.items()):
            for name, value in list(node["inputs"].items()):
                if not (is_link(value) and value[0] == gone):
                    continue
                if _optional_input(node, name):
                    del node["inputs"][name]
                elif "Sampler" in node["class_type"] or node["class_type"] in OUTPUT_CLASSES:
                    raise EngineError("too_few_images")
                else:
                    pending.append(other_id)


def _text_target(wf: dict, node_id: str) -> tuple[str, str] | None:
    """Follow links upstream from a node to the first literal text field."""
    queue, seen = [node_id], set()
    while queue:
        current = queue.pop(0)
        if current in seen or current not in wf:
            continue
        seen.add(current)
        inputs = wf[current]["inputs"]
        for name in TEXT_FIELDS:
            if isinstance(inputs.get(name), str):
                return current, name
        links = [(k, v[0]) for k, v in inputs.items() if is_link(v)]
        # text first, then conditioning; never wander into model/clip/image branches
        queue += [v for k, v in links if k in TEXT_FIELDS]
        queue += [v for k, v in links if k in ("positive", "conditioning", "guider")]
    return None


def _prompt_target(wf: dict) -> tuple[str, str]:
    for node_id, node in wf.items():
        if _title(node) == "PROMPT" and (hit := _text_target(wf, node_id)):
            return hit
    for node in wf.values():
        for name in ("positive", "guider", "conditioning"):
            link = node["inputs"].get(name)
            if is_link(link) and (hit := _text_target(wf, link[0])):
                return hit
    encoders = [i for i, n in wf.items() if "TextEncode" in n["class_type"]]
    if len(encoders) == 1 and (hit := _text_target(wf, encoders[0])):
        return hit
    raise EngineError("workflow_no_prompt")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _set_number(wf: dict, node: dict, name: str, value: int) -> None:
    current = node["inputs"].get(name)
    if _is_number(current):
        node["inputs"][name] = value
    elif is_link(current) and current[0] in wf:
        source = wf[current[0]]["inputs"]
        if _is_number(source.get("value")):
            source["value"] = value


def fill(wf: dict, prompt: str, images: list[str], seed: int, steps: int, width: int, height: int) -> dict:
    validate(wf)
    wf = copy.deepcopy(wf)
    slots = image_nodes(wf)
    unused = slots[len(images):]
    if len(images) > len(slots):
        raise EngineError("too_many_images", str(len(slots)))
    for node_id, name in zip(slots, images):
        wf[node_id]["inputs"]["image"] = name
    for node_id in unused:
        _remove_node(wf, node_id)
    if not any(n["class_type"] in OUTPUT_CLASSES or "SaveImage" in n["class_type"] for n in wf.values()):
        raise EngineError("too_few_images" if unused else "workflow_no_output")

    node_id, name = _prompt_target(wf)
    wf[node_id]["inputs"][name] = prompt

    sized = [n for n in wf.values() if _title(n) == "SIZE"] or [
        n for n in wf.values() if n["class_type"].startswith("Empty") and "Latent" in n["class_type"]
    ]
    for node in sized:
        for name, value in (("width", width), ("height", height), ("batch_size", 1)):
            _set_number(wf, node, name, value)
    for node in list(wf.values()):
        for name, value in (("seed", seed), ("noise_seed", seed), ("steps", steps)):
            _set_number(wf, node, name, value)
    return wf


def image_range(wf: dict) -> tuple[int, int]:
    """Smallest and largest number of images the workflow can run with."""
    most = min(10, len(image_nodes(wf)))
    for count in range(most + 1):
        try:
            fill(wf, "x", ["x"] * count, 0, 1, 64, 64)
            return count, most
        except EngineError as err:
            if err.code != "too_few_images":
                raise
    raise EngineError("workflow_invalid")
