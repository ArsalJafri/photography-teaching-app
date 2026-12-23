"""Prospective test of previously defined rankings on separately marked photos."""
import json
from pathlib import Path
import sys

from competition_review import compare, rank_claims
from layer_validation import run
from placement_layers import read
from visibility_validation import labels_for_run


def report(folder):
    scores = read(folder / 'scores.json')
    rows = rank_claims(scores, folder/'raw')
    comparisons = compare(rows)
    positives = sum(bool(r['reference']['line']) for r in scores.values())
    for methods in comparisons.values():
        for result in methods.values():
            result['unsupported'] = len(result['kept']) - result['hits']
            result['missed'] = positives - result['hits']
            result['withheld'] = len(scores) - len(result['kept'])
    return dict(photos=len(scores), positives=positives, claims=rows, comparisons=comparisons)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    labels = labels_for_run(read(Path('subject_competition.json')))
    run(Path('fixtures/competition-01'), labels, folder)
    (folder/'rankings.json').write_text(json.dumps(report(folder), indent=2)+'\n')
