"""Retrospective comparison of box support, independent of class and line position."""
from pathlib import Path
import json
import sys

from attention_score import ROOT, read, summarize
from placement_layers import center, contains

STUDIES = ('attention-01', 'attention-transfer-01', 'attention-new-01')


def support(primary, secondary):
    if secondary is None:
        return dict(forward=False, reverse=False, mutual=False)
    forward = bool(contains(primary, center(secondary)))
    reverse = bool(contains(secondary, center(primary)))
    return dict(forward=forward, reverse=reverse, mutual=forward and reverse)


def review(cases):
    rows = {}
    for name, row in cases.items():
        language = row['language']
        flags = support(row['primary']['box'], language.get('box'))
        if flags['forward'] != row['support']['gemma']:
            raise ValueError('Original spatial result changed for '+name)
        rows[name] = dict(supported=row['supported'], flags=flags,
                          primary=row['primary']['label'], secondary=language.get('label'))
    return dict(summary=summarize(rows,'flags'), cases=rows)


def study():
    result = {}
    for study_name in STUDIES:
        data = read(ROOT/study_name/'results.json')
        result[study_name] = {key:review(data[key]['cases'])
                              for key in ('rows','non_line_controls')}
    return result


if __name__ == '__main__':
    result = study()
    with Path(sys.argv[1]).open('x') as out:
        json.dump(result,out,indent=2)
        out.write('\n')
