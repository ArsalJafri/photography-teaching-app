from pathlib import Path
from hashlib import sha256
import json

import pytest
from PIL import Image

from paired_validation import SOURCE, verify, score
from boat_agreement import VIEWS


def sample(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    SOURCE.mkdir(parents=True)
    p = SOURCE/'abc.jpg'
    Image.new('RGB', (480, 320)).save(p)
    Path('paired_validation.sha256').write_text(sha256(p.read_bytes()).hexdigest()+'  '+str(p)+'\n')
    Path('subject_paired.json').write_text(json.dumps({'abc.jpg':['boat',[240,160],[60,40,120,100],None]}))
    return p


def test_wrong_bytes_fail_before_scoring(tmp_path, monkeypatch):
    p = sample(tmp_path, monkeypatch)
    assert verify() == {p.name:p}
    p.write_bytes(b'changed')
    with pytest.raises(ValueError, match='Invalid validation input'):
        verify()


def test_paired_input_and_outcome(tmp_path, monkeypatch):
    p = sample(tmp_path, monkeypatch)
    for model in ['r18', 'dino']:
        folder = tmp_path/model
        folder.mkdir()
        data = {k: [dict(label='boat', box=[.25,.25,.50,.625], score=.9)] for k in VIEWS}
        (folder/(p.name+'.json')).write_text(json.dumps(data))
    result = score(tmp_path)
    for group in result['summary'].values():
        assert group == dict(hit=[p.name],wrong=[],control=[])
