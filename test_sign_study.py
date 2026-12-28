import json
from pathlib import Path

import pytest

import sign_study


def fixture(tmp_path,monkeypatch):
    monkeypatch.setattr(sign_study,'SOURCE',tmp_path)
    (tmp_path/'sample.jpg').mkdir()
    (tmp_path/'sample.jpg/gray.png').write_bytes(b'demo')
    (tmp_path/'sample.credit.json').write_text(json.dumps(dict(
        descriptionurl='https://commons.wikimedia.org/wiki/File:Demo.jpg',
        extmetadata={'Artist':{'value':'Author'},'LicenseShortName':{'value':'CC BY'}})))
    box = [.1,.1,.2,.2]
    scores = {'sample':{'targets':{'board.top':box+['secret'],'board.bottom':box+['secret']}}}
    rows = {f'{m}-sample-{i}':dict(accepted=i!=3,region=dict(box=box,hit=hit,text='secret'))
            for m in sign_study.METHODS for i,hit in enumerate(['board.top','board.top',None,None])}
    reviews = {m:rows for m in sign_study.METHODS}
    summary = {'sample':{m:dict(accepted=3,subjects={'board':dict(located=True)})
                         for m in sign_study.METHODS}}
    return scores,reviews,summary


def test_study_uses_physical_count_and_keeps_individual_regions(tmp_path,monkeypatch):
    data = sign_study.scene('sample',tmp_path,*fixture(tmp_path,monkeypatch))
    assert data['subjects']==1 and len(data['refs'])==2
    assert 'secret' not in json.dumps(data)
    for method in sign_study.METHODS:
        assert data[method]['count']==1
        assert len(data[method]['matched'])==2
        assert len(data[method]['extras'])==1


def test_study_refuses_inconsistent_summaries(tmp_path,monkeypatch):
    scores,reviews,summary=fixture(tmp_path,monkeypatch)
    summary['sample']['tiles']['accepted']=4
    with pytest.raises(ValueError):
        sign_study.scene('sample',tmp_path,scores,reviews,summary)
