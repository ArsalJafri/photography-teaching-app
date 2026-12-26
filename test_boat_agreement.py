from boat_agreement import VIEWS, candidates, evaluate, summary


def views(*boats):
    return {v: [dict(label='boat', box=[x-.1, .3, x+.1, .6], score=.85)
                for x in boats] for v in VIEWS}


def test_shared_competition_veto():
    data = views(.25, .75)
    r = candidates(data, data)
    assert r['shared'] == 2 and r['competing']
    assert r['picks']['both'] and not r['picks']['combined']


def test_ambiguous_assignment_is_not_a_second_boat():
    a, b = views(.3), views(.3)
    a['mirror'] = views(.8, .3, .31)['mirror']
    r = candidates(a, b)
    assert r['shared'] == 2 and not r['competing']
    assert not r['picks']['combined']


def test_recover_only_from_abstention():
    a, b = views(.3), views(.3)
    person = dict(label='person', box=[.2, .3, .4, .6], score=.9)
    a['half'].insert(0, person)
    assert candidates(a, b)['picks']['combined']
    for key in VIEWS:
        if key != 'half':
            a[key].insert(0, person)
    assert not candidates(a, b)['picks']['combined']


def test_grades_do_not_guide_selection():
    a = views(.3)
    control = evaluate(a, a, dict(subject=None, category=None))
    target = evaluate(a, a, dict(subject=a['gray'][0]['box'], category='boat'))
    assert control['picks'] == target['picks']
    assert summary({'a':control,'b':target})['combined'] == dict(hit=['b'], wrong=[],control=['a'])
