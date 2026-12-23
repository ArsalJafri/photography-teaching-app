import pytest

from placement_margin import compare_claims, margin
from subject_study import third


@pytest.mark.parametrize('side,x', [('left', 1/3), ('right', 2/3)])
def test_margin_sign_and_distance(side, x):
    for offset in [-.05, -.03, 0, .03, .05]:
        p = x + offset
        value = margin([p-.1, 0, p+.1, 1], side)
        assert (value >= 0) == (third(p) == side)
        assert value == pytest.approx(.04 - abs(offset))


def test_common_counts_preserve_ties_and_error_causes():
    rows = {
        'a': dict(share=1, margin=.01, matched=True, supported=True),
        'b': dict(share=1, margin=.03, matched=True, supported=False),
        'c': dict(share=.7, margin=.02, matched=False, supported=False),
    }
    result = compare_claims(rows)
    assert list(result) == [2, 3]
    assert result[2]['margin']['lost'] == ['a']
    assert result[2]['margin']['subject_errors'] == ['c']
    assert result[2]['share']['placement_errors'] == ['b']
