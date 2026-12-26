import pytest

from candidate_retention import METHODS, VIEWS, evaluate, summarize


def item(label, x):
    return dict(label=label, box=[x-.1, .1, x+.1, .9], score=.9)


def fixture():
    data = {k: [item('person', 1/3)] for k in VIEWS}
    data['half'].insert(0, item('car', .8))
    stable = dict(label=None, box=None, line=None, point=None, intersection=None,
                  subject_hit=False)
    ref = dict(category='person', subject=data['gray'][0]['box'], line='left', detail=None)
    return data, dict(stable=stable, reference=ref)


def test_recovered_line_never_becomes_feedback():
    data, sample = fixture()
    row = evaluate(data, sample)
    assert all(v is None for v in row['feedback'].values())
    for method in METHODS:
        assert row['extra'][method]['matched']
        assert set(row['extra'][method]) == {'label', 'box', 'leading_views', 'matched'}
        assert summarize({'p': row})[method]['recovered'] == ['p']


def test_keep_existing_point_and_intersection():
    data, sample = fixture()
    data['half'].pop(0)
    sample['stable'].update(label='person', box=sample['reference']['subject'],
                            line='left', point=[.33, .33], intersection='upper left',
                            subject_hit=True)
    row = evaluate(data, sample)
    assert not row['extra']
    assert row['feedback'] == dict(line='left', point=[.33, .33], intersection='upper left')


def test_separate_control_and_wrong_subject():
    data, sample = fixture()
    sample['reference'].update(subject=None, category=None, line=None)
    control = evaluate(data, sample)
    sample['reference'].update(subject=[.7, .1, .9, .9], category='person')
    wrong = evaluate(data, sample)
    assert control['extra'] == wrong['extra']
    report = summarize({'x': control, 'y': wrong})
    assert report['switch'] == dict(recovered=[], wrong_subject=['y'], on_controls=['x'])


def test_refuse_stale_saved_line():
    data, sample = fixture()
    sample['stable']['line'] = 'right'
    with pytest.raises(ValueError, match='mismatch'):
        evaluate(data, sample)
