"""Prepare the frozen subject and creator cohorts without overlays."""
from pathlib import Path
import sys
from PIL import Image
from creator_context import inputs as creators
from secondary_context import inputs as controls, ROOT, read
from vision_study import gray


def sources():
    cohorts = read(ROOT/'subject-context-01.json')
    return {**controls(cohorts), **creators()}


if __name__ == '__main__':
    out = Path(sys.argv[1])/'gray'
    out.mkdir(parents=True)
    for name, path in sources().items():
        with Image.open(path) as im:
            gray(im.convert('RGB')).save(out/(name+'.png'))
