import pytest

from lesson_subjects import VIEWS, compare, reference
from subject_stability import describe, summarize

SCENE = reference({"arch": ["bridge", [50, 50], [30, 30, 70, 70]]}, (100, 100))


def proposal(score, left=.3, right=.7):
    return dict(label="bridge", score=score, box=[left, .3, right, .7])


def evidence(**overrides):
    return compare(SCENE, {v: overrides.get(v, [proposal(.7)]) for v in VIEWS})


def detail(**overrides):
    return describe(evidence(**overrides), "arch", SCENE["subjects"]["arch"])


def test_score_loss_preserves_box_and_identity():
    row = dict(subjects=SCENE["subjects"], dino=evidence(), extended=evidence(half=[proposal(.499)]))
    item, = summarize({"test": row})
    assert item["dino"]["reason"] == "retained"
    assert item["extended"]["reason"] == "below cutoff"
    assert item["extended"]["weak"] == ["half"]
    assert item["extended"]["agreement"] == pytest.approx(1)
    assert item["paired_iou"] == dict.fromkeys(VIEWS, 1)


def test_top_label_elsewhere_and_lower_correct_proposal():
    item = detail(gray=[proposal(.88, 0, .1), proposal(.44)])
    assert item["top"]["gray"]["iou"] == 0
    assert item["off_mark"] == ["gray"]
    assert item["path"]["gray"]["score"] == .44
    assert item["reason"] == "below cutoff"


def test_same_point_does_not_guarantee_same_outline():
    item = detail(gray=[proposal(.9, .1, .51)], half=[proposal(.9, .49, .9)])
    assert item["reason"] == "inconsistent boxes"
    assert not item["path"]


def test_missing_and_misplaced_are_separate():
    assert detail(gray=[])["reason"] == "missing label"
    assert detail(gray=[proposal(.8, .8, .9)])["reason"] == "no unique point match"
    assert detail(mirror=[proposal(.50)])["reason"] == "retained"
