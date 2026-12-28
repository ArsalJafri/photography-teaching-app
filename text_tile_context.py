"""Check all tile proposals with the locked outlined crop prompt."""
from pathlib import Path
import sys

from text_stress import read
from text_target import TARGET, outlined, run


def cases(root):
    for name,row in read(root/'text-tiles-01/scores.json').items():
        for i,p in enumerate(row['tiles']):
            yield f'tile-{name}-{i}',root/'text-distant-01'/(name+'.jpg'),p


if __name__=='__main__':
    run(Path('results'),Path(sys.argv[1]),cases,outlined,TARGET)
