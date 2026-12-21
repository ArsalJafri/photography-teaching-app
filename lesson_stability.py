"""Compare automatic proposals across simulated variants of the same scene."""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from lessons import analyze
from photo_probe import LINEAR, patch


def corresponding(first, second, factor):
    if first["status"] != "candidate" or second["status"] != "candidate":
        return False
    for original, proposal in zip(first["areas"], second["areas"], strict=True):
        left, top, right, bottom = original["rect"]
        x0, y0, x1, y1 = proposal["rect"]
        if min(right, factor[0]*x1) <= max(left, factor[0]*x0):
            return False
        if min(bottom, factor[1]*y1) <= max(top, factor[1]*y0):
            return False
    return True


def transferred(kind, original, variant, y, factor):
    """Check the original comparison after rescaling its bounds onto the variant."""
    if original["status"] != "candidate":
        return None
    rects = []
    for area in original["areas"]:
        rect = [round(value/factor[i % 2]) for i, value in enumerate(area["rect"])]
        if rect[2] <= rect[0] or rect[3] <= rect[1]:
            return False
        rects.append(rect)
    if kind == "tone":
        return bool(np.median(patch(y, rects[0])) - np.median(patch(y, rects[1])) > 1e-6)
    red, green, blue = np.moveaxis(np.asarray(variant, dtype=np.int16), 2, 0)
    return bool(np.median(patch(red-2*np.maximum(green, blue), rects[0])) > 0
                and np.median(patch(green-np.maximum(red, blue), rects[1])) > 0)


def variants(image):
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    yield "jpeg85", Image.open(buffer).convert("RGB")
    yield "half", image.resize((max(1, image.width//2), max(1, image.height//2)), Image.Resampling.LANCZOS)


def main():
    root = Path("results/lessons")
    checks = []
    for row in json.loads((root / "measurements.json").read_text()):
        if "image" not in row:
            continue
        with Image.open(root / row["image"]) as image:
            for name, variant in variants(image):
                y = LINEAR[np.asarray(variant)] @ [.2126, .7152, .0722]
                result = analyze(variant, y)
                factor = (image.width/variant.width, image.height/variant.height)
                check = dict(source=row["name"], simulated=name, results=result)
                for kind in ("color", "tone"):
                    if row[kind]["status"] == "candidate":
                        check[kind+"_transferred"] = transferred(kind, row[kind], variant, y, factor)
                    check[kind] = corresponding(row[kind], result[kind], factor)
                checks.append(check)
    (root / "stability.json").write_text(json.dumps(checks, indent=2))
    for name in ("jpeg85", "half"):
        group = [check for check in checks if check["simulated"] == name]
        for kind in ("color", "tone"):
            candidates = [c["source"] for c in group if c["results"][kind]["status"] == "candidate"]
            print(name, kind, len(candidates), "proposed,", sum(c[kind] for c in group), "both locations overlap")
            if kind == "color":
                print(candidates)
            print("Original relation holds:", sum(c.get(kind+"_transferred", False) for c in group))


if __name__ == "__main__":
    main()
