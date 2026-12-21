"""Blind subject review, optional tone patches and offline proposal evaluation."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw

from foreground import targets
from photo_probe import coordinates, inside, render, tone
from subject_inputs import OUT, FOLDER, digest, photos


ENGINES = ("attention", "objectness", "model")


def review():
    items = []
    for name in photos():
        with Image.open(OUT / f"{name}.png") as image:
            items.append(dict(id=name, width=image.width, height=image.height))
    html = Path("review.html").read_text(encoding="utf-8")
    html = html.replace('data-review="faces"', 'data-review="subjects"')
    page = OUT / "subjects.html"
    page.write_text(html.replace("/*PHOTOS*/[]", json.dumps(items)), encoding="utf-8")
    print(page)


def decode_model(response):
    choice = response["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("Incomplete response")
    text = choice["message"]["content"].strip().removeprefix("```json").removesuffix("```")
    entries = json.loads(text)["subjects"]
    if not isinstance(entries, list) or len(entries) > 1:
        raise ValueError("Expected one subject or abstention")
    if not entries:
        return [], ""
    item = entries[0]
    if not inside(item["box"], [0, 0, 1000, 1000]) or not isinstance(item["name"], str):
        raise ValueError("Invalid subject")
    return [[v/1000 for v in item["box"]]], item["name"]


def patch(point, size):
    width, height = size
    if not coordinates(point, 2) or not (0 <= point[0] < width and 0 <= point[1] < height):
        raise ValueError("Click outside the image")
    # Approximate the footprint of one cell on the 200 × 200 reference sheets.
    x, y = point
    dx, dy = width//400, height//400
    return [max(0, x-dx), max(0, y-dy), min(width, x+dx+1), min(height, y+dy+1)]


def assess(boxes, regions, size):
    if len(boxes) != 1:
        return dict(status="multiple" if boxes else "absent")
    width, height = size
    left, top, right, bottom = boxes[0]
    box = [round(left*width), round(top*height), round(right*width), round(bottom*height)]
    if not inside(box, [0, 0, width, height]):
        return dict(status="invalid")
    result = dict(box=box, area=(right-left)*(bottom-top))
    if "subject" not in regions:
        return dict(result, status="unreviewed")
    if not inside(regions["subject"], box):
        return dict(result, status="miss")
    if "background" not in regions:
        return dict(result, status="subject_only")
    x0, y0, x1, y1 = regions["background"]
    overlaps = max(x0, box[0]) < min(x1, box[2]) and max(y0, box[1]) < min(y1, box[3])
    return dict(result, status="includes_background" if overlaps else "separated")


def observations(name, path):
    vision = json.loads((FOLDER / f"{name}.vision.json").read_text())
    model = json.loads((FOLDER / f"{name}.model.json").read_text())
    if vision["hash"] != digest(path) or model["hash"] != vision["hash"]:
        raise ValueError(f"Image has changed for {name}")
    try:
        boxes, description = decode_model(model["response"])
    except (ValueError, KeyError, TypeError):
        vision["model"] = dict(invalid=True, seconds=model["seconds"])
    else:
        vision["model"] = dict(boxes=boxes, description=description, seconds=model["seconds"])
    return vision


def annotate(image, result, regions, dest):
    overlay = image.copy()
    draw = ImageDraw.Draw(overlay)
    for box in result.get("boxes", []):
        x0, y0, x1, y1 = box
        draw.rectangle((x0*image.width, y0*image.height, x1*image.width, y1*image.height),
                       outline="cyan", width=3)
    for key, rect in regions.items():
        x0, y0, x1, y1 = rect
        color = "yellow" if key == "subject" else "magenta"
        draw.circle(((x0+x1)/2, (y0+y1)/2), 10, outline=color, width=3)
    overlay.save(dest)


def evaluate(name, reference, answer, folder):
    path = OUT / f"{name}.png"
    image, y = render(path, {"rendering": []})
    proposals = observations(name, path)
    if answer is None:
        choice, regions = reference.get(name, ("unreviewed", {}))
    else:
        choice = answer["choice"]
        if choice not in ("single", "none", "multiple", "unsure"):
            raise ValueError(f"Unexpected response for {name}")
        regions = {}
        if choice == "single":
            regions["subject"] = patch(answer["anchor"], image.size)
            if "background" in answer:
                regions["background"] = patch(answer["background"], image.size)
    row = dict(name=name, choice=choice, regions=regions, released=False)
    if "background" in regions:
        row["tone"] = tone(y, regions, [0, 0, *image.size])
        if row["tone"]["status"] != "ok":
            raise ValueError(f"Choose a distinct background point on {name}")
    for engine in ENGINES:
        data = proposals[engine]
        if "invalid" in data:
            row[engine] = dict(status="invalid", **data)
        else:
            row[engine] = dict(**assess(data["boxes"], regions, image.size), **data)
        annotate(image, row[engine], regions, folder / f"{name}-{engine}.png")
    return row


def report(answers=None):
    if answers is not None and set(answers) != set(photos()):
        raise ValueError("Expected all subject review responses")
    folder = FOLDER / ("reviewer" if answers is not None else "reference")
    folder.mkdir(parents=True, exist_ok=True)
    reference = targets() if answers is None else {}
    rows = [evaluate(name, reference, answers[name] if answers is not None else None, folder)
            for name in photos()]
    marked = [row for row in rows if "background" in row["regions"]]
    summary = {}
    for engine in ENGINES:
        summary[engine] = dict(paired=Counter(row[engine]["status"] for row in marked),
                               all_images=Counter(row[engine]["status"] for row in rows),
                               median_seconds=median(row[engine]["seconds"] for row in rows))
    lines = ["# Subject selection", "",
             "Cyan boxes show proposals. Yellow rings mark the chosen detail and pink rings mark the "
             "comparison patch. Separated means one box covers the whole detail patch and excludes "
             "the comparison patch. This checks location only.", "",
             "| Photo | Review | Attention | Objectness | Gemma | Patch difference |",
             "|---|---|---|---|---|---:|"]
    for row in rows:
        name = row["name"]
        cells = [f"[{name}](../../commons/{name}.png)", row["choice"]]
        for engine in ENGINES:
            cells.append(f"[{row[engine]['status']}]({name}-{engine}.png)")
        cells.append(f"{row['tone']['difference']:+.5f}" if "tone" in row else "—")
        lines.append("| " + " | ".join(cells) + " |")
    (folder / "subjects.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    (folder / "subjects.json").write_text(json.dumps(dict(summary=summary, cases=rows), indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["review", "score"])
    parser.add_argument("--answers", type=Path)
    args = parser.parse_args()
    if args.stage == "review":
        review()
    else:
        report(json.loads(args.answers.read_text()) if args.answers else None)
