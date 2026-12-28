"""Confirm native OCR with JPEG transcription and four-view geometry."""
import json
from pathlib import Path
import sys

from text_transfer import measure, prepare
from text_trial import METHODS, VIEWS, mutual, normalize, stable


def confirmed(native, doubled):
    words = native['results']['words']
    pools = {v:[p for row in (native,doubled) for method in METHODS
                for p in row['results'][method][v]] for v in VIEWS[1:]}
    pools['gray'] = words['gray']
    return [p for p in stable(pools) if normalize(p['text']) and any(
        mutual(a['box'], p['box']) and normalize(a['text']) == normalize(p['text'])
        for a in words['jpeg85'])]


def compare(native, doubled):
    return {name:dict(native=[p for p in row['paired'] if p['text']],
                      confirmed=confirmed(row,doubled[name]), targets=row['targets'])
            for name,row in native.items()}


if __name__=='__main__':
    binary, folder = sys.argv[1],Path(sys.argv[2])
    folder.mkdir()
    marks = json.loads(Path('text_confirm.json').read_text())
    prepare(folder,marks,'text_confirm_hashes.json',(396,266))
    for scale in (1,2):
        measure(binary,folder,marks,scale)
    data = compare(*(json.loads((folder/f'x{s}/scores.json').read_text()) for s in (1,2)))
    with (folder/'compare.json').open('x') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
