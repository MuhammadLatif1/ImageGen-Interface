import copy
import json

import pytest

import comfy_graph
from config import ROOT
from engine import EngineError

SDXL = json.loads((ROOT / "workflows/templates/stable-diffusion/workflow.json").read_text(encoding="utf-8"))


def node(cls, title=None, **inputs):
    return {"class_type": cls, "inputs": inputs, **({"_meta": {"title": title}} if title else {})}


EDIT = {
    "1": node("LoadImage", image="old1.png"),
    "2": node("LoadImage", image="old2.png"),
    "10": node("LoadImage", image="old10.png"),
    "3": node("ImageScaleToTotalPixels", image=["2", 0]),
    "4": node("TextEncodeQwenImageEditPlus", prompt="old", clip=["9", 0], image1=["1", 0], image2=["3", 0], image3=["10", 0]),
    "5": node("TextEncodeQwenImageEditPlus", prompt="", clip=["9", 0], image1=["1", 0]),
    "6": node("EmptySD3LatentImage", width=64, height=64, batch_size=4),
    "7": node("KSampler", seed=["11", 0], steps=4, positive=["4", 0], negative=["5", 0], latent_image=["6", 0]),
    "8": node("SaveImage", images=["7", 0]),
    "9": node("CLIPLoader", clip_name="x"),
    "11": node("PrimitiveInt", value=1),
}


def fill(wf, images=()):
    return comfy_graph.fill(wf, "new", list(images), 99, 30, 768, 1024)


def test_fills_text_to_image():
    before = copy.deepcopy(SDXL)
    out = fill(SDXL)
    assert SDXL == before
    assert out["positive"]["inputs"]["text"] == "new" and out["negative"]["inputs"]["text"] == "blurry, low quality"
    assert (out["sample"]["inputs"]["seed"], out["sample"]["inputs"]["steps"]) == (99, 30)
    assert (out["latent"]["inputs"]["width"], out["latent"]["inputs"]["height"]) == (768, 1024)


def test_images_in_order_and_linked_seed():
    out = fill(EDIT, ["a", "b", "c"])
    assert [out[i]["inputs"]["image"] for i in ("1", "2", "10")] == ["a", "b", "c"]
    assert out["4"]["inputs"]["prompt"] == "new" and out["5"]["inputs"]["prompt"] == ""
    assert out["11"]["inputs"]["value"] == 99 and out["6"]["inputs"]["batch_size"] == 1


def test_unused_images_are_pruned():
    out = fill(EDIT, ["a"])
    assert not {"2", "3", "10"} & set(out)
    assert set(out["4"]["inputs"]) == {"prompt", "clip", "image1"}
    assert comfy_graph.image_range(EDIT) == (0, 3)


def test_required_image_is_reported():
    wf = copy.deepcopy(EDIT)
    wf["6"] = node("VAEEncode", pixels=["1", 0])
    assert comfy_graph.image_range(wf) == (1, 3)
    with pytest.raises(EngineError, match="too_few_images"):
        fill(wf)
    with pytest.raises(EngineError, match="too_many_images"):
        fill(wf, "abcd")


def test_titles_override_order():
    wf = copy.deepcopy(EDIT)
    wf["2"]["_meta"], wf["1"]["_meta"] = {"title": "IMG1"}, {"title": "img2"}
    wf["5"]["_meta"] = {"title": "PROMPT"}
    out = fill(wf, ["a", "b"])
    assert (out["2"]["inputs"]["image"], out["1"]["inputs"]["image"]) == ("a", "b")
    assert out["5"]["inputs"]["prompt"] == "new"


@pytest.mark.parametrize("wf,code", [
    ({"nodes": [], "links": []}, "workflow_ui_format"),
    ({}, "workflow_invalid"),
    ([1], "workflow_invalid"),
    ({"1": node("SaveImage")}, "workflow_no_prompt"),
    ({"1": node("CLIPTextEncode", text="")}, "workflow_no_output"),
])
def test_bad_workflows(wf, code):
    with pytest.raises(EngineError, match=code):
        fill(wf)
