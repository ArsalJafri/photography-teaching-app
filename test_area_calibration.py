import pytest
from area_calibration import fit, compare


def rows(grades):
    return {str(i):dict(share=i/10, supported=bool(g)) for i,g in enumerate(grades)}


def test_stricter_equal_balanced_accuracy():
    data = rows([0,1,0,1])
    assert fit(data) == .25
    assert compare(data, .25) == dict(kept=['3'], lost=['1'], prevented=['0','2'], remaining=[])


def test_weight_each_grade_equally():
    assert fit(rows([0,1,0,0,0,0,1])) == .55
    with pytest.raises(ValueError):
        fit(rows([1,1]))
