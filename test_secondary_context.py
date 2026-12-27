from secondary_context import compare, summarize, VIEWS


def views(*labels):
    return {v: [dict(label=label, box=[.2, .2, .46, .8], score=.9) for label in labels]
            for v in VIEWS}


def test_missing_secondary_is_not_a_veto():
    r = compare(views('car'), views())
    assert r['veto_disagreement'] and not r['require_agreement'] and not r['require_track']


def test_lower_rank_agrees_without_replacing_primary():
    r = compare(views('boat'), views('person', 'boat'))
    assert not r['veto_disagreement'] and not r['require_agreement']
    assert r['require_track'] and r['paths'] == [[2,2,2,2]]
    assert r['primary']['label'] == 'boat'


def test_track_requires_all_views():
    data = views('boat')
    data['mirror'][0]['score'] = .49
    assert not compare(views('boat'), data)['require_track']


def test_outcomes_keep_grades_separate():
    rows = {'correct':dict(compare(views('boat'), views('boat')), supported=True),
            'wrong':dict(compare(views('car'), views('person')), supported=False)}
    for counts in summarize(rows).values():
        assert counts == dict(kept=['correct'], prevented=['wrong'], lost=[], remaining=[])
