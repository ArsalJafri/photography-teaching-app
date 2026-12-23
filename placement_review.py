"""Render an offline two-layer review from the saved experiment."""
import json
import os
from pathlib import Path
import sys

from semantic_scores import read
from semantic_study import sources


def build(folder):
    scenes = []
    for split in ('semantic', 'diagnostics', 'vessels'):
        models = ('r18',) if split == 'vessels' else ('r18', 'dino')
        results = {m: read(folder / f'{m}-{split}.json') for m in models}
        images = ({name: Path('fixtures/vessels-01', name) for name in results['r18']}
                  if split == 'vessels' else sources(split))
        for name, path in images.items():
            scenes.append(dict(split=split, name=Path(name).stem,
                               path=os.path.relpath(path.resolve(strict=True), folder.resolve()),
                               ref=results['r18'][name]['reference'],
                               models={m: results[m][name] for m in models}))
    render(folder, scenes)


def render(folder, scenes):
    payload = json.dumps(scenes).replace('<', r'\u003c')
    template = Path('placement_review.html').read_text()
    with (folder / 'index.html').open('x') as page:
        page.write(template.replace('/*SCENES*/', payload))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
