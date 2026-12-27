"""Retrospective secondary evidence for existing R18 choices only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from candidate_ranks import tracks
from line_competition import ROOT, VIEWS, read, select
from semantic_study import infer, load_detector
from subject_context import matches

GROUPS = ('rows', 'non_line_controls')
RULES = ('require_agreement', 'veto_disagreement', 'require_track')


def inputs(cohorts):
    manifest = {Path(p):h for h,p in (line.split() for line in
                Path('area_trial.sha256').read_text().splitlines())}
    images = {}
    for group in GROUPS:
        for name in cohorts[group]:
            path = Path('fixtures/area-trial-01')/name
            if name in images or sha256(path.read_bytes()).hexdigest() != manifest[path]:
                raise ValueError(name)
            images[name] = path
    return images


def compare(primary, secondary):
    pick = select(primary, 'stable')
    if not pick['label']:
        raise ValueError('Expected a stable primary choice')
    other = select(secondary, 'stable')
    if other['label']:
        state = 'agree' if matches(pick, other) else 'disagree'
    else:
        state = 'absent'
    paths = [[rank for rank, _ in path] for path in tracks(secondary)
             if all(matches(primary[v][0], p) for v, (_, p) in zip(VIEWS, path))]
    return dict(primary=pick, secondary=other, state=state, paths=paths,
                require_agreement=state == 'agree', veto_disagreement=state != 'disagree',
                require_track=bool(paths))


def summarize(rows):
    result = {}
    for rule in RULES:
        counts = dict(kept=[], lost=[], remaining=[], prevented=[])
        for name, row in rows.items():
            if row['supported']:
                key = 'kept' if row[rule] else 'lost'
            else:
                key = 'remaining' if row[rule] else 'prevented'
            counts[key].append(name)
        result[rule] = counts
    return result


def audit(folder, cohorts):
    inputs(cohorts)
    result = {}
    for group in GROUPS:
        rows = {}
        for name, saved in cohorts[group].items():
            filename = name+'.json'
            row = compare(read(ROOT/'area-trial-01/r18'/filename), read(folder/'dino'/filename))
            if (row['primary']['label'] != saved['label']
                    or bool(row['primary']['line']) != (group == 'rows')):
                raise ValueError('Primary mismatch '+name)
            row['supported'] = saved['supported' if group == 'rows' else 'matched']
            rows[name] = row
        result[group] = dict(summary=summarize(rows), cases=rows)
    return result


if __name__ == '__main__':
    command, path = sys.argv[1:]
    folder = Path(path)
    cohorts = read(ROOT/'subject-context-01.json')
    if command == 'infer':
        infer(load_detector(Path('fixtures/semantic-models/dino')), inputs(cohorts), folder/'dino')
    elif command == 'score':
        result = audit(folder, cohorts)
        with (folder/'results.json').open('x') as out:
            json.dump(result, out, indent=2)
            out.write('\n')
    else:
        raise ValueError(command)
