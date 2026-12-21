"""Collect subject proposals locally, independently of reviewer annotations."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from benchmark import OUT, sources
from collect import predict


FOLDER = Path("results/subjects")
PROMPT = """Which single visible subject stands out most in this photograph?
Give a tight box around it. If several subjects compete or the scene is diffuse,
return {"subjects":[]}. Otherwise return {"subjects":[{"name":"short visible description",
"box":[left,top,right,bottom]}]}. Use integer coordinates normalized to 0..1000,
origin top left. Return only JSON."""


def photos():
    return [row["id"] for split in ("tune", "held") for row in sources(split)
            if row["id"].startswith(("a", "l")) or row["id"] in ("p20", "p23", "p43", "w6")]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(engine):
    FOLDER.mkdir(parents=True, exist_ok=True)
    paths = [OUT / f"{name}.png" for name in photos()]
    pending = []
    for path in paths:
        dest = FOLDER / f"{path.stem}.{engine}.json"
        if dest.exists():
            record = json.loads(dest.read_text())
            if record["hash"] != digest(path) or (engine == "model" and record["prompt"] != PROMPT):
                raise ValueError(f"Stale observation for {path}")
        else:
            pending.append(path)
    if not pending:
        return
    if engine == "vision":
        lines = subprocess.check_output(["swift", "saliency.swift", *pending], text=True).splitlines()
        observations = map(json.loads, lines)
    else:
        observations = (dict(prompt=PROMPT, **predict(path, PROMPT)) for path in pending)
    for path, result in zip(pending, observations, strict=True):
        dest = FOLDER / f"{path.stem}.{engine}.json"
        temp = dest.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(hash=digest(path), **result)), encoding="utf-8")
        temp.replace(dest)
        print(path.stem, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", choices=["vision", "model"])
    collect(parser.parse_args().engine)
