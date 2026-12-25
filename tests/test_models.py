"""Scanner, header readers and templates, using fake files with real header layouts."""
import json
import os
import struct
import time

import pytest

import comfy_graph
import templates
from comfy_engine import ComfyEngine
from engine import EngineError
from headers import identify
from library import ModelLibrary


def safetensors(path, tensors, pad=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    head = json.dumps({k: {"dtype": "F16", "shape": s, "data_offsets": [0, 0]} for k, s in tensors.items()}).encode()
    path.write_bytes(struct.pack("<Q", len(head)) + head + b"\0" * pad)
    return path


def gguf(path, **meta):
    def text(s):
        return struct.pack("<Q", len(s.encode())) + s.encode()

    body = b""
    for key, value in meta.items():
        body += text(key.replace("__", "."))
        if isinstance(value, str):
            body += struct.pack("<I", 8) + text(value)
        elif isinstance(value, list):
            body += struct.pack("<IIQ", 9, 8, len(value)) + b"".join(map(text, value))
        else:
            body += struct.pack("<II", 4, value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GGUF" + struct.pack("<IQQ", 3, 0, len(meta)) + body)
    return path


QWEN = {"txt_in.text_norm.weight": [4096], "modulation.1.weight": [9, 9], "transformer_blocks.0.img_mlp.proj.weight": [9, 9]}
ENCODER = {"model.visual.deepstack_merger_list.0.norm.weight": [9], "model.visual.merger.linear_fc2.weight": [4096, 9]}
VAE = {"decoder.middle.0.residual.0.gamma": [9], "decoder.upsamples.0.upsamples.0.residual.2.weight": [9],
       "decoder.head.2.weight": [4, 9, 1, 3, 3]}
P = "model.diffusion_model."
SDXL = {P + "input_blocks.0.0.weight": [320, 4, 3, 3], "conditioner.embedders.0.x": [1],
        P + "input_blocks.4.1.transformer_blocks.0.attn2.to_k.weight": [640, 2048]}


@pytest.fixture
def comfy(home):
    root = home / "Mening fayllarim ў" / "ComfyUI_windows_portable" / "ComfyUI"
    (root / "comfy").mkdir(parents=True)
    (root / "main.py").touch()
    return root / "models"


@pytest.fixture
def qwen(comfy):
    safetensors(comfy / "diffusion_models" / "sub" / "qwen_image_2.1_int8.safetensors", QWEN)
    safetensors(comfy / "text_encoders" / "qwen3vl_8b_bf16.safetensors", ENCODER, pad=500)
    safetensors(comfy / "text_encoders" / "qwen3vl_8b_int8.safetensors", ENCODER)
    safetensors(comfy / "text_encoders" / "qwen3.5_pe.safetensors", {"model.language_model.layers.0.x": [1]})
    safetensors(comfy / "vae" / "qwen_vae.safetensors", VAE)
    return comfy


def by_name(items):
    return {i["name"]: i for i in items}


# ---- headers ----
@pytest.mark.parametrize("tensors,kind,family", [
    (QWEN, "diffusion", "qwen-image-2.1"),
    ({"txt_norm.weight": [1], "transformer_blocks.0.img_mod.1.weight": [1]}, "diffusion", "qwen-image"),
    ({"double_blocks.0.img_attn.qkv.weight": [1], "single_blocks.0.linear1.weight": [1]}, "diffusion", "flux"),
    (SDXL, "checkpoint", "sdxl"),
    ({**SDXL, P + "input_blocks.0.0.weight": [320, 9, 3, 3]}, "checkpoint", "sdxl-inpaint"),
    ({k: ([320, 768] if "attn2" in k else v) for k, v in SDXL.items()}, "checkpoint", "sd15"),
    (ENCODER, "text_encoder", "qwen3-vl-8b"),
    (VAE, "vae", "qwen-image-2.1"),
    ({**VAE, "decoder.head.2.weight": [3, 9, 3, 3, 3]}, "vae", "wan"),
    ({"decoder.conv_in.weight": [1]}, "vae", "unknown"),
    ({"lora_unet_x.lora_down.weight": [1]}, "lora", "unknown"),
    ({"something": [1]}, "unknown", "unknown"),
])
def test_safetensors_families(tmp_path, tensors, kind, family):
    info = identify(safetensors(tmp_path / "m.safetensors", tensors))
    assert (info["kind"], info["family"]) == (kind, family)


def test_turbo_is_recognised_by_name(tmp_path):
    assert identify(safetensors(tmp_path / "Qwen_2.1_Turbo.safetensors", QWEN))["family"] == "qwen-image-2.1-turbo"


def test_gguf(tmp_path):
    a = identify(gguf(tmp_path / "a.gguf", general__architecture="qwen_image21", general__file_type=15,
                      tokenizer__ggml__tokens=["x"] * 5))
    assert a == {"kind": "diffusion", "family": "qwen-image-2.1", "format": "gguf", "quant": "Q4_K_M"}
    old = identify(gguf(tmp_path / "qwen-image-2.1-Q4.gguf", general__architecture="qwen_image"))
    assert old["family"] == "qwen-image-2.1"
    llm = {"general__architecture": "qwen3vl", "some__list": ["a", "b"], "qwen3vl__embedding_length": 4096}
    assert identify(gguf(tmp_path / "l.gguf", **llm))["kind"] == "llm"
    encoder = identify(gguf(tmp_path / "text_encoders" / "l.gguf", **llm))
    assert (encoder["kind"], encoder["family"]) == ("text_encoder", "qwen3-vl-8b")


@pytest.mark.parametrize("name", ["x.gguf", "x.safetensors", "x.ckpt"])
@pytest.mark.parametrize("data", [b"", b"GGUF\3\0", b"\xff" * 40, struct.pack("<Q", 4) + b"[1] "])
def test_damaged_files_do_not_crash(tmp_path, name, data):
    (tmp_path / name).write_bytes(data)
    assert identify(tmp_path / name)["kind"] == "unknown"


# ---- scanner ----
def test_every_source(home, comfy, make_library, tmp_path):
    safetensors(comfy / "checkpoints" / "xl.safetensors", SDXL)
    safetensors(home / "webui" / "models" / "Stable-diffusion" / "a1111.safetensors", SDXL)
    gguf(home / ".lmstudio" / "models" / "org" / "chat.gguf", general__architecture="llama")
    hub = home / ".cache" / "huggingface" / "hub" / "models--Qwen--Qwen-Image-2.1" / "snapshots" / "abc"
    safetensors(hub / "transformer" / "part.safetensors", QWEN, pad=100)
    (hub / "model_index.json").write_text('{"_class_name": "QwenImage21Pipeline"}')
    store = home / ".ollama" / "models"
    gguf(store / "blobs" / "sha256-1", general__architecture="gemma3")
    manifest = store / "manifests" / "registry.ollama.ai" / "library" / "gemma3" / "4b"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"layers": [{"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:1"}]}))
    extra = tmp_path / "extra"
    for i in (1, 2):
        safetensors(extra / f"big-0000{i}-of-00002.safetensors", QWEN, pad=50)
    (extra / "notes.txt").touch()
    (extra / "loop").symlink_to(extra)

    lib = make_library()
    lib.change_folder(str(extra), remove=False)
    lib.scan()
    items = by_name(lib.items)
    assert {n: i["source"] for n, i in items.items()} == {
        "xl.safetensors": "comfyui", "a1111.safetensors": "webui", "chat.gguf": "lmstudio",
        "Qwen/Qwen-Image-2.1": "huggingface", "gemma3:4b": "ollama", "big.safetensors": "folder",
    }
    assert items["Qwen/Qwen-Image-2.1"]["kind"] == "diffusers" and items["Qwen/Qwen-Image-2.1"]["size_bytes"] > 100
    assert items["big.safetensors"]["size_bytes"] > 100

    again = make_library()  # results survive a restart
    assert again.items == lib.items and again.finished
    (comfy / "checkpoints" / "xl.safetensors").unlink()
    again.scan(search_disks=False)
    assert "xl.safetensors" not in by_name(again.items)


def test_added_folder_may_hold_comfyui(comfy, make_library, tmp_path):
    safetensors(comfy / "checkpoints" / "one.safetensors", SDXL)
    lib = make_library()
    lib.scan()
    other = tmp_path / "D" / "AI" / "ComfyUI"
    (other / "comfy").mkdir(parents=True)
    (other / "main.py").touch()
    safetensors(other / "models" / "checkpoints" / "two.safetensors", SDXL)
    lib.change_folder(str(tmp_path / "D"), remove=False)
    lib.scan(search_disks=False)
    assert by_name(lib.items)["two.safetensors"]["source"] == "comfyui"
    lib.change_folder(str(tmp_path / "D"), remove=True)
    lib.scan(search_disks=False)
    assert set(by_name(lib.items)) == {"one.safetensors"}


def test_bad_folder(make_library):
    for path in ("", "relative", "/does/not/exist"):
        with pytest.raises(EngineError, match="bad_folder"):
            make_library().change_folder(path, remove=False)


def test_large_tree_and_cancel(home, comfy, make_library):
    folder = comfy / "loras"
    folder.mkdir(parents=True)
    head = json.dumps({"x.lora_down.weight": {"shape": [1]}}).encode()
    for i in range(10_000):
        (folder / f"{i}.safetensors").write_bytes(struct.pack("<Q", len(head)) + head)
    lib = make_library()
    began = time.monotonic()
    lib.scan()
    assert len(lib.items) == 10_000 and time.monotonic() - began < 20
    lib.cancel()
    before = lib.items
    lib._run(True)
    assert lib.items is before and not lib.status()["running"]


# ---- templates ----
def engine_for(lib, tmp_path):
    (tmp_path / "wf").mkdir(exist_ok=True)
    return ComfyEngine("http://127.0.0.1:9", str(tmp_path / "wf"), lib)


def graph(lib, name, images, edit=True, prompt="Put image 2 next to <image1>, not image 9"):
    item = by_name(lib.items)[name]
    plan, reason = templates.plan(item, lib.items)
    assert reason is None
    wf = templates.build(plan, edit)
    return comfy_graph.fill(wf, templates.tag_images(prompt, plan, images), ["i.png"] * images, 5, 33, 1024, 768)


def test_qwen_edit_follows_official_graph(qwen, make_library):
    lib = make_library()
    lib.scan()
    wf = graph(lib, "qwen_image_2.1_int8.safetensors", 2)
    assert wf["model"] == {"class_type": "UNETLoader", "inputs": {
        "unet_name": os.path.join("sub", "qwen_image_2.1_int8.safetensors"), "weight_dtype": "default"}}
    assert wf["clip"]["inputs"]["clip_name"] == "qwen3vl_8b_int8.safetensors"  # the smaller one
    assert wf["vae"]["inputs"]["vae_name"] == "qwen_vae.safetensors"
    encode = wf["encode"]["inputs"]
    assert encode["prompt"] == "Put <image2> next to <image1>, not image 9" and encode["negative_prompt"] == ""
    assert [k for k in encode if k.startswith("images.")] == ["images.image_1", "images.image_2"]
    assert wf["sample"]["inputs"]["latent_image"] == ["encode", 2]
    assert (wf["sample"]["inputs"]["steps"], wf["sample"]["inputs"]["cfg"]) == (33, 1.0)


def test_qwen_text_to_image_and_custom_size(qwen, make_library):
    lib = make_library()
    lib.scan()
    wf = graph(lib, "qwen_image_2.1_int8.safetensors", 0, edit=False)
    assert wf["sample"]["inputs"]["latent_image"] == ["latent", 0]
    assert (wf["latent"]["inputs"]["width"], wf["latent"]["inputs"]["height"]) == (1024, 768)
    assert not [n for n in wf.values() if n["class_type"] == "LoadImage"]


def test_turbo_uses_fixed_schedule(qwen, make_library, tmp_path):
    safetensors(qwen / "diffusion_models" / "qwen_turbo.safetensors", QWEN)
    lib = make_library()
    lib.scan()
    wf = graph(lib, "qwen_turbo.safetensors", 1)
    assert len(wf["sigmas"]["inputs"]["sigmas"].split(",")) == 9
    assert wf["noise"]["inputs"]["noise_seed"] == 5
    info = {m["name"]: m for m in engine_for(lib, tmp_path).models()}
    assert info["qwen_turbo"]["fixed_steps"] == 8 and info["qwen_image_2.1_int8"]["steps"] == 40
    assert info["qwen_turbo"]["max_images"] == 10


def test_gguf_uses_gguf_loaders(comfy, make_library):
    gguf(comfy / "unet" / "q.gguf", general__architecture="qwen_image21")
    gguf(comfy / "text_encoders" / "te.gguf", general__architecture="qwen3vl", qwen3vl__embedding_length=4096)
    safetensors(comfy / "vae" / "v.safetensors", VAE)
    lib = make_library()
    lib.scan()
    assert templates.plan(by_name(lib.items)["q.gguf"], lib.items)[1]["code"] == "missing_text_encoder"  # no mmproj
    gguf(comfy / "text_encoders" / "te-mmproj.gguf", general__architecture="clip")
    lib.scan()
    wf = graph(lib, "q.gguf", 0, edit=False)
    assert wf["model"] == {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": "q.gguf"}}
    assert wf["clip"] == {"class_type": "CLIPLoaderGGUF", "inputs": {"clip_name": "te.gguf", "type": "qwen_image"}}


def test_reasons(qwen, home, make_library, tmp_path):
    safetensors(home / ".lmstudio" / "models" / "outside.safetensors", QWEN)
    safetensors(qwen / "vae" / "misplaced.safetensors", QWEN)
    safetensors(qwen / "unet" / "flux.safetensors",
                {"double_blocks.0.img_attn.qkv.weight": [1], "single_blocks.0.linear1.weight": [1]})
    safetensors(qwen / "unet" / "own.safetensors", {"mystery": [1]})
    gguf(qwen / "unet" / "chat.gguf", general__architecture="llama")
    lib = make_library()
    lib.scan()
    engine = engine_for(lib, tmp_path)
    (tmp_path / "wf" / "My flow.json").write_text(json.dumps(
        {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "x\\flux.safetensors"}}}))
    found = by_name(engine.annotate(lib.items))
    assert {n: i["reason"]["code"] for n, i in found.items() if not i["runnable"]} == {
        "outside.safetensors": "not_in_comfyui", "misplaced.safetensors": "wrong_folder", "chat.gguf": "not_image_model",
        "own.safetensors": "no_template", "qwen3vl_8b_bf16.safetensors": "helper_file", "qwen3vl_8b_int8.safetensors": "helper_file",
        "qwen3.5_pe.safetensors": "helper_file", "qwen_vae.safetensors": "helper_file",
    }
    assert found["flux.safetensors"]["model"] == "My flow"
    (qwen / "vae" / "qwen_vae.safetensors").unlink()
    lib.scan()
    reason = by_name(engine.annotate(lib.items))["qwen_image_2.1_int8.safetensors"]["reason"]
    assert reason["code"] == "missing_vae" and "vae" in reason["detail"]


def test_api(qwen, make_library, make_client, tmp_path):
    lib = make_library()
    c = make_client(engine_for(lib, tmp_path), lib)
    c.post("/api/models/scan")
    for _ in range(500):
        if not c.get("/api/models/scan/status").json()["running"]:
            break
        time.sleep(0.01)
    items = by_name(c.get("/api/models").json()["items"])
    model = items["qwen_image_2.1_int8.safetensors"]["model"]
    assert c.post("/api/models/select", json={"model": "nope"}).json()["error"]["code"] == "unknown_model"
    assert c.post("/api/models/select", json={"model": model}).json() == {"active": model}
    assert make_library().settings["model"] == model
    assert c.get("/api/status").json()["active"] == model
    assert c.post("/api/models/folders", json={"path": "nope"}).json()["error"]["code"] == "bad_folder"
    folder = str(tmp_path)
    assert c.post("/api/models/folders", json={"path": folder}).json()["folders"] == [folder]
    assert c.post("/api/models/folders", json={"path": folder, "remove": True}).json()["folders"] == []
