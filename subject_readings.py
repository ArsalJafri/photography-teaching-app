"""Render curated, unordered subject readings with the existing lesson player."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def paths_for(scene, reading, size):
    w, h = size
    paths = []
    for key in reading["lines"]:
        path = scene["lines"][key]
        if len(path) < 2 or any(not (0 <= x <= w and 0 <= y <= h) for x, y in path):
            raise ValueError(f"Invalid stroke for {key}")
        paths.append(path)
    if not paths:
        raise ValueError("Missing strokes")
    return paths


def prepare(scene, record, source):
    size = record["size"]
    with Image.open(source) as photo:
        if list(photo.size) != size:
            raise ValueError("Reference dimensions changed")
    marks = record["subjects"]
    hits = record["dino"]["retained"]["found"]
    readings = []
    for reading in scene["readings"]:
        targets = {key: marks[key] for key in reading["marks"]}
        paths = paths_for(scene, reading, size)
        readings.append(dict(reading, exercise=scene["exercise"], targets=targets,
                             trace=dict(kind="subjects", paths=paths)))
    if readings[0]["marks"] or any(not r["marks"] for r in readings[1:]):
        raise ValueError("Show the whole scene first")
    credit = record.get("credit")
    if not credit:
        meta = json.loads((ROOT/"fixtures"/"commons"/(Path(scene["photo"]).stem+".credit.json")).read_text())
        credit = dict(artist=meta["artist"], license=meta["license"], source=meta["source"], terms=meta["terms"])
    return dict(name=scene["photo"], dimensions=size, image=source.name, mode="trace",
                reviewed=True, released=False, readings=readings, trace=readings[0]["trace"],
                study=dict(readings[0], short=scene["short"]), attribution=credit,
                evidence=dict(manual=marks, matched=hits,
                              source=scene["batch"], sha256=sha256(source.read_bytes()).hexdigest()))


def build(out):
    scenes = json.loads((ROOT / "subject_readings.json").read_text())
    inputs = {}
    rows = []
    for scene in scenes:
        folder = RESULTS / scene["batch"]
        name = scene["photo"]
        record = json.loads((folder / "scores.json").read_text())[name]
        source = (folder / record["src"]).resolve()
        entry = json.loads((folder / "inputs.json").read_text())["images"][name]
        expected = entry["sha256"] if isinstance(entry, dict) else entry
        if sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed source for {name}")
        if source.name in inputs:
            raise ValueError(f"Duplicate photograph {name}")
        inputs[source.name] = source
        rows.append(prepare(scene, record, source))
    out.mkdir(parents=True, exist_ok=False)
    for name, source in inputs.items():
        (out / name).write_bytes(source.read_bytes())
    data = json.dumps(rows, ensure_ascii=False, indent=2)
    template = (ROOT / "lesson_preview.html").read_text()
    (out / "measurements.json").write_text(data)
    (out / "index.html").write_text(template.replace("/*DATA*/[]", data.replace("<", r"\u003c")))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
