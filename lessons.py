"""Research preview of automatic local comparisons on upright SDR photographs."""
import argparse
import json
from pathlib import Path
from itertools import product

import numpy as np

from photo_probe import InvalidImage, composition, patch, render, tone
from traces import detect


def grid(size):
    width, height = size
    pitch = min(width, height) / 18
    side = max(3, int(pitch))
    def starts(length):
        count = int(length / max(3, pitch) + 1e-8)
        return np.clip(np.rint(np.arange(count)*max(3, pitch)).astype(int), 1, length-side-1)
    return starts(width), starts(height), side


def neighborhoods(array, layout):
    """Keep cell positions proportional even when the pitch is fractional."""
    xs, ys, side = layout
    windows = np.lib.stride_tricks.sliding_window_view(array, (side, side))
    return windows[ys[:, None], xs]


def nearby_pair(first, second, combine, offsets=(-2, 0, 2)):
    # Two cell widths between centers leaves room to move each mark independently.
    best = 0
    pair = None
    for dy, dx in product(offsets, repeat=2):
        if dx == dy == 0:
            continue
        rows, cols = first.shape
        top, left = max(0, -dy), max(0, -dx)
        bottom, right = min(rows, rows-dy), min(cols, cols-dx)
        if bottom <= top or right <= left:
            continue
        a = first[top:bottom, left:right]
        b = second[top+dy:bottom+dy, left+dx:right+dx]
        scores = combine(a, b)
        index = np.argmax(scores)
        if scores.flat[index] > best:
            best = scores.flat[index]
            row, col = np.unravel_index(index, scores.shape)
            y, x = int(row)+top, int(col)+left
            pair = [(x, y), (x+dx, y+dy)]
    return pair


def area(rgb, y, point, layout):
    xs, ys, side = layout
    left, top = int(xs[point[0]]), int(ys[point[1]])
    rect = [left, top, left+side, top+side]
    swatch = np.median(patch(rgb, rect), axis=(0, 1))
    return dict(rect=rect, rgb=np.rint(swatch).astype(int).tolist(),
                luminance=float(np.median(patch(y, rect))))


def shifted_medians(plane, rect):
    x, y, right, bottom = rect
    return [float(np.median(plane[y+j:bottom+j, x+i:right+i]))
            for i, j in product((-1, 0, 1), repeat=2)]


def color_planes(rgb):
    """Signed red and green leads used for both selection and replay."""
    red, green, blue = np.moveaxis(rgb.astype(np.int16), 2, 0)
    return red-2*np.maximum(green, blue), green-np.maximum(red, blue)


def analyze(image, y):
    rgb = np.asarray(image)
    result = {key: dict(status="withheld", reason="no_stable_pair") for key in ("color", "tone")}
    if min(image.size) < 18:
        return result
    layout = grid(image.size)
    cells = neighborhoods(y, layout)
    low, high = np.quantile(cells, [.25, .75], axis=(2, 3))
    pair = nearby_pair(low, high, np.subtract)
    if pair:
        a, b = [area(rgb, y, point, layout) for point in pair]
        margin = min(shifted_medians(y, a["rect"])) - max(shifted_medians(y, b["rect"]))
        if margin > 1e-6:
            values = tone(y, dict(subject=a["rect"], background=b["rect"]), [0, 0, *image.size])
            result["tone"] = dict(status="candidate", areas=[a, b],
                                  difference=values["difference"], minimum_shifted_difference=margin)

    planes = color_planes(rgb)
    strengths = [np.quantile(neighborhoods(plane, layout), .25, axis=(2, 3)) for plane in planes]
    pair = nearby_pair(*strengths, lambda a, b: np.maximum(a, 0)*np.maximum(b, 0),
                       offsets=(-4, -3, -2, 0, 2, 3, 4))
    if pair:
        areas = [area(rgb, y, point, layout) for point in pair]
        leads = [min(shifted_medians(plane, region["rect"]))
                 for plane, region in zip(planes, areas, strict=True)]
        if min(leads) > 0:
            result["color"] = dict(status="candidate", areas=areas, minimum_shifted_color_scores=leads)
    return result


def framing_demo(dimensions, color):
    """Pan a constant-size crop around an observed red detail, never an inferred subject."""
    if color["status"] != "candidate":
        return {"status": "withheld", "reason": "no_red_anchor"}
    width, height = dimensions
    left, top, right, bottom = color["areas"][0]["rect"]
    x = (left + right) // 2
    # Leave the same amount of zoom in both views and keep both crops in bounds.
    span = int(min(width * .55, 2 * min(x, width - x)) // 6) * 6
    if span < 3 * (right - left):
        return {"status": "withheld", "reason": "insufficient_margin"}
    ending = span * 2 // 3 if x >= width / 2 else span // 3
    y = (top + bottom) // 2
    crop_height = min(height, max(span, 2 * (bottom - top)))
    y0 = min(max(0, y - crop_height // 2), height - crop_height)
    crops = [[x - offset, y0, x - offset + span, y0 + crop_height]
             for offset in (span // 2, ending)]
    return dict(status="candidate", simulated=True, anchor=[x, y], crops=crops,
                positions=[composition([x, y], rect) for rect in crops])


def crossing_accent(image, demo):
    """Look for a red run across the original cut, clear of the new edge."""
    first, last = demo["crops"]
    entering_left = last[0] < first[0]
    old_edge, new_edge = (first[0], last[0]) if entering_left else (first[2], last[2])
    if abs(old_edge - new_edge) < 4:
        return {}
    strip = np.asarray(image.crop((old_edge-2, first[1], old_edge+2, first[3])), dtype=np.int16)
    red, green, blue = np.moveaxis(strip, 2, 0)
    rows = np.flatnonzero((red > 2*np.maximum(green, blue)).all(axis=1))
    if not rows.size:
        return {}
    runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1)+1)
    run = max(runs, key=len)
    if len(run) < 3:
        return {}
    y0 = first[1]+int(run[0])
    y1 = first[1]+int(run[-1])+1
    return dict(crossing=[old_edge-2, y0, old_edge+2, y1], added_width=abs(old_edge-new_edge))


def comparisons(image, y):
    result = analyze(image, y)
    result["trace"] = detect(image)
    framing = framing_demo(image.size, result["color"])
    if framing["status"] == "candidate":
        framing.update(crossing_accent(image, framing))
    result["framing"] = framing
    return result


def main():
    from subject_inputs import photos

    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="*", type=Path, help="Local SDR photo paths")
    parser.add_argument("--out", default=Path("results/lessons"), type=Path)
    args = parser.parse_args()
    paths = args.images or [Path("results/commons") / (key + ".png") for key in photos()]
    doorway = Path("results/pilot/doorway-crop.png")
    if not args.images and doorway.is_file():
        paths.insert(0, doorway)
    args.out.mkdir(parents=True, exist_ok=True)
    outputs = {args.out / f"photo-{i+1}.png" for i in range(len(paths))}
    outputs.update([args.out / "index.html", args.out / "measurements.json"])
    if {p.resolve() for p in paths} & {p.resolve() for p in outputs}:
        parser.error("Choose a separate output directory for these inputs")
    rows = []
    for i, path in enumerate(paths):
        row = dict(name=path.name, rendering=[], released=False)
        try:
            image, y = render(path, row)
        except (InvalidImage, OSError, ValueError) as error:
            row["error"] = str(error)
        else:
            row.update(comparisons(image, y))
            row["image"] = f"photo-{i+1}.png"
            image.save(args.out / row["image"])
        rows.append(row)
    data = json.dumps(rows, indent=2)
    (args.out / "measurements.json").write_text(data, encoding="utf-8")
    template = Path(__file__).with_name("lesson_preview.html").read_text(encoding="utf-8")
    page = template.replace("/*DATA*/[]", data.replace("<", r"\u003c"))
    (args.out / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
