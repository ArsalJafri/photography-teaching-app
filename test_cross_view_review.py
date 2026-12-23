import pytest

from cross_view_review import VIEWS, evaluate, select, summarize


def candidate(label='person', score=.9):
    return dict(label=label, score=score, box=[.2, .1, .46, .9])


def views():
    return {k: [candidate()] for k in VIEWS}


def test_rank_change():
    data = views()
    data['half'].insert(0, candidate('car', .91))
    assert select(data, 'stable')['line'] is None
    assert select(data, 'anchor')['line'] == select(data, 'reciprocal')['line'] == 'left'
    assert data['half'][0]['label'] == 'car'


@pytest.mark.parametrize('key', ['gray', 'half'])
def test_ambiguous_in_either_direction(key):
    data = views()
    data[key].append(candidate(score=.5))
    assert select(data, 'anchor')['line'] == 'left'
    assert select(data, 'reciprocal')['line'] is None


def test_control_and_replay():
    data = views()
    data['mirror'].insert(0, candidate('boat', .95))
    sample = dict(stable=select(data, 'stable'),
                  reference=dict(subject=None, line=None, category=None, detail=None))
    row = evaluate(data, sample)
    totals = summarize({'a': row}, 'anchor')
    assert totals['new_errors'] == totals['control_claims'] == ['a']
    sample['stable']['line'] = 'right'
    with pytest.raises(ValueError, match='mismatch'):
        evaluate(data, sample)


def test_low_score_does_not_rescue():
    data = views()
    data['half'] = [candidate('boat'), candidate(score=.499)]
    assert select(data, 'anchor')['box'] is None
