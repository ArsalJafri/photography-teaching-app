"""Score the reviewed source set. No detector or network calls occur here."""
import hashlib
import json
from statistics import median

from PIL import Image, ImageDraw

from evaluate import frame_proposal, model_boxes
from photo_probe import composition


LABELS = {"left", "right", "neither"}
ENGINES = ("vision", "model")


def label(point, size, threshold):
    placement = composition(point, [0, 0, *size])
    return placement["nearest"][0] if placement["distance"] <= threshold else "neither"


def tune(rows):
    """Among equally accurate settings prefer the one closest to the original trial."""
    singles = [row for row in rows if row["review"] in LABELS]
    def accuracy(threshold):
        return sum(label(r["points"][0], r["size"], threshold) == r["review"] for r in singles)
    candidates = [.05, .04, .06]
    return max(candidates, key=accuracy), {str(t): accuracy(t) for t in candidates}


def score(row, boxes, threshold):
    width, height = row["size"]
    points = row["points"]
    review = row["review"]
    result = dict(boxes=boxes, released=False)
    if review == "ambiguous":
        result["reason"] = "uncertain_count"
        return result
    # A match requires a distinct predicted rectangle covering the marked center.
    remaining = set(range(len(boxes)))
    matched = 0
    for x, y in points:
        for i in sorted(remaining):
            left, top, right, bottom = boxes[i]
            if left*width <= x < right*width and top*height <= y < bottom*height:
                remaining.remove(i)
                matched += 1
                break
    result.update(missed=len(points)-matched, extra=len(remaining))
    if len(boxes) == 1:
        left, top, right, bottom = boxes[0]
        anchor = [min(width-1, round(width*(left+right)/2)), min(height-1, round(height*(top+bottom)/2))]
        result["anchor"] = anchor
        result["proposal"] = label(anchor, row["size"], threshold)
        if len(points) == 1:
            x, y = points[0]
            result.update(error_x=abs(anchor[0]-x)/width, error_y=abs(anchor[1]-y)/height)
        if review in LABELS and matched:
            result["agreement"] = result["proposal"] == review
    return result


def frame_test(image, dest):
    # Simulated viewport. Dark photos can merge into the black surround.
    padding = image.height // 4
    frame = Image.new("RGB", (image.width, image.height+2*padding))
    frame.paste(image, (0, padding))
    target = [0, padding, image.width, padding+image.height]
    proposal = frame_proposal(frame)
    overlap = 0
    if proposal:
        intersection = max(0, min(target[3], proposal[3]) - max(target[1], proposal[1]))
        overlap = intersection / (image.height+proposal[3]-proposal[1]-intersection)
    draw = ImageDraw.Draw(frame)
    for rect, color in [(target, "cyan"), (proposal, "yellow")]:
        if rect:
            draw.rectangle([0, rect[1], image.width-1, rect[3]-1], outline=color, width=2)
    frame.save(dest)
    return dict(simulated=True, crop=target, proposal=proposal, iou=overlap, exact=proposal==target)


def read_boxes(data, engine):
    if engine == "vision":
        return data["boxes"]
    response = data["response"]
    if response["choices"][0]["finish_reason"] != "stop":
        raise ValueError("incomplete_generation")
    return model_boxes(response)


def review(row, folder, threshold):
    name = row["id"]
    source = folder / f"{name}.png"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as image:
        row["viewport"] = frame_test(image, folder / f"{name}-viewport.png")
        for engine in ENGINES:
            data = json.loads((folder / f"{name}.{engine}.json").read_text())
            if data["input_hash"] != digest:
                raise ValueError(f"Stale prediction for {source}")
            try:
                boxes = read_boxes(data, engine)
            except (ValueError, KeyError, TypeError) as exc:
                row[engine] = dict(invalid_response=str(exc), seconds=data["seconds"], released=False)
                continue
            result = score(row, boxes, threshold)
            row[engine] = dict(result, seconds=data["seconds"])
            overlay = image.copy()
            draw = ImageDraw.Draw(overlay)
            for x, y in row["points"]:
                draw.circle((x, y), 7, outline="cyan", width=3)
            for left, top, right, bottom in boxes:
                draw.rectangle((left*image.width, top*image.height, right*image.width,
                                bottom*image.height), outline="yellow", width=2)
            if "anchor" in result:
                draw.circle(result["anchor"], 3, fill="yellow")
            overlay.save(folder / f"{name}-{engine}.png")


def summary(rows, engine):
    results = [r[engine] for r in rows]
    valid = [s for s in results if "agreement" in s]
    return dict(clear_singles=sum(r["review"] in LABELS for r in rows),
                matched_singles=len(valid), agreements=sum(s["agreement"] for s in valid),
                extra=sum(s.get("extra", 0) for s in results),
                missed=sum(s.get("missed", 0) for s in results),
                uncertain_counts=sum(r["review"] == "ambiguous" for r in rows),
                invalid=sum("invalid_response" in s for s in results),
                unsafe_singles=sum(r["review"] not in LABELS and len(r[engine].get("boxes", [])) == 1 for r in rows),
                median_x=median(s["error_x"] for s in valid) if valid else "unavailable",
                median_seconds=median(s["seconds"] for s in results))


def report(records, split, folder):
    rows = []
    for item in records:
        with Image.open(folder / (item["id"] + ".png")) as image:
            points = [[round(x*image.width/1000), round(y*image.height/1000)] for x,y in item["points"]]
            rows.append(dict(id=item["id"], size=image.size, points=points, review=item["review"]))
    frozen = folder / "threshold.json"
    if split == "tune":
        threshold, counts = tune(rows)
        settings = dict(threshold=threshold, agreements=counts)
        if frozen.exists() and json.loads(frozen.read_text()) != settings:
            raise ValueError("Existing frozen settings conflict with this calibration")
        if not frozen.exists():
            frozen.write_text(json.dumps(settings))
    threshold = json.loads(frozen.read_text())["threshold"]
    for row in rows:
        review(row, folder, threshold)
    stats = {engine: summary(rows, engine) for engine in ENGINES}
    stats["exact_viewports"] = sum(r["viewport"]["exact"] for r in rows)
    print(json.dumps(stats, indent=2))
    output = dict(threshold=threshold, summary=stats, cases=rows)
    (folder / f"{split}.json").write_text(json.dumps(output, indent=2))
    lines = [f"# Photo evaluation · {split}", "", "Cyan marks indicate reviewed centers and boundaries. "
             "Yellow marks show proposals. All lessons require review.", "",
             "| Source | Review | Apple Vision | Gemma | Simulated viewport overlap |",
             "|---|---|---|---|---|"]
    for row in rows:
        name = row["id"]
        cells = [f"[{name}]({name}.png)", row["review"]]
        for engine in ENGINES:
            s = row[engine]
            if "invalid_response" in s:
                cells.append("Invalid response")
            else:
                value = s.get("proposal", str(len(s["boxes"]))+" boxes")
                cells.append(f"[{value}]({name}-{engine}.png)")
        cells.append(f"[{row['viewport']['iou']:.1%}]({name}-viewport.png)")
        lines.append("| " + " | ".join(cells) + " |")
    (folder / f"{split}.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
