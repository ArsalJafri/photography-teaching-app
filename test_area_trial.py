from area_trial import evaluate


def test_frozen_split_is_inclusive_and_never_adds_feedback():
    rows = dict(a=dict(share=.7, supported=True, conflict=True),
                b=dict(share=.5, supported=False, conflict=True),
                c=dict(share=1, supported=False, conflict=False),
                d=dict(share=.6, supported=True, conflict=True))
    result = evaluate(rows, .7)
    assert result['calibrated'] == dict(kept=['a'], lost=['d'], prevented=['b'], remaining=['c'])
    assert result['blanket'] == dict(supported=[], unsupported=['c'])
    assert evaluate({}, .7)['calibrated']['kept'] == []
