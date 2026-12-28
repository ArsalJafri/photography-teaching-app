import pytest
from text_pair_review import pair, scene, VIEWS


def test_comparison_requires_same_region_and_records_decision_change():
    row = dict(region=dict(text='label'),accepted=True,answers={v:'sign' for v in VIEWS})
    other = dict(row,accepted=False,answers={v:'other' for v in VIEWS})
    assert 'Verdict changed' in pair('old','key',row,other)
    with pytest.raises(ValueError):
        pair('old','key',row,dict(other,region={}))


def test_unassigned_location_does_not_receive_credit():
    p = dict(box=[0,0,.5,.5],hit=None)
    row = dict(targets={'shop.label':[.5,.5,1,1,'name']},geometry=[p],confirmed=[])
    report = dict(marked=['shop'],after_context=[],with_geometry=[])
    html = scene('photo',row,report,{'geometry-photo-0':dict(accepted=True)})
    assert 'shop · Missed' in html and 'unassigned' in html
