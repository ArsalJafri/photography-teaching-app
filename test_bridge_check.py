from bridge_check import bridges, metrics
from lesson_subjects import VIEWS, reference


def box(label, l=.2, r=.8):
    return dict(label=label, box=[l, .2, r, .8], score=.85)


def sample(boxes, positive=True):
    scene = reference({"span": ["bridge", [5, 5], [2, 2, 8, 8]]} if positive else {}, (10, 10))
    return dict(subjects=scene["subjects"], result=bridges(scene, dict.fromkeys(VIEWS, boxes)))


def test_filter_follows_single_pick():
    row = sample([box("boat"), box("bridge")])
    assert row["result"]["single"]["missed"] == ["span"]
    assert not row["result"]["single"]["evidence"]
    assert row["result"]["single"]["other_labels"][0]["label"] == "boat"
    assert row["result"]["retained"]["found"] == ["span"]


def test_wrong_location_repeats_and_negative_photos():
    rows = dict(red=sample([box("bridge"), box("bridge"), box("bridge", 0, .1)]),
                stone=sample([box("bridge", 0, .1)]),
                cafe=sample([box("bridge"), box("bridge")], False),
                beach=sample([box("boat")], False))
    r = metrics(rows, "result", "retained")
    assert len(r["found"]) == 1
    assert r["missed"] == ["stone"]
    assert r["wrong_location"] == ["red", "stone"]
    assert r["repeats"] == ["red"]
    assert r["controls"] == ["cafe"]
    assert r["clean_controls"] == ["beach"]
