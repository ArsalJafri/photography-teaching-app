"""Assemble the local, reviewed Photo Study edition from the frozen gallery."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from photo_probe import LINEAR

ROOT = Path(__file__).parent
GALLERY = ROOT / "results/lessons"


def samples(image, regions):
    for label, rect in regions.items():
        x, y, right, bottom = rect
        if not (0 <= x < right <= image.width and 0 <= y < bottom <= image.height):
            raise ValueError(f"Outside photograph: {label}")
        pixels = np.asarray(image.crop(rect))
        yield dict(label=label, rect=rect,
                   rgb=np.rint(np.median(pixels, axis=(0, 1))).astype(int).tolist(),
                   luminance=float(np.median(LINEAR[pixels] @ [.2126, .7152, .0722])))


def studies():
    gallery = {r["name"]: r for r in json.loads((GALLERY / "measurements.json").read_text())}
    credits = {item["id"]: item for item in json.loads((ROOT / "commons.json").read_text())}
    rows = []
    for source in ("composition.json", "studies.json"):
        for name, lessons in json.loads((ROOT / source).read_text()).items():
            photo = gallery[name]
            with Image.open(GALLERY / photo["image"]) as image:
                if list(image.size) != photo["dimensions"]:
                    raise ValueError(f"Changed dimensions for {name}")
                for mode, lesson in lessons.items():
                    if mode in ("crop", "foreground"):
                        continue
                    row = dict(name=name, dimensions=list(image.size), image=photo["image"],
                               mode=mode, study=lesson, reviewed=True, released=False)
                    if mode == "trace":
                        row["trace"] = photo["trace"]
                    elif mode == "framing":
                        row.update(framing=photo["framing"], color=photo["color"], crop=lessons["crop"],
                                   foreground=lessons["foreground"], trace=photo["trace"])
                    elif "regions" in lesson:
                        row[mode] = dict(areas=list(samples(image, lesson["regions"])))
                    if mode in ("color", "detailStudy"):
                        row["comparison"] = "olive.png" if mode == "color" else "soft-background.png"
                        source_info = credits[Path(name).stem]
                        row["credit"] = {k: source_info[k] for k in ("artist", "title", "license", "source")}
                    rows.append(row)
    return sorted(rows, key=lambda row: row["study"]["id"])


def recolor_fabric(image, lesson):
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in lesson["fabric"]], fill=255)
    rgb = LINEAR[np.asarray(image)]
    weights = np.array([.2126, .7152, .0722])
    luminance = rgb @ weights
    # Transfer the sampled hillside hue at each pixel’s original luminance.
    target = list(samples(image, lesson["regions"]))[1]["rgb"]
    olive = LINEAR[target]
    tint = olive / (olive @ weights) - 1
    # Taper saturation near white to avoid clipping highlights.
    amount = np.minimum(luminance, (1 - luminance) / tint.max())
    tinted = luminance[..., None] + amount[..., None] * tint
    encoded = np.interp(tinted, LINEAR, np.arange(256))
    return Image.composite(Image.fromarray(np.rint(encoded).astype(np.uint8)),
                           image, mask.filter(ImageFilter.GaussianBlur(2)))


def soften_background(image, lesson):
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in lesson["background"]], fill=255)
    # Blur only background pixels so the red clothing cannot bleed onto the hills.
    background = image.convert("RGBA")
    background.putalpha(mask)
    blurred = background.convert("RGBa").filter(
        ImageFilter.GaussianBlur(lesson["blur"])).convert("RGBA")
    return Image.composite(blurred.convert("RGB"), image, mask.filter(ImageFilter.GaussianBlur(2)))


def build(out):
    rows = studies()
    template = (ROOT / "lesson_preview.html").read_text()
    out.mkdir(parents=True, exist_ok=False)
    for filename in {row["image"] for row in rows}:
        (out / filename).write_bytes((GALLERY / filename).read_bytes())
    for row in rows:
        if "comparison" in row:
            with Image.open(GALLERY / row["image"]) as image:
                transform = recolor_fabric if row["mode"] == "color" else soften_background
                transform(image, row["study"]).save(out / row["comparison"])
    data = json.dumps(rows, ensure_ascii=False, indent=2)
    (out / "measurements.json").write_text(data)
    (out / "index.html").write_text(template.replace("/*DATA*/[]", data.replace("<", r"\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path, help="New directory for this edition")
    build(parser.parse_args().out)
