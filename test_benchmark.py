from PIL import Image
import pytest

from benchmark import sources
from review_scores import frame_test, score, tune


def test_sources_are_distinct_and_credited():
    calibration = sources("tune")
    held = sources("held")
    assert len(calibration) == 20 and len(held) == 30
    assert len({r["source"] for r in calibration + held}) == 50
    for row in calibration + held:
        assert row["artist"] and row["terms"].startswith("https://creativecommons.org/licenses/")
        assert row["license"].startswith("cc-by")
        assert row["source"].startswith("https://commons.wikimedia.org/")


def test_misplaced_box_is_a_miss_and_an_extra():
    example = dict(size=(100, 100), review="left", points=[[33, 51]])
    answer = score(example, [[.6, .4, .7, .6]], .05)
    assert answer["missed"] == answer["extra"] == 1
    assert "agreement" not in answer
    assert not answer["released"]


def test_multiple_and_partial_faces_are_withheld():
    example = dict(size=(100, 100), review="partial", points=[[33, 51]])
    box = [.2, .3, .4, .6]
    result = score(example, [box, box], .05)
    assert result["extra"] == 1 and result["missed"] == 0
    assert "agreement" not in score(example, [box], .05)


def test_tuning_uses_reviewed_placement():
    row = dict(size=(1000, 1000), review="right", points=[[608, 500]])
    assert tune([row])[0] == .06
    row["points"] = [[666, 500]]
    assert tune([row])[0] == .05


@pytest.mark.parametrize("color,exact", [("white", True), ("black", False)])
def test_viewport_overlap(tmp_path, color, exact):
    result = frame_test(Image.new("RGB", (100, 100), color), tmp_path/"test.png")
    assert result["exact"] == exact
    assert result["iou"] == int(exact)
