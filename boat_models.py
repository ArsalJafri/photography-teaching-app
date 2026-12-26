"""Paired offline boat evaluation on the same labeled boats and controls."""
from pathlib import Path
import json
import sys

from boat_extent import load_parts, measure
from candidate_retention import BATCHES, ROOT, VIEWS, grade, read, select
from semantic_study import infer, load_detector

FOLDERS = dict(mixed='semantic-01', layers='layers-01', visibility='visibility-01',
               competition='competition-01', fresh='precision-01')


def run(folder):
    keys = read(ROOT/'boat-extent-01.json')
    folder.mkdir(parents=True, exist_ok=False)
    detector = load_detector(Path('fixtures/semantic-models/dino'))
    for batch, source in FOLDERS.items():
        names = [k.split('/')[1] for k in keys if k.startswith(batch+'/')]
        infer(detector, {n: Path('fixtures', source, n) for n in names}, folder/batch)


def evaluate(data, ref, parts):
    decision = select(data, 'stable')
    scores = grade(decision, ref)
    views = measure(data, ref['subject'], parts)
    return dict(label=decision['label'], subject_hit=scores['subject_hit'],
                line=decision['line'], line_hit=scores['line_hit'], views=views)


def report(folder):
    audit = read(ROOT/'boat-extent-01.json')
    marks = read(Path('rowing_extents.json'))
    rows = {}
    for batch, (scores, raw) in BATCHES.items():
        for name, sample in read(ROOT/scores).items():
            key = batch+'/'+name
            if key not in audit:
                continue
            ref = sample['reference']
            parts = load_parts(name, marks[name]) if batch == 'fresh' and name in marks else None
            pair = {}
            for model, path in [('r18', ROOT/raw), ('dino', folder/batch)]:
                pair[model] = evaluate(read(path/(name+'.json')), ref, parts)
            if (pair['r18']['views'] != audit[key]['views'] or
                    any(pair['r18'][k] != sample['stable'][k]
                        for k in ('label', 'subject_hit', 'line', 'line_hit'))):
                raise ValueError('R18 replay mismatch for '+key)
            rows[key] = dict(control=ref['category'] is None, **pair)
    if rows.keys() != audit.keys():
        raise ValueError('Missing comparison rows')
    return rows


def compare(rows):
    summaries = {}
    for method in ('r18', 'dino', 'second'):
        counts = dict(matched=[], wrong=[], controls=[], control_boats=[],
                      supported_lines=[], unsupported_lines=[])
        for name, row in rows.items():
            if method == 'second':
                method_key = 'r18' if row['r18']['label'] else 'dino'
            else:
                method_key = method
            pick = row[method_key]
            if not pick['label']:
                continue
            if row['control']:
                counts['controls'].append(name)
                if pick['label'] == 'boat':
                    counts['control_boats'].append(name)
            else:
                counts['matched' if pick['subject_hit'] else 'wrong'].append(name)
            if pick['line']:
                counts['supported_lines' if pick['line_hit'] else 'unsupported_lines'].append(name)
        summaries[method] = counts
    return summaries


if __name__ == '__main__':
    folder = Path(sys.argv[2])
    if sys.argv[1] == 'infer':
        run(folder)
    elif sys.argv[1] == 'summary':
        print(json.dumps(compare(read(folder/'comparison.json')), indent=2))
    elif sys.argv[1] == 'score':
        result = report(folder)
        with (folder/'comparison.json').open('x') as output:
            json.dump(result, output, indent=2)
            output.write('\n')
    else:
        raise ValueError('Expected infer, score or summary')
