"""Offline review queue for otherwise consistent boxes with one weak view."""
from candidate_ranks import VIEWS, matches, tracks
from identity_score import overlap, score


def candidates(data):
    """Use detector outputs only. Keep each new gray rank separate."""
    accepted = {path[0][0] for path in tracks(data)}
    pools = [list(enumerate(data[view], 1)) for view in VIEWS]

    def visit(path, weak):
        if len(path) == len(pools):
            if weak:
                yield path
            return
        for rank, box in pools[len(path)]:
            low = box["score"] < .5
            if weak and low:
                continue
            if all(matches(box, prev) for _, prev in path):
                yield from visit(path + [(rank, box)], weak or low)

    for rank, gray in pools[0]:
        if rank in accepted:
            continue
        paths = list(visit([(rank, gray)], gray["score"] < .5))
        if not paths:
            continue
        # Preserve all contributing ranks. The displayed path has the strongest minimum.
        best = max(paths, key=lambda path: min(e["score"] for _, e in path))
        weak, = [v for v, (_, e) in zip(VIEWS, best) if e["score"] < .5]
        yield dict(label=gray["label"], box=gray["box"], rank=rank, weak=weak,
                   ranks=[[r for r, _ in path] for path in paths],
                   observations={v: dict(rank=r, score=e["score"], box=e["box"],
                                         gray_iou=overlap(gray["box"], e["box"]))
                                 for v, (r, e) in zip(VIEWS, best)})


def audit(scene, data, retained):
    """Grade after selection. Never add a candidate to the retained result."""
    items = list(candidates(data))
    graded = score(scene, items)
    for item, evidence in zip(items, graded["evidence"], strict=True):
        item["evidence"] = evidence
        if evidence["hit"] in retained["found"] or evidence["repeat"]:
            item["status"] = "repeat"
        elif evidence["hit"]:
            item["status"] = "additional mark"
        elif evidence["ambiguous"]:
            item["status"] = "ambiguous"
        else:
            item["status"] = "unassigned"
    return items


def replay(folder):
    """Read immutable detector output and verify the retained arm before comparing."""
    from hashlib import sha256
    import json
    from lesson_subjects import compare

    saved = json.loads((folder / "inputs.json").read_text())
    rows = json.loads((folder / "scores.json").read_text())
    if rows.keys() != saved["images"].keys() or saved["views"] != list(VIEWS):
        raise ValueError("Unexpected images or views")
    for photo, row in rows.items():
        source = folder / row["src"]
        record = saved["images"][photo]
        expected = record["sha256"] if isinstance(record, dict) else record
        if sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed photograph: {photo}")
        subjects = row["subjects"]
        scene = dict(target="person", subjects=subjects,
                     positive=any(s["label"] == "person" for s in subjects.values()))
        for method in ("r18", "dino", "study", "extended"):
            if method not in row:
                continue
            data = json.loads((folder / method / (photo + ".json")).read_text())
            result = compare(scene, data)
            if any(result[key] != row[method][key] for key in ("views", "retained", "single")):
                raise ValueError(f"Evidence mismatch: {photo} {method}")
            items = audit(scene, data, result["retained"])
            yield dict(batch=folder.name, photo=photo, method=method, src=source.resolve(),
                       size=row["size"], credit=row.get("credit"), subjects=subjects,
                       accepted=result["retained"]["found"], items=items)


def report(folders, out):
    import json
    import os
    from collections import Counter
    from pathlib import Path

    results = []
    notes = json.loads(Path("weak_view_notes.json").read_text())
    for folder in folders:
        for result in replay(folder):
            result["src"] = os.path.relpath(result["src"], out.resolve())
            page = notes.get(folder.name, {}).get(result["photo"], {})
            for item in result["items"]:
                key = f'{result["method"]}:{item["rank"]}'
                if key in page:
                    item["note"] = page[key]
            results.append(result)
    payload = json.dumps(results, indent=2)
    template = Path("weak_view_review.html").read_text()
    out.mkdir(exist_ok=False)
    (out / "review.json").write_text(payload)
    (out / "index.html").write_text(template.replace("__DATA__", payload.replace("<", r"\u003c")))
    print(len(results), "comparisons", Counter(c["status"] for r in results for c in r["items"]))


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    args = parser.parse_args()
    report(args.folders, args.out)
