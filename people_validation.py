"""Prospective four-view competition check on independently marked street photos."""
from pathlib import Path
import json
import sys

from line_competition import assess, read, reference, summarize
from paired_validation import infer, load_detector, verify

SOURCE = Path('fixtures/people-lines-01')
LABELS = Path('subject_people_lines.json')
MANIFEST = Path('people_lines.sha256')


def inputs():
    return verify(SOURCE, LABELS, MANIFEST)


def score(folder):
    labels = read(LABELS)
    rows = {}
    for name in inputs():
        result = assess(read(folder/'r18'/(name+'.json')), reference(labels[name]))
        if result:
            rows[name] = result
    return dict(photos=len(labels), targets=sum(bool(reference(v)['line']) for v in labels.values()),
                rows=rows, summary=summarize(rows))


if __name__ == '__main__':
    command, path = sys.argv[1:]
    folder = Path(path)
    if command == 'infer':
        images = inputs()
        infer(load_detector(Path('fixtures/semantic-models/r18')), images, folder/'r18')
    elif command == 'score':
        result = score(folder)
        with (folder/'results.json').open('x') as f:
            json.dump(result, f, indent=2)
            f.write('\n')
    else:
        raise ValueError('Choose infer or score')
