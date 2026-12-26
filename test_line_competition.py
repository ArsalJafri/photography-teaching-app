from line_competition import VIEWS, evidence, summarize


def scene():
    return {v: [dict(label='person', score=.95, box=[.23,.1,.43,.9]),
                dict(label='person', score=.7, box=[.7,.3,.8,.7])] for v in VIEWS}


def test_persistent_competitor_and_area():
    data = scene()
    r = evidence(data)
    assert r['conflict'] and abs(r['share']-.8)<1e-8
    data['mirror'][1]['score'] = .49
    assert not evidence(data)['conflict']
    assert evidence(data)['share'] == 1


def test_other_class_and_missing_top():
    data = scene()
    for pool in data.values():
        pool[1]['label'] = 'bike'
    assert not evidence(data)['conflict']
    data['gray'] = []
    assert evidence(data) is None


def test_keep_ties_and_missing_review_separate():
    rows = dict(a=dict(share=.8, conflict=True, supported=True, user=False),
                b=dict(share=.8, conflict=True, supported=False),
                c=dict(share=1, conflict=False, supported=True))
    assert list(summarize(rows)['ranked']) == ['1','3']
    assert summarize(rows,'user')['original'] == dict(supported=[], unsupported=['a'])
