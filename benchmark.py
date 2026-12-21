"""Offline review and optional local detector collection for the Commons benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from collect import predict
from review_scores import report
from photo_probe import render

OUT = Path("results/commons")
DATA = Path("fixtures/commons")


def sources(split):
    records = json.loads(Path("commons.json").read_text(encoding="utf-8"))
    if len({item["sha256"] for item in records}) != len(records):
        raise ValueError("Duplicate source")
    return [item for item in records if item["split"] == split]


def prepare(item):
    name = item["id"]
    path = DATA / f"{name}.jpg"
    if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError(f"Source changed for {name}")
    image, _ = render(path, {"rendering": []})
    image.save(OUT / f"{name}.png")


def save_response(path, engine, observation):
    record = dict(input_hash=hashlib.sha256(path.read_bytes()).hexdigest(), **observation)
    path.with_suffix(f".{engine}.json").write_text(json.dumps(record))


def collect(records, engine):
    paths = [OUT / (item["id"] + ".png") for item in records]
    paths = [p for p in paths if not p.with_suffix(f".{engine}.json").exists()]
    if engine == "vision" and paths:
        output = subprocess.check_output(["swift", "face_boxes.swift", *paths], text=True)
        for path, line in zip(paths, output.splitlines(), strict=True):
            save_response(path, engine, json.loads(line))
    if engine == "model":
        for path in paths:
            save_response(path, engine, predict(path))
            print(path.stem, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "vision", "model", "score"])
    parser.add_argument("split", choices=["tune", "held"])
    args = parser.parse_args()
    records = sources(args.split)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "prepare":
        for item in records:
            prepare(item)
    elif args.stage == "score":
        report(records, args.split, OUT)
    else:
        collect(records, args.stage)


if __name__ == "__main__":
    main()
