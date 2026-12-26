from candidate_ranks import VIEWS, choices, diagnose, tracks


def item(x, score=.9):
    return dict(label='person', box=[x-.1, .1, x+.1, .9], score=score)


def test_second_gray_pick_can_win_without_using_reference():
    data = {k: [item(.7), item(.2)] for k in VIEWS}
    data['gray'].reverse()
    a = diagnose(data, dict(category='person', subject=item(.7)['box']))
    b = diagnose(data, dict(category=None, subject=None))
    assert a['paths'] == 2 and a['coherent_target']
    assert a['picks']['rank_sum']['ranks'] == b['picks']['rank_sum']['ranks'] == [2, 1, 1, 1]
    assert a['picks']['rank_sum']['matched'] and not b['picks']['rank_sum']['matched']
    assert 'unique' not in a['picks']


def test_equal_cost_abstains():
    data = {k: [item(.7), item(.2)] for k in VIEWS}
    for k in VIEWS[:2]:
        data[k].reverse()
    assert len(tracks(data)) == 2
    assert choices(tracks(data)) == {}


def test_pairwise_consistency_and_score_floor():
    data = {k: [item(.5)] for k in VIEWS}
    data['jpeg85'] = [item(.43)]
    data['half'] = [item(.57), item(.5, .499)]
    assert not tracks(data)
    data['half'][1]['score'] = .5
    assert choices(tracks(data))['unique']['ranks'] == [1, 1, 2, 1]
