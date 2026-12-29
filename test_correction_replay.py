import pytest
from correction_replay import BATCH, replay


def run(events):
    data,zones = {},{}
    for name,old,new in [('miss',False,True),('gain',False,True),('loss',True,False),
                         ('both',False,False),('control',None,None)]:
        data[name] = {m:dict(subjects={} if flag is None else {'board':dict(located=flag,exact=False)},
                             unassigned=[],accepted=int(bool(flag))) for m,flag in [('confirmed',old),('tiles',new)]}
        zones[name] = [dict(kind='board',box=[0,0,.6,.6])]
    return replay(data,dict(batch=BATCH,corrections=events),zones)


def event(photo='miss',kind='miss',point=None):
    return dict(photo=photo,method='confirmed',kind=kind,point=[.5,.5] if point is None else point)


def test_repeated_marks_do_not_inflate_results_or_leak_photos():
    out = run([event(),event(),event('both','subject')])
    assert len(out['reference_misses'])==1
    check=out['other_photos']['confirmed']
    assert check['photos']==['gain','loss','control']
    assert check['gains']==[['gain','board']] and check['losses']==[['loss','board']]
    assert check['after']['controls']==1 and check['after']['false_control_photos']==0
    assert len(out['needs_review'])==1


def test_unknown_and_contradictory_feedback_stays_pending():
    result=run([event('control'),event('loss'),event(kind='wrong'),event(point=[.9,.9])])
    assert len(result['needs_review'])==4
    assert not result['other_photos'] and not result['reference_misses']


def test_no_recovery_does_not_trigger_method_change():
    result=run([event('both')])
    assert not result['reference_misses'][0]['recovered'] and not result['other_photos']


@pytest.mark.parametrize('point',[[0,2],[0,float('nan')],[True,0],[],['0',0]])
def test_bad_points_rejected(point):
    with pytest.raises(ValueError):
        run([event(point=point)])
