"""Local paired subject checks outside the lesson and correction sets."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from lesson_subjects import PROMPT, STUDY_PROMPT, VIEWS, grounding_detector, infer, reference

MARKS = Path("independent_subject_marks.json")
PROMPTS = {"dino": PROMPT, "study": STUDY_PROMPT, "extended": PROMPT + " bridge. door."}


STABILITY = Path("stability_marks.json")


def inputs(stability=False):
    marks_file = STABILITY if stability else MARKS
    prompts = {k: PROMPTS[k] for k in ("dino", "extended")} if stability else PROMPTS
    images, records = {}, {}
    excluded = Path("results/sign-study-03/index.html").read_text()
    lessons = json.loads(Path("lesson_subject_marks.json").read_text())
    sources = set()
    if stability:
        for earlier in json.loads(MARKS.read_text()):
            credit = (Path("fixtures") / earlier).with_suffix(".credit.json")
            sources.add(json.loads(credit.read_text())["source"])
    for relative, marks in json.loads(marks_file.read_text()).items():
        path = Path("fixtures") / relative
        credit = json.loads(path.with_suffix(".credit.json").read_text())
        source = credit["source"]
        if (not source.startswith("https://commons.wikimedia.org/wiki/File:")
                or source in excluded or source in sources or path.name in images
                or path.with_suffix(".png").name in lessons):
            raise ValueError(f"Check source for {relative}")
        sources.add(source)
        with Image.open(path) as image:
            reference(marks, image.size)
        images[path.name] = path
        records[path.name] = dict(source=source, sha256=sha256(path.read_bytes()).hexdigest())
    return images, dict(images=records, prompts=prompts, views=list(VIEWS),
                        marks=sha256(marks_file.read_bytes()).hexdigest())


def detect(out, stability=False):
    import torch

    images, manifest = inputs(stability)
    out.mkdir(exist_ok=False)
    (out / "inputs.json").write_text(json.dumps(manifest, indent=2))
    torch.set_num_threads(6)
    for name, prompt in manifest["prompts"].items():
        detect_one = grounding_detector(Path("fixtures/semantic-models/dino"), prompt)
        infer(detect_one, images, out / name)
        del detect_one


def changes(original, candidate):
    before, after = set(original["found"]), set(candidate["found"])
    extras = [e for e in candidate["evidence"] if not e["hit"] or e["repeat"]]
    return dict(gained=sorted(after-before), lost=sorted(before-after),
                unassigned=[e["label"] for e in extras if not e["repeat"]],
                repeats=[e["hit"] for e in extras if e["repeat"]])


def missed_views(result):
    """Per-view maxima are diagnostic, never a replacement for a consistent track."""
    diagnostics = {}
    for name in result["retained"]["missed"]:
        best = {view: max((e["score"] for e in result["views"][view] if e["hit"] == name),
                          default=None) for view in VIEWS}
        diagnostics[name] = dict(scores=best,
                                 absent=[v for v, score in best.items() if score is None],
                                 below=[v for v, score in best.items() if score is not None and score < .5])
    return diagnostics


def paired(rows, arm, methods=PROMPTS):
    result = {}
    for method in methods:
        by_photo = {}
        areas = []
        for name, row in rows.items():
            predictions = row[method][arm]
            delta = changes(row["dino"][arm], predictions)
            if arm == "retained":
                delta["missed_views"] = missed_views(row[method])
            by_photo[name] = delta
            for item in predictions["evidence"]:
                l, t, r, b = item["box"]
                areas.append(dict(photo=name, label=item["label"], hit=item["hit"],
                                  fraction=(r-l)*(b-t)))
        result[method] = dict(
            by_photo=by_photo,
            totals={key: sum(len(d[key]) for d in by_photo.values())
                    for key in ("gained", "lost", "unassigned", "repeats")},
            boxes=sorted(areas, key=lambda item: -item["fraction"]),
            control_predictions=[name for name, row in rows.items()
                                 if not row["subjects"] and row[method][arm]["evidence"]],
        )
    return result


def credit_for(path):
    import re
    from html import escape, unescape

    credit = json.loads(path.with_suffix(".credit.json").read_text())
    artist = unescape(re.sub("<[^>]*>", "", credit.get("Artist") or credit["artist"]))
    if artist.startswith('Please attribute as: "'):
        artist = artist.split('"')[1]
    terms = credit.get("LicenseUrl") or credit["terms"]
    if not terms.startswith(("https://creativecommons.org/", "http://creativecommons.org/")):
        raise ValueError(f"Check license for {path}")
    return dict(artist=escape(artist), source=escape(credit["source"]),
                license=escape(credit.get("LicenseShortName") or credit["license"]), terms=escape(terms))


def report(out, stability=False):
    import os
    from lesson_subjects import compare, write_review

    images, manifest = inputs(stability)
    if json.loads((out / "inputs.json").read_text()) != manifest:
        raise ValueError("Independent study inputs changed")
    rows = {}
    methods = manifest["prompts"]
    marks = json.loads((STABILITY if stability else MARKS).read_text())
    for name, path in images.items():
        with Image.open(path) as image:
            size = image.size
        scene = reference(marks[path.relative_to("fixtures").as_posix()], size)
        row = dict(size=size, src=os.path.relpath(path.resolve(), out.resolve()),
                   subjects=scene["subjects"], credit=credit_for(path))
        for method in methods:
            raw = json.loads((out / method / (name + ".json")).read_text())
            row[method] = compare(scene, raw)
        rows[name] = row
    pairs = {arm: paired(rows, arm, methods) for arm in ("single", "retained")}
    (out / "paired.json").write_text(json.dumps(pairs, indent=2))
    if stability:
        from subject_stability import summarize

        evidence = summarize(rows)
        (out / "stability.json").write_text(json.dumps(evidence, indent=2))
        for item in evidence:
            rows[item["photo"]].setdefault("diagnostics", {})[item["name"]] = item
    write_review(out, rows, methods)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["detect", "report"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--stability", action="store_true")
    args = parser.parse_args()
    {"detect": detect, "report": report}[args.action](args.out, args.stability)
