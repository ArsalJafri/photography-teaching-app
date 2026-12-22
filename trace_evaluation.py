"""Local, exploratory repeatability checks. No independent accuracy claims."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from lesson_stability import variants
from traces import detect


def compare(image, reference, name, variant):
    proposal = detect(variant)
    result = dict(simulation=name, proposal=proposal)
    if reference["status"] == "candidate" and reference["kind"] == proposal.get("kind"):
        def points(trace):
            if trace["kind"] == "leading":
                # Traverse up the left and down the right for mirror correspondence.
                return np.array(trace["path"] + trace["contours"]["right"][::-1])
            if trace["kind"] == "symmetry":
                sides = trace["contours"]
                return np.array(sides["left"] + trace["path"] + sides["right"])
            return np.array(trace["path"])

        path = points(proposal) * np.array(image.size) / variant.size
        expected = points(reference)
        if name == "mirror":
            if reference["kind"] == "symmetry":
                path = path.reshape(3, 2, 2)[::-1].reshape(6, 2)
            else:
                path = path[::-1]
            path[:, 0] = image.width - path[:, 0]
        if len(path) != len(expected):
            result["path_size_changed"] = True
            return result
        distances = np.linalg.norm(path - expected, axis=1)
        result.update(median_pixels=float(np.median(distances)), max_pixels=float(max(distances)))
    return result


def main():
    root = Path("results/pilot")
    guides = Path("fixtures/Photography_Teaching_App_Test_Images/instagram-screenshots")
    inputs = [root / "doorway-crop.png", root / "pagoda-crop.png", root / "grid.png",
              guides / "foreground-outline-only.png", guides / "frame-within-a-frame-outline-only.png"]
    inputs.extend(Path("results/commons") / (row["id"] + ".png")
                  for row in json.loads(Path("commons.json").read_text()))
    records = []
    for source in inputs:
        with Image.open(source) as file:
            image = file.convert("RGB")
        reference = detect(image)
        checks = [compare(image, reference, name, variant) for name, variant in variants(image)]
        checks.append(compare(image, reference, "mirror", ImageOps.mirror(image)))
        records.append(dict(source=source.name, dimensions=image.size, original=reference, checks=checks))
        if "kind" in reference or any("kind" in c["proposal"] for c in checks):
            print(source.name, reference.get("kind", "-"),
                  [(c["simulation"], c["proposal"].get("kind", "-"),
                    round(c.get("median_pixels", -1), 2)) for c in checks])
    Path("results/trace-evaluation.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
