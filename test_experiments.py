import numpy as np
import pytest

from controlled_crops import placements
from foreground import measure_mask


@pytest.mark.parametrize("x", [194, 457, 778])
def test_placement_crops(x):
    crops = list(placements(960, x))
    assert len({end-start for _, start, end in crops}) == 1
    for (_, start, end), expected in zip(crops, [1/3, .5, 2/3], strict=True):
        assert 0 <= start < end <= 960
        assert (x-start)/(end-start) == expected


@pytest.mark.parametrize("mask", [[[0, 0]], [[1, 1]], [[1, 2]]])
def test_withhold_unavailable_contrast(mask):
    assert measure_mask(np.array([[.1, .8]]), np.array(mask))["status"] == "uncomparable"


def test_foreground_medians():
    result = measure_mask(np.array([[.2, .8, 1.0]]), np.array([[1, 0, 0]]))
    assert result["difference"] == pytest.approx(-.7)
    assert result["direction"] == "darker"
