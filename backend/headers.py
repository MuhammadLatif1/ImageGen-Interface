"""Identify model files from their headers only. Weights are never loaded."""
from __future__ import annotations

import json
import os
import re
import struct
import sys
from pathlib import Path

MODEL_EXT = {".gguf", ".safetensors", ".ckpt", ".pt", ".pth", ".onnx"}

FOLDER_KINDS = {
    "checkpoints": "checkpoint", "stable-diffusion": "checkpoint",
    "unet": "diffusion", "diffusion_models": "diffusion", "transformer": "diffusion",
    "text_encoders": "text_encoder", "text_encoder": "text_encoder", "clip": "text_encoder",
    "vae": "vae", "loras": "lora", "lora": "lora", "controlnet": "controlnet",
    "upscale_models": "upscaler", "esrgan": "upscaler", "clip_vision": "vision",
}

GGUF_QUANT = {
    0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1", 10: "Q2_K", 11: "Q3_K_S",
    12: "Q3_K_M", 13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K", 32: "BF16",
}
GGUF_IMAGE = {
    "qwen_image": "qwen-image", "qwen_image21": "qwen-image-2.1", "flux": "flux", "sd1": "sd15", "sdxl": "sdxl",
    "sd3": "sd3", "wan": "wan", "ltxv": "ltxv", "hyvid": "hunyuan-video", "hidream": "hidream",
    "aura": "auraflow", "cosmos": "cosmos", "lumina2": "lumina2",
}
QWEN3VL_SIZES = {2048: "qwen3-vl-2b", 2560: "qwen3-vl-4b", 4096: "qwen3-vl-8b"}


def long_path(path: str | Path) -> str:
    """Windows needs the \\\\?\\ prefix for paths over 260 characters."""
    text = str(path)
    if sys.platform == "win32" and len(text) > 240 and not text.startswith("\\\\"):
        return "\\\\?\\" + os.path.abspath(text)
    return text


def folder_kind(path: Path) -> str | None:
    for part in reversed(path.parts[:-1]):
        if kind := FOLDER_KINDS.get(part.lower()):
            return kind
    return None


# ---- GGUF ----
_SCALARS = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}


def read_gguf(path: str | Path) -> dict:
    """Scalar and string metadata up to the tokenizer section."""
    with open(long_path(path), "rb") as f:
        def unpack(fmt: str):
            data = f.read(struct.calcsize("<" + fmt))
            return struct.unpack("<" + fmt, data)[0]

        def string() -> str:
            size = unpack("Q")
            if size > 1 << 20:
                raise ValueError("string too long")
            return f.read(size).decode("utf-8", "replace")

        def value(kind: int):
            if kind == 8:
                return string()
            if kind == 9:
                item, count = unpack("I"), unpack("Q")
                if count > 1 << 20:
                    raise ValueError("array too long")
                if item in _SCALARS:
                    f.seek(count * struct.calcsize("<" + _SCALARS[item]), 1)
                else:
                    for _ in range(count):
                        value(item)
                return None
            return unpack(_SCALARS[kind])

        if f.read(4) != b"GGUF" or unpack("I") not in (2, 3):
            raise ValueError("not a supported GGUF file")
        unpack("Q")
        meta = {}
        for _ in range(min(unpack("Q"), 4096)):
            key = string()
            if key.startswith("tokenizer."):
                break
            meta[key] = value(unpack("I"))
        return meta


def classify_gguf(meta: dict, name: str, hint: str | None) -> dict:
    arch = str(meta.get("general.architecture") or "")
    out = {"quant": GGUF_QUANT.get(meta.get("general.file_type"), "")}
    if arch in GGUF_IMAGE:
        family = GGUF_IMAGE[arch]
        if family == "qwen-image" and re.search(r"2[._-]?1", name):
            family = "qwen-image-2.1"  # some converters keep the old architecture name
        return {**out, "kind": "diffusion", "family": family}
    if arch == "clip":
        return {**out, "kind": "vision", "family": "mmproj"}
    if arch in ("t5", "t5encoder"):
        return {**out, "kind": "text_encoder", "family": "t5"}
    if arch:
        family = arch
        if arch == "qwen3vl":
            family = QWEN3VL_SIZES.get(meta.get("qwen3vl.embedding_length"), "qwen3-vl")
        return {**out, "kind": "text_encoder" if hint == "text_encoder" else "llm", "family": family}
    return {**out, "kind": hint or "unknown", "family": "unknown"}


# ---- safetensors ----
def read_safetensors(path: str | Path) -> dict:
    size = os.path.getsize(long_path(path))
    with open(long_path(path), "rb") as f:
        length = struct.unpack("<Q", f.read(8))[0]
        if length > min(size, 100_000_000):
            raise ValueError("bad header length")
        header = json.loads(f.read(length))
    if not isinstance(header, dict):
        raise ValueError("bad header")
    return header


def _classify_safetensors(header: dict, hint: str | None) -> tuple[str, str]:
    keys = header.keys() - {"__metadata__"}

    def shape(key: str) -> list:
        return (header.get(key) or {}).get("shape") or []

    def has(prefix: str) -> bool:
        return any(k.startswith(prefix) for k in keys)

    if any(".lora_" in k or k.startswith("lora_") or ".lokr_" in k for k in keys):
        return "lora", "unknown"
    if has("control_model.") or has("controlnet_"):
        return "controlnet", "unknown"

    # text encoders
    if "model.visual.deepstack_merger_list.0.norm.weight" in keys:
        width = (shape("model.visual.merger.linear_fc2.weight") or [0])[0]
        return "text_encoder", QWEN3VL_SIZES.get(width, "qwen3-vl")
    if "encoder.block.0.layer.0.SelfAttention.k.weight" in keys:
        return "text_encoder", "t5"
    if "text_model.encoder.layers.0.mlp.fc1.weight" in keys:
        return "text_encoder", "clip"

    prefix = "model.diffusion_model."
    bundled = has(prefix)
    family = "unknown"

    def dit(key: str) -> bool:
        return key in keys or prefix + key in keys

    if dit("txt_in.text_norm.weight") and dit("modulation.1.weight"):
        family = "qwen-image-2.1"
    elif dit("txt_norm.weight") and dit("transformer_blocks.0.img_mod.1.weight"):
        family = "qwen-image"
    elif dit("double_blocks.0.img_attn.qkv.weight"):
        family = "flux" if dit("single_blocks.0.linear1.weight") and not dit(
            "txt_in.individual_token_refiner.blocks.0.norm1.weight") else "hunyuan-video"
        if dit("double_stream_modulation_img.lin.weight"):
            family = "flux2"
    elif dit("joint_blocks.0.context_block.attn.qkv.weight"):
        family = "sd3"
    elif dit("head.modulation"):
        family = "wan"
    elif dit("input_blocks.0.0.weight"):
        first = shape("input_blocks.0.0.weight") or shape(prefix + "input_blocks.0.0.weight")
        cross = "input_blocks.4.1.transformer_blocks.0.attn2.to_k.weight"
        context = (shape(cross) or shape(prefix + cross) or [0, 0])[-1]
        family = {2048: "sdxl", 1280: "sdxl-refiner", 768: "sd15", 1024: "sd21"}.get(context, "unknown")
        if len(first) > 1 and first[1] != 4 and family != "unknown":
            family += "-inpaint"
    if bundled and (has("first_stage_model.") or has("cond_stage_model.") or has("conditioner.") or has("vae.")):
        return "checkpoint", family
    if family != "unknown":
        return "diffusion", family

    if "decoder.middle.0.residual.0.gamma" in keys:
        head = shape("decoder.head.2.weight")
        new = "decoder.upsamples.0.upsamples.0.residual.2.weight" in keys and len(head) == 5 and head[2] == 1
        return "vae", "qwen-image-2.1" if new else "wan"
    if "decoder.conv_in.weight" in keys or has("first_stage_model.decoder."):
        return "vae", "unknown"
    if has("model.layers.0.") or has("model.language_model.layers.0."):
        return "text_encoder" if hint == "text_encoder" else "llm", "unknown"
    return hint or "unknown", "unknown"


def identify(path: Path) -> dict:
    """{"kind", "family", "format", "quant"}; unreadable files are reported as unknown, never raised."""
    ext = path.suffix.lower()
    hint = folder_kind(path)
    info = {"kind": hint or "unknown", "family": "unknown", "format": ext.lstrip("."), "quant": ""}
    try:
        if ext == ".gguf":
            info.update(classify_gguf(read_gguf(path), path.name.lower(), hint))
        elif ext == ".safetensors":
            info["kind"], info["family"] = _classify_safetensors(read_safetensors(path), hint)
    except (OSError, ValueError, KeyError, struct.error, RecursionError):
        info["kind"], info["family"] = "unknown", "unknown"
    # Turbo has the same layout as the base model and only differs in its weights and schedule.
    if info["kind"] == "diffusion" and info["family"] == "qwen-image-2.1" and "turbo" in path.name.lower():
        info["family"] = "qwen-image-2.1-turbo"
    return info
