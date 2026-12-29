import pytest

from lesson_subjects import VIEWS, compare, reference

MARKS = {"left": ["person", [20, 25], [10, 10, 30, 40]],
         "right": ["person", [80, 25], [70, 10, 90, 40]]}


def person(x, right):
    return dict(label="person", score=.8, box=[x, .2, right, .8])


def test_rank_swap_preserves_two_people():
    scene = reference(MARKS, (100, 50))
    pair = [person(.1, .3), person(.7, .9)]
    result = compare(scene, {view: pair if i else pair[::-1] for i, view in enumerate(VIEWS)})
    assert not result["single"]["found"]
    assert result["retained"]["found"] == ["left", "right"]
    assert result["retained"]["evidence"][0]["iou"] == pytest.approx(1)


def test_repeats_and_shared_boxes():
    scene = reference(MARKS, (100, 50))
    boxes = [person(.1, .3), person(.1, .3), person(0, 1)]
    result = compare(scene, dict.fromkeys(VIEWS, boxes))["retained"]
    assert result["found"] == ["left"]
    assert result["evidence"][1]["repeat"]
    assert result["evidence"][2]["ambiguous"]


def test_unmarked_scene_and_missing_view():
    scene = reference({}, (100, 50))
    data = dict.fromkeys(VIEWS, [person(.1, .3)])
    result = compare(scene, data)["retained"]
    assert result["found"] == result["missed"] == []
    assert result["evidence"][0]["hit"] is None
    data.pop("half")
    with pytest.raises(KeyError):
        compare(scene, data)


def test_mark_outside_image():
    with pytest.raises(ValueError):
        reference(MARKS, (70, 50))
