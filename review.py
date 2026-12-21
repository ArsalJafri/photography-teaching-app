"""Build the blind review page and measure an exported set of observations."""

import argparse
import json
from pathlib import Path

from PIL import Image

from benchmark import OUT, sources
from photo_probe import composition


def photos():
    items = []
    for row in sources("held"):
        name = row["id"]
        with Image.open(OUT / f"{name}.png") as image:
            items.append(dict(id=name, width=image.width, height=image.height))
    return items


def measure(items, answers):
    if not isinstance(answers, dict) or set(answers) != {item["id"] for item in items}:
        raise ValueError("Expected one response for each held-out photo")
    observations = []
    for item in items:
        name = item["id"]
        answer = answers[name]
        if not isinstance(answer, dict):
            raise ValueError(f"Invalid observation for {name}")
        choice = answer.get("choice")
        if choice not in ("single", "multiple", "none", "unsure"):
            raise ValueError(f"Missing choice for {name}")
        record = dict(id=name, choice=choice)
        if choice == "single":
            placement = answer.get("impression", "unsure")
            if placement not in ("left", "right", "neither", "unsure"):
                raise ValueError(f"Unknown impression for {name}")
            check = composition(answer.get("anchor"), [0, 0, item["width"], item["height"]])
            if check["status"] != "ok":
                raise ValueError(f"Invalid face center for {name}")
            record.update(impression=placement, measurement=check)
        observations.append(record)
    return observations


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("answers", nargs="?", type=Path)
    args = parser.parse_args()
    items = photos()
    if args.answers:
        answers = json.loads(args.answers.read_text(encoding="utf-8"))
        result = measure(items, answers)
        dest = args.answers.with_suffix(".measured.json")
        with dest.open("x", encoding="utf-8") as output:
            json.dump(result, output, indent=2)
    else:
        template = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
        dest = OUT / "review.html"
        dest.write_text(template.replace("/*PHOTOS*/[]", json.dumps(items)), encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()
