"""Local foreground evaluation. Reviewed points never enter the segmentation request."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from benchmark import OUT, sources
from photo_probe import compare_tone, render, tone

FOLDER = Path("results/foreground")


def prepare():
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in [row["id"] for row in sources("held")]:
        with Image.open(OUT / f"{name}.png") as image:
            image.save(FOLDER / f"{name}.png")
    variants = json.loads(Path("manifest.json").read_text())["variants"]
    for item in variants:
        if item["id"] in ("source", "export"):
            image, _ = render(Path(item["path"]), {"rendering": []})
            image.save(FOLDER / (item["id"]+".png"))


def collect():
    paths = [path for path in sorted(FOLDER.glob("*.png")) if not path.stem.endswith("-overlay") and not path.with_suffix(".pgm").exists()]
    if paths:
        subprocess.run(["swift", "foreground.swift", *paths], check=True)


def measure_mask(y, labels):
    instances = np.unique(labels)
    if not instances.any():
        return dict(status="uncomparable", reason="no_foreground")
    if 0 not in instances:
        return dict(status="uncomparable", reason="no_background")
    if len(instances) != 2:
        return dict(status="uncomparable", reason="multiple_instances")
    return compare_tone(y[labels != 0], y[labels == 0])


def targets():
    # The manual contact sheet used 200 by 200 cells. Map one cell pixel
    # to its corresponding patch on the upright, full-size raster.
    marks = json.loads(Path("tone_targets.json").read_text())
    reviewed = {}
    for name, (detail, subject, background) in marks.items():
        with Image.open(FOLDER / (name+".png")) as image:
            def region(point):
                x, y = point
                return [round(x*image.width/200), round(y*image.height/200),
                        round((x+1)*image.width/200), round((y+1)*image.height/200)]
            reviewed[name] = (detail, dict(subject=region(subject), background=region(background)))
    for row in json.loads(Path("manifest.json").read_text())["variants"]:
        if row["id"] in ("source", "export"):
            reviewed[row["id"]] = ("shirt and street", row["regions"])
    return reviewed


def evaluate(path, reviewed):
    image, y = render(path.with_suffix(".png"), {"rendering": []})
    with Image.open(path) as mask:
        labels = np.asarray(mask.resize(image.size, Image.Resampling.NEAREST))
    result = dict(name=path.stem, automatic=measure_mask(y, labels), released=False)
    overlay = image.copy()
    overlay.paste((30, 220, 220), mask=Image.fromarray((labels != 0).astype("uint8") * 90))
    if path.stem in reviewed:
        detail, regions = reviewed[path.stem]
        result["detail"] = detail
        result["manual"] = tone(y, regions, [0, 0, *image.size])
        draw = ImageDraw.Draw(overlay)
        for key, color in (("subject", "yellow"), ("background", "magenta")):
            x0, y0, x1, y1 = regions[key]
            draw.rectangle((x0, y0, x1-1, y1-1), outline=color, width=1)
            draw.circle(((x0+x1)/2, (y0+y1)/2), max(9, image.width//90), outline=color, width=2)
            result[key+"_coverage"] = float(np.mean(labels[y0:y1, x0:x1] != 0))
    overlay.save(FOLDER / (path.stem+"-overlay.png"))
    return result


def report():
    reviewed = targets()
    paths = sorted(FOLDER.glob("*.pgm"))
    rows = [evaluate(path, reviewed) for path in paths]
    lines = ["# Foreground brightness experiment", "",
             "Cyan shows detected foreground. Yellow and magenta rings locate the manually marked subject "
             "and background patches. Each difference is linear foreground luminance minus background luminance.", "",
             "| Photo | Detail | Subject covered | Background covered | Patch difference | Mask difference |",
             "|---|---|---:|---:|---:|---:|"]
    for row in rows:
        name = row["name"]
        cells = [f"[{name}]({name}-overlay.png)", row.get("detail", "—")]
        if "manual" in row:
            cells.extend([f"{row['subject_coverage']:.1%}", f"{row['background_coverage']:.1%}",
                          f"{row['manual']['difference']:+.5f}"])
        else:
            cells.extend(["—"] * 3)
        auto = row["automatic"]
        cells.append(f"{auto['difference']:+.5f}" if auto["status"] == "ok" else auto["reason"])
        lines.append("| " + " | ".join(cells) + " |")
    (FOLDER / "brightness.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    (FOLDER / "brightness.json").write_text(json.dumps(rows, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "collect", "score"])
    stage = parser.parse_args().stage
    if stage == "prepare":
        prepare()
    elif stage == "collect":
        collect()
    else:
        report()


if __name__ == "__main__":
    main()
