"""Replay frozen trial scores with matched denominators and disjoint cohorts."""
import json
from pathlib import Path
import sys

from identity_score import ARMS, evaluate, score, summarize
from identity_trial import VIEWS, inputs


def comparison(scenes, arms):
    rows = evaluate(scenes, arms)
    paired = {name: row for name, row in rows.items()
              if all('found' in row[key] for key in ARMS)}
    changes = {}
    for method in ARMS:
        gains, losses = [], []
        for name, row in rows.items():
            if 'found' not in row[method]:
                continue
            old = set(row['retained']['found'])
            new = set(row[method]['found'])
            gains.extend([name, key] for key in sorted(new-old))
            losses.extend([name, key] for key in sorted(old-new))
        changes[method] = dict(gains=gains, losses=losses)
    gray = {}
    for method in ('gray_list', 'gray_regions'):
        gray[method] = {}
        for name, data in arms.items():
            predictions = data[method]
            if method == 'gray_regions':
                if any(v == 'gray' for v, rank in data['incomplete']['renamed']):
                    continue
                predictions = list(predictions.values())
            if predictions is not None:
                gray[method][name] = score(scenes[name], predictions)
    return dict(photos=len(rows), named=sum(len(s['subjects']) for s in scenes.values()),
                by_method=summarize(scenes, rows), paired_names=list(paired),
                paired=summarize({name: scenes[name] for name in paired}, paired), versus_retained=changes, gray=gray)


def replay(root):
    used = set()
    report = {}
    for cohort, groups in [('study', ('main', 'water')), ('holdout', ('check',))]:
        scenes, arms = {}, {}
        for group in groups:
            batch = f'identity-{group}-02'
            folder = root/'results'/batch
            source = root/'fixtures'/batch
            images = inputs(source)
            hashes = json.loads((root/f'identity_{group}_hashes.json').read_text())
            if any(hashes != json.loads(path.read_text()) for path in
                   (folder/'trial-inputs.json', source/'hashes.json')):
                raise ValueError(f'Image manifest changed in {batch}')
            if used.intersection(hashes.values()):
                raise ValueError('Repeated photo across batches')
            used.update(hashes.values())
            refs = json.loads((root/f'identity_{group}_references.json').read_text())
            data = json.loads((folder/'arms.json').read_text())
            if refs.keys() != images.keys() or refs != json.loads((source/'references.json').read_text()):
                raise ValueError(f'Reference mismatch in {batch}')
            if evaluate(refs, data) != json.loads((folder/'scores.json').read_text()):
                raise ValueError(f'Score replay failed in {batch}')
            for name in refs:
                missing = [v for v in VIEWS if not (folder/name/(v+'.json')).exists()]
                if missing != data[name].get('untested', {}).get('listed', []):
                    raise ValueError(f'List availability mismatch in {batch}/{name}')
                scenes[f'{batch}/{name}'] = refs[name]
                arms[f'{batch}/{name}'] = data[name]
        report[cohort] = comparison(scenes, arms)
    return report


if __name__ == '__main__':
    result = replay(Path.cwd())
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(result, stream, indent=2)
