"""Score cached detector outputs and framing proposals without calling any service."""

import hashlib
import json
from statistics import median

import numpy as np
from PIL import Image, ImageDraw

from collect import OUT
from photo_probe import composition, inside


def frame_proposal(image):
    """Longest contiguous run where a majority of pixels have a nonblack channel."""
    active = np.any(np.asarray(image) != 0, axis=2).sum(axis=1) > image.width / 2
    edges = np.flatnonzero(np.diff(np.r_[False, active, False])).tolist()
    runs = list(zip(edges[::2], edges[1::2]))
    if not runs:
        return None
    top, bottom = max(runs, key=lambda run: run[1] - run[0])
    return [0, top, image.width, bottom]


def model_boxes(response):
    content = response["choices"][0]["message"]["content"].strip()
    body = content.removeprefix("```json").removesuffix("```").strip()
    faces = json.loads(body)["faces"]
    if not isinstance(faces, list) or any(not inside(box, [0, 0, 1000, 1000]) for box in faces):
        raise ValueError("Invalid model coordinates")
    return [[coordinate / 1000 for coordinate in box] for box in faces]


def thirds(point, size):
    result = composition(point, [0, 0, *size])
    return result["nearest"][0] if result["distance"] <= .05 else "neither"


def score_faces(boxes, size, points, eligible):
    width, height = size
    expected = len(points)
    score = dict(misses=max(0, expected-len(boxes)), false_detections=max(0, len(boxes)-expected),
                 withheld=True)
    if expected > 1 and len(boxes) == expected:
        # Paired by horizontal order for the side-by-side mirrored control.
        centers = sorted(((x0+x1)/2, (y0+y1)/2) for x0, y0, x1, y1 in boxes)
        score["paired_errors"] = [
            [abs(cx-x/width), abs(cy-y/height)]
            for (cx, cy), (x, y) in zip(centers, sorted(points), strict=True)
        ]
    if len(boxes) != 1:
        return score
    left, top, right, bottom = boxes[0]
    anchor = [min(width-1, round(width*(left+right)/2)), min(height-1, round(height*(top+bottom)/2))]
    score["anchor"] = anchor
    score["proposal"] = thirds(anchor, size)
    if expected == 1:
        x, y = points[0]
        score.update(error_x=abs(x-anchor[0])/width, error_y=abs(y-anchor[1])/height,
                     agreement=score["proposal"] == thirds(points[0], size))
        score["withheld"] = not eligible
    return score


def score_frame(case):
    with Image.open(OUT / (case["name"]+"-input.png")) as image:
        full = [0, 0, *image.size]
        proposed = full if case["kind"] == "photo" else frame_proposal(image)
        draw = ImageDraw.Draw(image)
        for rect, color in [(case["crop"], "cyan"), (proposed, "yellow")]:
            if rect:
                x0, y0, x1, y1 = rect
                draw.rectangle((x0, y0, x1-1, y1-1), outline=color, width=2)
        image.save(OUT / (case["name"]+"-frame.png"))
    if case["kind"] == "graphic":
        return {"proposal": proposed, "status": "no_scene"}
    if not proposed:
        return {"status": "no_proposal"}
    # This pilot considers full-width photo regions only.
    top, bottom = case["crop"][1::2]
    overlap = max(0, min(proposed[3], bottom) - max(proposed[1], top))
    union = bottom-top + proposed[3]-proposed[1] - overlap
    return dict(proposal=proposed, iou=overlap/union, exact=proposed == case["crop"])


def score_case(case):
    name = case["name"]
    source = OUT / f"{name}.png"
    row = dict(**case, frame=score_frame(case),
               crop_hash=hashlib.sha256(source.read_bytes()).hexdigest())
    with Image.open(source) as image:
        for engine in ("vision", "model"):
            data = json.loads((OUT / f"{name}.{engine}.json").read_text())
            boxes = data["boxes"] if engine == "vision" else model_boxes(data["response"])
            eligible = case["review"] == "clear_single"
            result = score_faces(boxes, image.size, case["points"], eligible)
            row[engine] = dict(result, seconds=data["seconds"], boxes=boxes)
            overlay = image.copy()
            draw = ImageDraw.Draw(overlay)
            for x, y in case["points"]:
                draw.circle((x, y), 6, outline="cyan", width=2)
            for left, top, right, bottom in boxes:
                draw.rectangle((left*image.width, top*image.height, right*image.width,
                                bottom*image.height), outline="yellow", width=2)
            if "anchor" in result:
                draw.circle(result["anchor"], 3, fill="yellow")
            overlay.save(OUT / f"{name}-{engine}.png")
    return row


def summarize(rows, engine):
    scores = [row[engine] for row in rows]
    matched = [score for score in scores if "agreement" in score]
    return dict(count=len(scores), misses=sum(s["misses"] for s in scores),
                false_detections=sum(s["false_detections"] for s in scores),
                single_box_proposals=sum("anchor" in s for s in scores),
                reviewed_singles=len(matched), agreements=sum(s["agreement"] for s in matched),
                claims=sum(not s["withheld"] for s in scores),
                median_seconds=median(s["seconds"] for s in scores))


def main():
    cases = json.loads((OUT / "cases.json").read_text())
    rows = [score_case(case) for case in cases]
    unique = {}
    for row in rows:
        unique.setdefault(row["crop_hash"], row)
    summary = {engine: summarize(list(unique.values()), engine) for engine in ("vision", "model")}
    (OUT / "scores.json").write_text(json.dumps(dict(summary=summary, cases=rows), indent=2))
    lines = ["# Local framing and face pilot", "",
             "11 inputs, 7 distinct reviewed crops. All claims withheld. "
             "The cyan marks show reviewed coordinates. Yellow marks show proposals.", "",
             "| Input | Review | Frame overlap | Apple Vision boxes | Gemma boxes |",
             "|---|---|---:|---:|---:|"]
    for row in rows:
        name = row["name"]
        label = name + (" (simulated)" if row["simulated"] else "")
        frame = row["frame"]
        overlap = f"{frame['iou']:.2%}" if row["kind"] == "screenshot" else row["kind"]
        cells = [f"[{label}]({name}-input.png)", row["review"], f"[{overlap}]({name}-frame.png)"]
        for engine in ("vision", "model"):
            cells.append(f"[{len(row[engine]['boxes'])}]({name}-{engine}.png)")
        lines.append("| " + " | ".join(cells) + " |")
    (OUT / "pilot.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for row in rows:
        print(row["name"], row["frame"])


if __name__ == "__main__":
    main()
