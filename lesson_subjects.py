"""Offline subject coverage on reviewed teaching photos. Run from the app root."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from candidate_ranks import VIEWS, tracks
from cross_view_review import select
from identity_score import score
from semantic_study import PROMPT, grounding_detector, infer, load_detector

SOURCE = Path("results/ten-techniques-05")
MARKS = Path("lesson_subject_marks.json")
MODELS = ("r18", "dino")
STUDY_PROMPT = "person. building. bridge. door."


def photos():
    rows = json.loads((SOURCE / "measurements.json").read_text())
    return {row["name"]: SOURCE / row["image"] for row in rows}


def manifest(images):
    return dict(images={name: sha256(path.read_bytes()).hexdigest() for name, path in images.items()},
                marks=sha256(MARKS.read_bytes()).hexdigest(), views=list(VIEWS), prompt=PROMPT)


def detect(out):
    images = photos()
    out.mkdir(exist_ok=False)
    (out / "inputs.json").write_text(json.dumps(manifest(images), indent=2))
    for model in MODELS:
        detector = load_detector(Path("fixtures/semantic-models") / model)
        infer(detector, images, out / model)
        del detector


def reference(marks, size):
    def normalize(values):
        return [v / size[i % 2] for i, v in enumerate(values)]

    subjects = {}
    for key, (label, point, box) in marks.items():
        x, y = normalize(point)
        l, t, r, b = normalize(box)
        if not (0 <= l < x < r <= 1 and 0 <= t < y < b <= 1):
            raise ValueError(f"Invalid mark for {key}")
        subjects[key] = dict(label=label, point=[x, y], box=[l, t, r, b])
    return dict(target="person", positive=any(s["label"] == "person" for s in subjects.values()),
                subjects=subjects)


def compare(scene, data):
    pick = select(data, "stable")
    ranks = sorted({path[0][0] for path in tracks(data)})
    arms = {"single": [pick] if pick["label"] else [],
            "retained": [data["gray"][rank-1] for rank in ranks]}
    results = {}
    for arm, predictions in arms.items():
        row = score(scene, predictions)
        results[arm] = {key: row[key] for key in ("found", "missed", "evidence")}
    # Keep the raw per-view observations separate from the four-view decision.
    results["views"] = {}
    for view in VIEWS:
        evidence = score(scene, data[view])["evidence"]
        results["views"][view] = [dict(e, score=p["score"]) for e, p in zip(evidence, data[view])]
    return results


def vocabulary(out):
    """Run the same lesson vocabulary on every frame, with no per-photo hints."""
    import torch

    torch.set_num_threads(6)
    images = photos()
    saved = json.loads((out / "inputs.json").read_text())
    if manifest(images) != saved:
        raise ValueError("Lesson inputs changed")
    detector = grounding_detector(Path("fixtures/semantic-models/dino"), STUDY_PROMPT)
    infer(detector, images, out / "study")
    (out / "study.json").write_text(json.dumps(dict(saved, prompt=STUDY_PROMPT), indent=2))


def report(out):
    import os

    images = photos()
    marks = json.loads(MARKS.read_text())
    if images.keys() != marks.keys() or manifest(images) != json.loads((out / "inputs.json").read_text()):
        raise ValueError("Lesson inputs changed")
    models = MODELS
    if (out / "study").exists():
        if json.loads((out / "study.json").read_text()) != dict(manifest(images), prompt=STUDY_PROMPT):
            raise ValueError("Vocabulary inputs changed")
        models += ("study",)
    rows = {}
    for name, image in images.items():
        with Image.open(image) as im:
            size = im.size
            scene = reference(marks[name], size)
        row = dict(size=size, src=os.path.relpath(image.resolve(), out.resolve()), subjects=scene["subjects"])
        for model in models:
            data = json.loads((out / model / (name + ".json")).read_text())
            row[model] = compare(scene, data)
        rows[name] = row
    write_review(out, rows, models)


def write_review(out, rows, models):
    payload = json.dumps(rows, indent=2)
    page = Path("lesson_subject_review.html").read_text().replace("__DATA__", payload.replace("<", r"\u003c"))
    (out / "scores.json").write_text(payload)
    (out / "index.html").write_text(page)
    for model in models:
        for arm in ("single", "retained"):
            print(model, arm, sum(len(row[model][arm]["found"]) for row in rows.values()),
                  "of", sum(len(row["subjects"]) for row in rows.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["detect", "report", "vocabulary"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    {"detect": detect, "report": report, "vocabulary": vocabulary}[args.action](args.out)
