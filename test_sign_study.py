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


def test_detail_notes_cover_all_marked_signs_and_stay_in_bounds():
    marks = sign_study.read(sign_study.MARKS)
    notes = sign_study.read(Path('sign_details.json'))
    assert set(marks)==set(notes)==set(sign_study.ORDER)
    for name in marks:
        for detail in sign_study.details(name,marks,notes):
            l,t,r,b = detail['box']
            assert 0<=l<r<=1 and 0<=t<b<=1
            assert detail['title'] and detail['comment']


def test_missing_view_is_not_a_rejection_and_ocr_is_not_exposed():
    answers = dict(gray='sign',jpeg85='sign',half='sign',mirror='other')
    row = dict(region=dict(box=[0,0,1,1],hit='board.name',text='private'),
               answers=answers,accepted=False)
    rows = {'tiles-shop-0':row}
    evidence = sign_study.decisions('shop',rows)
    assert evidence==[dict(box=[0,0,1,1],line='board.name',rejected=['mirrored'])]
    assert sign_study.decisions('other',rows)==[]
    del answers['mirror']
    with pytest.raises(ValueError):
        sign_study.decisions('shop',rows)


def test_unmarked_region_and_disagreement_are_kept_separate():
    row = dict(region=dict(box=[0,0,1,1],hit=None),accepted=True,
               answers=dict(gray='sign',jpeg85='sign',half='sign',mirror='sign'))
    reviews = {'tiles-shop-1':row}
    assert sign_study.decisions('shop',reviews)[0]['line'] is None
    row['answers']['half']='unsure'
    with pytest.raises(ValueError):
        sign_study.decisions('shop',reviews)
