from copy import deepcopy
import pytest

from lesson_subjects import compare, reference
from weak_view_review import VIEWS, audit, candidates


def item(score=.8, x=.3, r=.7, label="person"):
    return dict(label=label, box=[x, .3, r, .7], score=score)


def views(**overrides):
    return {v: overrides.get(v, [item()]) for v in VIEWS}


@pytest.mark.parametrize("weak", VIEWS)
def test_weak_box_including_anchor(weak):
    data = views(**{weak: [item(.49)]})
    snapshot = deepcopy(data)
    candidate, = candidates(data)
    assert candidate["weak"] == weak
    assert candidate["observations"][weak]["score"] == .49
    assert data == snapshot


@pytest.mark.parametrize("data", [
    views(), views(half=[]), views(gray=[item(.5)]),
    views(gray=[item(.45)], half=[item(.4)]),
    views(gray=[item(.49, label="dog")]),
    views(gray=[item(.45, .1, .51)], half=[item(.8, .49, .9)]),
    views(half=[item(.7), item(.49)])
])
def test_exclude_stable_incomplete_or_inconsistent(data):
    assert list(candidates(data)) == []


def test_one_review_per_gray_rank_with_multiple_paths():
    data = views(half=[item(.48), item(.47)])
    result, = candidates(data)
    assert result["ranks"] == [[1, 1, 1, 1], [1, 1, 2, 1]]
    assert result["observations"]["half"]["rank"] == 1


def test_repeat_is_not_a_new_identity():
    scene = reference({"person": ["person", [5, 5], [3, 3, 7, 7]]}, (10, 10))
    data = views(gray=[item(), item(.49)])
    accepted = compare(scene, data)["retained"]
    assert audit(scene, data, accepted)[0]["status"] == "repeat"
    assert accepted["found"] == ["person"]


def test_audit_distinguishes_unmarked_from_additional():
    data = views(half=[item(.46)])
    for marks, status in [({}, "unassigned"),
                          ({"person": ["person", [5, 5], [3, 3, 7, 7]]}, "additional mark")]:
        scene = reference(marks, (10, 10))
        accepted = compare(scene, data)["retained"]
        extra, = audit(scene, data, accepted)
        assert extra["status"] == status
        assert accepted["found"] == []


def test_ambiguous_remains_unassigned_to_either_name():
    scene = reference({"a": ["person", [4, 5], [3, 3, 5, 7]],
                       "b": ["person", [6, 5], [5, 3, 7, 7]]}, (10, 10))
    data = views(half=[item(.4)])
    extra, = audit(scene, data, compare(scene, data)["retained"])
    assert extra["status"] == "ambiguous"
    assert extra["evidence"]["hit"] is None
