"""Prepare reviewed local pilot images and collect detector outputs on identical PNGs."""

import argparse
import base64
import http.client
import json
from pathlib import Path
import subprocess
import time

from PIL import Image, ImageOps

from photo_probe import render


ROOT = Path("fixtures/Photography_Teaching_App_Test_Images")
OUT = Path("results/pilot")
PROMPT = "Find human faces. Return ONLY JSON {\"faces\":[[left,top,right,bottom]]} using integer coordinates normalized to 0..1000, origin top left. Include partially occluded visible faces. Return an empty list if none."


def prepare():
    cases = []

    def add(name, group, image, *, crop=None, points=(), kind="photo", simulated=False, review="no_visible_face"):
        reviewed = crop or [0, 0, *image.size]
        image.save(OUT / f"{name}-input.png")
        image.crop(reviewed).save(OUT / f"{name}.png")
        cases.append(dict(name=name, group=group, crop=reviewed, points=points,
                          kind=kind, simulated=simulated, review=review))

    bounds = [0, 436, 707, 966]
    for name, pattern in [("photographer", "*photographer*.webp"),
                          ("pagoda", "*pagoda*.webp"), ("doorway", "*doorway*.jpeg")]:
        screen, _ = render(next(ROOT.rglob(pattern)), {"rendering": []})
        scene = screen.crop(bounds)
        points = [[472, 258]] if name == "photographer" else []
        review = {"photographer": "occluded", "doorway": "silhouette", "pagoda": "no_visible_face"}[name]
        add(name, name, screen, crop=bounds, points=points, kind="screenshot", review=review)
        add(name+"-crop", name, scene, points=points, review=review)
        if name == "photographer":
            add("center", name, scene.crop((238, 0, 706, 530)), points=[[234, 258]], simulated=True, review=review)
            double = Image.new("RGB", (1414, 530))
            double.paste(scene)
            double.paste(ImageOps.mirror(scene), (707, 0))
            add("two", name, double, points=[[472, 258], [941, 258]], simulated=True, review="multiple")

    dark, _ = render(ROOT / "earthrise/Earthrise_export.jpg", {"rendering": []})
    add("earth", "earth", dark)
    viewport = Image.new("RGB", (1080, 1520))
    viewport.paste(dark, (0, 220))
    add("earth-screen", "earth", viewport, crop=[0, 220, 1080, 1300],
        kind="screenshot", simulated=True)
    grid, _ = render(next(ROOT.rglob("*grid-only.png")), {"rendering": []})
    add("grid", "photographer", grid, crop=[0, 814, 1320, 1804], kind="graphic", review="no_scene")
    return cases


def predict(path, prompt=PROMPT):
    url = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
    parts = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": url}}]
    payload = dict(model="gemma-4-12b-it-mlx", messages=[dict(role="user", content=parts)],
                   temperature=0, max_tokens=512, stream=False)
    conn = http.client.HTTPConnection("127.0.0.1", 1234, timeout=180)
    start = time.perf_counter()
    conn.request("POST", "/v1/chat/completions", json.dumps(payload), {"Content-Type": "application/json"})
    response = conn.getresponse()
    data = response.read()
    elapsed = time.perf_counter() - start
    conn.close()
    if response.status != 200:
        raise RuntimeError(f"Local inference returned HTTP {response.status}")
    return {"response": json.loads(data), "seconds": elapsed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "vision", "model"])
    stage = parser.parse_args().stage
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = OUT / "cases.json"
    if stage == "prepare":
        manifest.write_text(json.dumps(prepare(), indent=2))
        return
    cases = json.loads(manifest.read_text())
    paths = [OUT / (case["name"] + ".png") for case in cases]
    if stage == "vision":
        output = subprocess.check_output(["swift", "face_boxes.swift", *paths], text=True)
        for path, line in zip(paths, output.splitlines(), strict=True):
            path.with_suffix(".vision.json").write_text(line)
    else:
        for path in paths:
            result = predict(path)
            path.with_suffix(".model.json").write_text(json.dumps(result))
            print(path.name, round(result["seconds"], 2), flush=True)


if __name__ == "__main__":
    main()
