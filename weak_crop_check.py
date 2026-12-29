"""Offline crop recheck of one-weak-view candidates. No effect on detector decisions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from candidate_ranks import matches, tracks
from identity_score import overlap, score
from lesson_subjects import grounding_detector, infer

SOURCE = Path("results/weak-views-01/review.json")


def crop_bounds(box, size):
    limits = []
    for i, length in enumerate(size):
        a, b = box[i] * length, box[i+2] * length
        width = min(length, max(1, round(2 * (b-a))))
        left = max(0, min(length-width, round((a+b-width)/2)))
        limits.append((left, left+width))
    return [limits[0][0], limits[1][0], limits[0][1], limits[1][1]]


def original_box(box, bounds, size):
    l, t, r, b = bounds
    w, h = size
    return [(l+x*(r-l))/w if i % 2 == 0 else (t+x*(b-t))/h for i, x in enumerate(box)]


def cases():
    for row in json.loads(SOURCE.read_text()):
        if not row["items"]:
            continue
        folder = SOURCE.parent.parent / row["batch"]
        record = json.loads((folder / "inputs.json").read_text())
        method = row["method"]
        if method not in ("dino", "study", "extended"):
            raise ValueError("Only DINO prompts can be replayed")
        if "prompts" in record:
            prompt = record["prompts"][method]
        elif method == "study":
            prompt = json.loads((folder / "study.json").read_text())["prompt"]
        else:
            prompt = record["prompt"]
        path = SOURCE.parent / row["src"]
        entry = record["images"][row["photo"]]
        expected = entry["sha256"] if isinstance(entry, dict) else entry
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Changed photograph")
        for item in row["items"]:
            bounds = crop_bounds(item["box"], row["size"])
            key = f'{row["batch"]}-{row["photo"]}-{method}-{item["rank"]}'
            yield key, row, item, dict(prompt=prompt, bounds=bounds, image=expected,
                                       unchanged=bounds == [0, 0, *row["size"]])


def manifest():
    return dict(review=sha256(SOURCE.read_bytes()).hexdigest(),
                cases={name: entry for name, _, _, entry in cases()})


def detect(out):
    import torch

    torch.set_num_threads(6)
    saved = manifest()
    out.mkdir(exist_ok=False)
    (out / "inputs.json").write_text(json.dumps(saved, indent=2))
    groups = {}
    for key, row, _, entry in cases():
        if entry["unchanged"]:
            continue
        crop = out / (key + ".png")
        with Image.open(SOURCE.parent / row["src"]) as image:
            image.convert("RGB").crop(entry["bounds"]).save(crop)
        groups.setdefault(row["method"], {})[key] = crop
    for method, images in groups.items():
        prompt, = {saved["cases"][key]["prompt"] for key in images}
        detector = grounding_detector(Path("fixtures/semantic-models/dino"), prompt)
        infer(detector, images, out / method)
        del detector


def evaluate(row, item, spec, raw):
    """Select by crop evidence before checking the manual reference."""
    if spec["unchanged"]:
        return dict(status="same frame", bounds=spec["bounds"], proposals=[])
    subject = item["evidence"]["hit"]
    scene = dict(target="person", subjects=row["subjects"],
                 positive=any(v["label"] == "person" for v in row["subjects"].values()))
    ranks = sorted({path[0][0] for path in tracks(raw)})
    proposals = []
    for rank in ranks:
        pred = raw["gray"][rank-1]
        box = original_box(pred["box"], spec["bounds"], row["size"])
        mapped = dict(label=pred["label"], box=box)
        evidence, = score(scene, [mapped])["evidence"]
        proposals.append(dict(rank=rank, label=pred["label"], box=box,
                              matched=matches(item, mapped), hit=evidence["hit"],
                              overlap=overlap(item["box"], box), reference_iou=evidence["iou"]))
    matched = [p for p in proposals if p["matched"]]
    return dict(status="matched" if matched else "no match", bounds=spec["bounds"],
                proposals=proposals, same_mark=any(p["hit"] == subject for p in matched)
                if subject else None)


def report(out):
    from collections import Counter
    import os

    if json.loads((out / "inputs.json").read_text()) != manifest():
        raise ValueError("Crop inputs changed")
    result = []
    totals = Counter()
    for key, row, item, entry in cases():
        raw = None
        if not entry["unchanged"]:
            with Image.open(SOURCE.parent / row["src"]) as original, Image.open(out / (key + ".png")) as crop:
                expected = original.convert("RGB").crop(entry["bounds"])
                if crop.size != expected.size or crop.tobytes() != expected.tobytes():
                    raise ValueError("Crop pixels changed")
            raw = json.loads((out / row["method"] / (key + ".json")).read_text())
        check = evaluate(row, item, entry, raw)
        src = os.path.relpath((SOURCE.parent / row["src"]).resolve(), out.resolve())
        result.append(dict(row, src=src, key=key, items=[dict(item, crop=check)]))
        totals[item["status"], check["status"]] += 1
    payload = json.dumps(result, indent=2)
    template = Path("weak_view_review.html").read_text()
    (out / "checks.json").write_text(payload)
    (out / "index.html").write_text(template.replace("__DATA__", payload.replace("<", r"\u003c")))
    print(totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["detect", "report"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    {"detect": detect, "report": report}[args.action](args.out)
