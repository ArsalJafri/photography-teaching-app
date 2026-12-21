"""Reframe reviewed portraits to test detector stability under controlled placement."""
import argparse
import hashlib
import json

from PIL import Image, ImageDraw

from benchmark import OUT, collect
from review_scores import read_boxes, score


def placements(width, x):
    # A multiple of six puts both thirds and the midpoint on integer pixels.
    span = 6 * (min(x, width - 1 - x) // 4)
    if span < 6:
        raise ValueError("Insufficient margin for three equal-width crops")
    for name, offset in (("left", span//3), ("center", span//2), ("right", 2*span//3)):
        yield name, x-offset, x-offset+span


def prepare():
    answers = json.loads((OUT / "photo-answers.measured.json").read_text())
    cases = json.loads((OUT / "held.json").read_text())["cases"]
    clicks = {a["id"]: a["measurement"]["anchor"] for a in answers if a["choice"] == "single"}
    rows = []
    for case in cases:
        source = case["id"]
        if case["review"] not in ("left", "right", "neither") or source not in clicks:
            continue
        x, y = clicks[source]
        with Image.open(OUT / f"{source}.png") as photo:
            for position, start, end in placements(photo.width, x):
                name = f"sim-{source}-{position}"
                crop = [start, 0, end, photo.height]
                photo.crop(crop).save(OUT / f"{name}.png")
                rows.append(dict(id=name, source=source, position=position, crop=crop,
                                 point=[x-start, y], simulated=True))
    (OUT / "controlled.json").write_text(json.dumps(rows, indent=2))


def report(rows):
    threshold = json.loads((OUT / "threshold.json").read_text())["threshold"]
    lines = ["# Controlled placement checks", "",
             "Each row is a simulated crop from a reviewed source. Cyan marks the translated click. "
             "Yellow marks the detector proposal. The dotted lines are the two thirds.", "",
             "| Crop | Target | Apple Vision | Gemma |", "|---|---|---|---|"]
    for row in rows:
        name = row["id"]
        expected = "neither" if row["position"] == "center" else row["position"]
        cells = [f"[{name}]({name}.png)", expected]
        path = OUT / f"{name}.png"
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with Image.open(path) as image:
            reference = dict(size=image.size, points=[row["point"]], review=expected)
            for engine in ("vision", "model"):
                data = json.loads((OUT / f"{name}.{engine}.json").read_text())
                if data["input_hash"] != digest:
                    raise ValueError("Image changed after collection")
                try:
                    boxes = read_boxes(data, engine)
                except (ValueError, KeyError, TypeError) as exc:
                    row[engine] = dict(invalid_response=str(exc))
                    cells.append("Invalid response")
                    continue
                result = score(reference, boxes, threshold)
                row[engine] = result
                overlay = image.copy()
                draw = ImageDraw.Draw(overlay)
                for x in (image.width//3, image.width*2//3):
                    for y in range(0, image.height, 10):
                        draw.line((x, y, x, y+4), fill="white")
                draw.circle(row["point"], 8, outline="cyan", width=3)
                for left, top, right, bottom in boxes:
                    draw.rectangle((left*image.width, top*image.height, right*image.width,
                                    bottom*image.height), outline="yellow", width=2)
                if "anchor" in result:
                    draw.circle(result["anchor"], 4, fill="yellow")
                filename = f"{name}-{engine}.png"
                overlay.save(OUT / filename)
                value = result["proposal"] if "agreement" in result else "unmatched"
                cells.append(f"[{value}]({filename})")
        lines.append("| " + " | ".join(cells) + " |")
    summary = {}
    for engine in ("vision", "model"):
        summary[engine] = {}
        for position in ("left", "center", "right"):
            cases = [r[engine] for r in rows if r["position"] == position]
            summary[engine][position] = dict(total=len(cases),
                matched=sum("agreement" in c for c in cases),
                correct=sum(c.get("agreement", False) for c in cases))
    print(summary)
    (OUT / "placements.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    (OUT / "placements.json").write_text(json.dumps(dict(threshold=threshold, summary=summary, cases=rows), indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "vision", "model", "score"])
    stage = parser.parse_args().stage
    if stage == "prepare":
        prepare()
        return
    rows = json.loads((OUT / "controlled.json").read_text())
    if stage == "score":
        report(rows)
    else:
        collect(rows, stage)


if __name__ == "__main__":
    main()
