from placement_layers import reference
from repeat_review import compare_marks


def mark(box):
    return ['person' if box else 'ambiguous', [100, 100], box, None]


def sample(box):
    ref = reference(mark(box))
    pick = dict(label=ref['category'], box=ref['subject'], line=ref['line'], point=None,
                intersection=None, line_hit=bool(ref['line']))
    return dict(reference=ref, stable=pick)


def test_same_subject_crosses_boundary():
    original = sample([20, 0, 54, 80])
    row = compare_marks(original, mark([20, 0, 56, 80]))
    assert row['choice'] == 'same' and row['original_hit'] and not row['repeat_hit']
    assert original['stable']['line_hit']


def test_alternate_subject_same_line():
    row = compare_marks(sample([20, 0, 46, 25]), mark([20, 60, 46, 90]))
    assert row['choice'] == 'different'
    assert row['original'] == row['repeat'] and not row['repeat_hit']


def test_ambiguous_marks():
    box = [20, 0, 46, 80]
    assert compare_marks(sample(box), mark(None))['choice'] == 'original_only'
    assert compare_marks(sample(None), mark(box))['choice'] == 'repeat_only'
    assert compare_marks(sample(None), mark(None))['choice'] == 'neither'
