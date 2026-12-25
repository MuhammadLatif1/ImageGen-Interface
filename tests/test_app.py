import io
import time

import pytest
from PIL import Image

from engine import EngineError, MockEngine


def png(size=(400, 200), color="red"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def files(count):
    return [("images", (f"{i}.png", png(), "image/png")) for i in range(count)]


def wait(client, job_id):
    for _ in range(500):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.01)
    raise AssertionError("job did not finish")


GOOD = {"prompt": "a cat", "model": "mock-edit", "steps": 2}


def test_generate_variants_and_gallery(make_client):
    c = make_client()
    res = c.post("/api/generate", data={**GOOD, "seed": "7", "variants": 2}, files=files(2))
    assert res.status_code == 200, res.text
    job = wait(c, res.json()["id"])
    assert job["status"] == "done" and job["progress"] == 1
    assert [r["seed"] for r in job["results"]] == [7, 8]
    # auto size follows image 1 (2:1)
    assert (job["results"][0]["width"], job["results"][0]["height"]) == (1024, 512)
    assert c.get(job["results"][0]["url"]).headers["content-type"] == "image/png"
    assert {g["file"] for g in c.get("/api/gallery").json()} == {r["file"] for r in job["results"]}


def test_text_to_image_uses_default_size(make_client):
    c = make_client()
    job = wait(c, c.post("/api/generate", data=GOOD).json()["id"])
    assert (job["results"][0]["width"], job["results"][0]["height"]) == (768, 1024)


@pytest.mark.parametrize("change,count,code", [
    ({"prompt": "  "}, 0, "no_prompt"),
    ({"model": ""}, 0, "no_model"),
    ({"model": "nope"}, 0, "unknown_model"),
    ({"model": "mock-text"}, 1, "too_many_images"),
    ({}, 11, "too_many_images"),
    ({"steps": 999}, 0, "bad_settings"),
    ({"seed": "-1"}, 0, "bad_settings"),
    ({"seed": "4294967296"}, 0, "bad_settings"),
    ({"variants": 3}, 0, "bad_settings"),
    ({"width": 100, "height": 100}, 0, "bad_settings"),
])
def test_validation(make_client, change, count, code):
    res = make_client().post("/api/generate", data={**GOOD, **change}, files=files(count) or None)
    assert res.status_code == 400 and res.json()["error"]["code"] == code


def test_broken_image(make_client):
    res = make_client().post("/api/generate", data=GOOD, files=[("images", ("x.png", b"nope", "image/png"))])
    assert res.json()["error"]["code"] == "bad_image"


def test_cancel_running_and_queued(make_client):
    c = make_client(MockEngine(step_delay=0.02))
    first, second = (c.post("/api/generate", data={**GOOD, "steps": 150}).json()["id"] for _ in range(2))
    assert len(c.get("/api/jobs").json()) == 2
    for job_id in (second, first):
        c.post(f"/api/jobs/{job_id}/cancel")
    assert wait(c, first)["status"] == wait(c, second)["status"] == "cancelled"


def test_worker_survives_errors(make_client):
    class Flaky(MockEngine):
        fail = [EngineError("out_of_memory"), RuntimeError("boom")]

        def generate(self, *args):
            if self.fail:
                raise self.fail.pop(0)
            return super().generate(*args)

    c = make_client(Flaky(step_delay=0))
    jobs = [wait(c, c.post("/api/generate", data=GOOD).json()["id"]) for _ in range(3)]
    assert [j["status"] for j in jobs] == ["error", "error", "done"]
    assert [j["error"] and j["error"]["code"] for j in jobs] == ["out_of_memory", "internal", None]


def test_other_sites_are_refused(make_client):
    c = make_client()
    assert c.get("/api/status").status_code == 200
    assert c.get("/api/status", headers={"host": "evil.example"}).status_code == 403
    assert c.post("/api/generate", data=GOOD, headers={"origin": "https://evil.example"}).status_code == 403
    assert c.post("/api/generate", data=GOOD, headers={"origin": "http://127.0.0.1:7860"}).status_code == 200


def test_image_names_cannot_escape(make_client):
    assert make_client().get("/api/images/..%2f..%2fconfig.json").status_code == 404


def test_frontend_is_served(make_client):
    c = make_client()
    assert "app.js" in c.get("/").text and c.get("/app.js").status_code == 200
