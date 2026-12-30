"""Compare automatic proposals across simulated variants of the same scene."""
import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from lessons import analyze, color_planes, grid, shifted_medians
from photo_probe import LINEAR, patch


def overlaps(original, proposal, factor):
    left, top, right, bottom = original["rect"]
    x0, y0, x1, y1 = proposal["rect"]
    return (min(right, factor[0]*x1) > max(left, factor[0]*x0)
            and min(bottom, factor[1]*y1) > max(top, factor[1]*y0))


def corresponding(first, second, factor):
    if first["status"] != "candidate" or second["status"] != "candidate":
        return False
    return all(overlaps(a, b, factor) for a, b in zip(first["areas"], second["areas"], strict=True))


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
    return all(np.median(patch(plane, rect)) > 0 for plane, rect in
               zip(color_planes(np.asarray(variant)), rects, strict=True))


def variants(image):
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    yield "jpeg85", Image.open(buffer).convert("RGB")
    yield "half", image.resize((max(1, image.width//2), max(1, image.height//2)), Image.Resampling.LANCZOS)


def color_scores(planes, rects):
    """Measure the same lower quartiles and one-pixel shifts as the selector."""
    quartiles = [float(np.quantile(patch(plane, rect), .25))
                 for plane, rect in zip(planes, rects, strict=True)]
    leads = [min(shifted_medians(plane, rect))
             for plane, rect in zip(planes, rects, strict=True)]
    return dict(rects=rects, quartiles=quartiles, minimum_shifted=leads,
                score=max(0, quartiles[0])*max(0, quartiles[1]))


def color_replay(original, size, variant):
    """Separate proportional transfer, same grid cells and independent selection."""
    factor = (size[0]/variant.width, size[1]/variant.height)
    rgb = np.asarray(variant)
    y = LINEAR[rgb] @ [.2126, .7152, .0722]
    proposed = analyze(variant, y)["color"]
    result = dict(dimensions=variant.size, transferred=transferred("color", original, variant, y, factor),
                  proposal=proposed, both_overlap=corresponding(original, proposed, factor))
    if min(variant.size) < 18:
        result["same_cells"] = None
        return result
    xs, ys, _ = grid(size)
    vx, vy, side = grid(variant.size)
    cells = []
    for area in original["areas"]:
        x, y0 = area["rect"][:2]
        col, row = list(xs).index(x), list(ys).index(y0)
        if col >= len(vx) or row >= len(vy):
            break
        left, top = int(vx[col]), int(vy[row])
        cells.append([left, top, left+side, top+side])
    planes = color_planes(rgb)
    result["same_cells"] = color_scores(planes, cells) if len(cells) == 2 else None
    if proposed["status"] == "candidate":
        result["selected"] = color_scores(planes, [a["rect"] for a in proposed["areas"]])
        result["overlap"] = {
            label: overlaps(a, b, factor)
            for label, a, b in zip(("red", "green"), original["areas"], proposed["areas"], strict=True)}
    return result


def color_audit(root, out):
    checks = []
    for row in json.loads((root / "measurements.json").read_text()):
        if row.get("color", {}).get("status") != "candidate":
            continue
        with Image.open(root / row["image"]) as image:
            rgb = np.asarray(image)
            original = analyze(image, LINEAR[rgb] @ [.2126, .7152, .0722])["color"]
            if original != row["color"]:
                raise ValueError(f"Cannot reproduce original selection for {row['name']}")
            checks.append(dict(source=row["name"], dimensions=image.size, original=original,
                               simulated={name: color_replay(original, image.size, variant)
                                          for name, variant in variants(image)}))
    out.mkdir(parents=True, exist_ok=False)
    (out / "color.json").write_text(json.dumps(checks, indent=2))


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--color-audit", nargs=2, metavar=("GALLERY", "OUT"), type=Path)
    args = parser.parse_args()
    if args.color_audit:
        color_audit(*args.color_audit)
    else:
        main()
