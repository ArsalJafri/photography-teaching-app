"""Compare a fixed bridge-only query with saved extended DINO results offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from lesson_subjects import VIEWS, compare, grounding_detector, infer, write_review

BATCHES = ("independent-subjects-01", "subject-stability-01")
CONTROLS = ("a3.jpg", "t20.jpg", "s12.jpg", "l35.jpg",
            "b31.jpg", "t24.jpg", "m15.jpg", "a25.jpg")
QUERY = "bridge."


def inputs():
    images, references, origins = {}, {}, {}
    for batch in BATCHES:
        folder = Path("results") / batch
        records = json.loads((folder / "inputs.json").read_text())
        rows = json.loads((folder / "scores.json").read_text())
        for name, row in rows.items():
            marks = {k: s for k, s in row["subjects"].items() if s["label"] == "bridge"}
            if not marks and name not in CONTROLS:
                continue
            if name in images or (marks and name in CONTROLS):
                raise ValueError(f"Duplicate or conflicting references for {name}")
            file = (folder / row["src"]).resolve()
            checksum = sha256(file.read_bytes()).hexdigest()
            if checksum != records["images"][name]["sha256"]:
                raise ValueError(f"Changed image for {name}")
            with Image.open(file) as im:
                if list(im.size) != row["size"]:
                    raise ValueError(f"Changed dimensions for {name}")
            images[name] = file
            references[name] = dict(subjects=marks, credit=row["credit"], size=row["size"])
            origins[name] = dict(batch=batch, image=checksum, marks=marks,
                                 prompt=records["prompts"]["extended"],
                                 prediction=sha256((folder/"extended"/(name+".json")).read_bytes()).hexdigest())
    if set(CONTROLS)-images.keys():
        raise ValueError("Missing controls")
    return images, references, dict(images=origins, query=QUERY, views=list(VIEWS))


def detect(out):
    import torch

    images, _, manifest = inputs()
    out.mkdir(exist_ok=False)
    (out / "inputs.json").write_text(json.dumps(manifest, indent=2))
    torch.set_num_threads(6)
    detector = grounding_detector(Path("fixtures/semantic-models/dino"), QUERY)
    infer(detector, images, out / "bridge")


def bridges(row, raw):
    """Keep all classes during selection, then inspect exact bridge labels only."""
    scene = dict(target="bridge", positive=bool(row["subjects"]), subjects=row["subjects"])
    result = compare(scene, raw)
    for arm in ("single", "retained"):
        selected = result[arm]["evidence"]
        result[arm]["other_labels"] = [e for e in selected if e["label"] != "bridge"]
        result[arm]["evidence"] = [e for e in selected if e["label"] == "bridge"]
    return result


def metrics(rows, method, arm):
    totals = dict(found=[], missed=[], wrong_location=[], repeats=[], controls=[], clean_controls=[])
    for name, row in rows.items():
        r = row[method][arm]
        if not row["subjects"]:
            totals["controls" if r["evidence"] else "clean_controls"].append(name)
            continue
        if r["missed"]:
            totals["missed"].append(name)
        for e in r["evidence"]:
            if not e["hit"]:
                totals["wrong_location"].append(name)
            elif e["repeat"]:
                totals["repeats"].append(name)
            else:
                totals["found"].append(dict(photo=name, name=e["hit"], iou=e["iou"]))
    return totals


def report(out):
    import os
    from subject_stability import describe

    images, rows, manifest = inputs()
    if manifest != json.loads((out / "inputs.json").read_text()):
        raise ValueError("Bridge study inputs changed")
    methods = ("extended", "bridge")
    for name, row in rows.items():
        row["src"] = os.path.relpath(images[name], out.resolve())
        folder = Path("results") / manifest["images"][name]["batch"]
        for method, source in zip(methods, (folder, out)):
            raw = json.loads((source / method / (name + ".json")).read_text())
            row[method] = bridges(row, raw)
        row["diagnostics"] = {
            key: dict(label="bridge", **{m: describe(row[m], key, subject) for m in methods})
            for key, subject in row["subjects"].items()
        }
    results = {method: {arm: metrics(rows, method, arm) for arm in ("single", "retained")}
               for method in methods}
    (out / "comparison.json").write_text(json.dumps(results, indent=2))
    write_review(out, rows, methods)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["detect", "report"])
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    {"detect": detect, "report": report}[args.action](args.out)
