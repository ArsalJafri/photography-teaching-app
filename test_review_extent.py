import pytest

from review_extent import inspect_mark, study


def case(label='person', box=(.2, .1, .5, .9)):
    answer = dict(category='person', subject=[.25, .15, .4, .3], line='left', detail=None)
    pick = dict(label=label, box=box, line='left', point=None, intersection=None)
    return dict(answer=answer, issued='left', supported=False), pick


def test_face_containment_is_evidence_only():
    row, pick = case()
    result = inspect_mark(row, pick, True)
    assert result['match'] == 'face inside person' and result['same_line']
    assert not result['strict_subject'] and not result['original_support']
    assert inspect_mark(row, pick, False)['match'] == 'unresolved'
    assert row['supported'] is False


def test_no_inferred_whole_line():
    row, pick = case()
    row.update(issued=None, supported=None)
    pick['line'] = None
    assert inspect_mark(row, pick, True)['same_line'] is None
    pick.update(label=None, box=None)
    assert inspect_mark(row, pick, True)['match'] == 'no selection'


def test_class_and_extent_limits():
    assert inspect_mark(*case('boat'), True)['match'] == 'unresolved'
    assert inspect_mark(*case(box=(.3, .1, .5, .9)), True)['match'] == 'unresolved'
    with pytest.raises(ValueError):
        study({}, [], [1])
