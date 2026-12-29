"""Describe pre-threshold evidence for selected marks, without promoting boxes."""
from itertools import combinations, product

from candidate_ranks import VIEWS, matches
from identity_score import overlap


def describe(result, name, subject):
    """Compare top class proposals and the best consistent path through the mark."""
    choices, top = {}, {}
    for view in VIEWS:
        items = result["views"][view]
        proposals = [item for item in items if item["label"] == subject["label"]]
        best = max(proposals, key=lambda e: e["score"], default=None)
        top[view] = None if best is None else dict(
            score=best["score"], box=best["box"], hit=best["hit"],
            iou=overlap(subject["box"], best["box"]))
        choices[view] = [item for item in proposals if item["hit"] == name]

    # Require actual pairwise agreement, even for the diagnostic low-score path.
    paths = (path for path in product(*choices.values())
             if all(matches(a, b) for a, b in combinations(path, 2)))
    best_path = max(paths, key=lambda path: min(p["score"] for p in path), default=None)
    if name in result["retained"]["found"]:
        reason = "retained"
    elif not all(choices.values()):
        reason = "missing label" if not all(top.values()) else "no unique point match"
    elif not best_path:
        reason = "inconsistent boxes"
    else:
        reason = "below cutoff"
    path = {}
    if best_path:
        for view, e in zip(VIEWS, best_path, strict=True):
            path[view] = dict(score=e["score"], box=e["box"], iou=e["iou"])
    return dict(reason=reason, top=top, path=path,
                absent=[v for v in VIEWS if not top[v]],
                off_mark=[v for v in VIEWS if top[v] and top[v]["hit"] != name],
                weak=[v for v, e in path.items() if e["score"] < .5],
                agreement=min((overlap(a["box"], b["box"]) for a, b in combinations(path.values(), 2)),
                              default=None))


def summarize(rows):
    """Retain named paired changes, including extent changes across prompts."""
    observations = []
    for photo, row in rows.items():
        for name, subject in row["subjects"].items():
            entry = dict(photo=photo, name=name, label=subject["label"])
            for method in ("dino", "extended"):
                entry[method] = describe(row[method], name, subject)
            a, b = entry["dino"], entry["extended"]
            entry["paired_iou"] = {v: overlap(a["path"][v]["box"], b["path"][v]["box"])
                                   for v in VIEWS if a["path"] and b["path"]}
            observations.append(entry)
    return observations
