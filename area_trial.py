"""Prospective audit of a frozen relative-area split. No model or lesson changes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from area_calibration import ROOT, compare
from line_competition import assess, read, reference, summarize
from paired_validation import verify
from semantic_study import infer, load_detector

SOURCE = Path('fixtures/area-trial-01')
LABELS = Path('subject_area_trial.json')
MANIFEST = Path('area_trial.sha256')
CALIBRATION = ROOT/'area-calibration-01.json'


def inputs():
    return verify(SOURCE, LABELS, MANIFEST)


def evaluate(rows, split):
    base = summarize(rows)
    return dict(original=base['original'], blanket=base['filtered'],
                calibrated=compare(rows, split))


def study(folder):
    split = read(CALIBRATION)['split']
    labels = read(LABELS)
    targets = []
    rows = {}
    for name in inputs():
        ref = reference(labels[name])
        if ref['line']:
            targets.append(name)
        decision = assess(read(folder/'r18'/(name+'.json')), ref)
        if decision:
            rows[name] = decision
    groups = {}
    for key in sorted({n[0] for n in labels}):
        groups[key] = evaluate({k:v for k,v in rows.items() if k.startswith(key)}, split)
    return dict(photos=len(labels), targets=targets, rows=rows, split=split,
                calibration_sha256=sha256(CALIBRATION.read_bytes()).hexdigest(),
                overall=evaluate(rows, split), groups=groups)


if __name__ == '__main__':
    command, path = sys.argv[1:]
    folder = Path(path)
    if command == 'infer':
        images = inputs()
        infer(load_detector(Path('fixtures/semantic-models/r18')), images, folder/'r18')
    elif command == 'score':
        result = study(folder)
        with (folder/'results.json').open('x') as output:
            json.dump(result, output, indent=2)
            output.write('\n')
    else:
        raise ValueError('Choose infer or score')
