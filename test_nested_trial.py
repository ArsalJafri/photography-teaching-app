from nested_trial import candidate
from line_competition import VIEWS


def scene(ranks, x=.33):
    boat = dict(label='boat',box=[x-.10,.4,x+.10,.6],score=.8)
    person = dict(label='person',box=[.26,.3,.36,.5],score=.75)
    return {v:[boat,person] if r==1 else [person,boat] for v,r in zip(VIEWS,ranks)}


def test_recovers_only_corroborated_majority():
    data = scene([1,1,1,2])
    assert candidate(data,[.23,.4,.43,.6])['line']=='left'
    assert candidate(data,None) is None
    assert candidate(data,[.6,.5,.7,.7]) is None
    assert candidate(scene([1,1,2,2]),[.23,.4,.43,.6]) is None


def test_placement_does_not_choose_identity():
    result = candidate(scene([1,1,1,2],.5),[.4,.4,.6,.6])
    assert result['label']=='boat' and result['line'] is None


def test_missing_view_or_duplicate_path_abstains():
    data = scene([1,1,1,2])
    data['mirror'].append(data['mirror'][1])
    assert candidate(data,[.23,.4,.43,.6]) is None
    data['mirror']=[]
    assert candidate(data,[.23,.4,.43,.6]) is None
