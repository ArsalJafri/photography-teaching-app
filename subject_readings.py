"""Render curated, unordered subject readings with the existing lesson player."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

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


def connect_panorama(row, edition):
    """Reuse the reviewed foreground and thirds only on the identical full frame."""
    lessons = json.loads((edition / "measurements.json").read_text())
    lesson = next(item for item in lessons if item["name"] == row["name"])
    digest = sha256((edition / lesson["image"]).read_bytes()).hexdigest()
    if digest != row["evidence"]["sha256"] or lesson["dimensions"] != row["dimensions"]:
        raise ValueError("Panorama does not match the reviewed frame")
    if not lesson["reviewed"]:
        raise ValueError("Panorama lessons require review")
    row["readings"][0]["tab"] = row["study"]["short"]
    for key in ("foreground", "trace", "study", "mode", "framing", "crop", "color"):
        row[key] = lesson[key]


def build(out, *, panorama=False):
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
    if panorama:
        landscape = next(row for row in rows if row["name"] == "l44.png")
        connect_panorama(landscape, RESULTS / "ten-techniques-05")
        rows.remove(landscape)
        rows.insert(0, landscape)
    out.mkdir(parents=True, exist_ok=False)
    for name, source in inputs.items():
        (out / name).write_bytes(source.read_bytes())
    data = json.dumps(rows, ensure_ascii=False, indent=2)
    template = (ROOT / "lesson_preview.html").read_text()
    (out / "measurements.json").write_text(data)
    (out / "index.html").write_text(template.replace("/*DATA*/[]", data.replace("<", r"\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--panorama", action="store_true",
                        help="Open with the connected foreground, thirds and building readings")
    args = parser.parse_args()
    build(args.out, panorama=args.panorama)
