"""Explore stable text rectangles without assigning a transcription."""
import json
from pathlib import Path
import sys

from text_confirm import confirmed
from text_context import run
from text_trial import METHODS, VIEWS, mutual, stable


def additional(native,doubled):
    words = confirmed(native,doubled)
    pools = {v:[p for row in (native,doubled) for m in METHODS
                for p in row['results'][m][v]] for v in VIEWS[1:]}
    pools['gray'] = native['results']['rectangles']['gray']
    return [p for p in stable(pools)
            if not any(mutual(p['box'],w['box']) for w in words)]


def cases(root):
    def scores(folder):
        return json.loads((root/folder/'scores.json').read_text())

    for batch in ('text-01','text-transfer-03','text-confirm-01','text-stress-01'):
        pilot = batch=='text-01'
        a = scores(batch if pilot else batch+'/x1')
        b = scores('text-transfer-03/x2' if pilot else batch+'/x2')
        for name,row in a.items():
            folder = 'identity-'+row['group']+'-02' if pilot else batch
            for i,p in enumerate(additional(row,b[name])):
                yield f'geometry-{name}-{i}',root/folder/(name+'.jpg'),p


if __name__=='__main__':
    run(Path('results'),Path(sys.argv[1]),cases)
