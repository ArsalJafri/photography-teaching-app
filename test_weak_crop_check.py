import pytest

from lesson_subjects import VIEWS, reference
from weak_crop_check import crop_bounds, original_box, evaluate


def test_crop_stays_inside_and_preserves_context():
    assert crop_bounds([.8, .8, 1, 1], (100, 200)) == [60, 120, 100, 200]
    assert crop_bounds([0, 0, .8, .9], (100, 200)) == [0, 0, 100, 200]
    assert crop_bounds([.25, .25, .5, .5], (80, 40)) == [10, 5, 50, 25]


def test_crop_projection():
    assert original_box([.25, .25, .75, .75], [60, 120, 100, 200],
                        (100, 200)) == pytest.approx([.7, .7, .9, .9])


def check(label="person", weak=False, off=False, unchanged=False):
    row = reference({"walker": ["person", [31 if off else 40, 40], [30, 30, 50, 50]]}, (100, 100))
    row["size"] = [100, 100]
    item = dict(box=[.3, .3, .5, .5], label="person", evidence={"hit": "walker"})
    data = {v: [dict(box=[.3, .3, .7, .7], label=label, score=.49 if weak and v=="half" else .8)]
            for v in VIEWS}
    return evaluate(row, item, dict(bounds=[20, 20, 60, 60], unchanged=unchanged), data)


def test_recheck_requires_stable_same_label_and_region():
    assert check()["same_mark"] is True
    assert check(label="dog")["status"] == "no match"
    assert check(weak=True)["status"] == "no match"
    assert check(unchanged=True)["status"] == "same frame"


def test_position_agreement_cannot_guarantee_reference_hit():
    assert check(off=True)["status"] == "matched"
    assert check(off=True)["same_mark"] is False


def test_two_crops_from_one_photo_do_not_change_each_others_source(tmp_path, monkeypatch):
    from hashlib import sha256
    import json
    from PIL import Image
    import weak_crop_check as study

    batch = tmp_path / "batch"
    batch.mkdir()
    photo = batch / "photo.png"
    Image.new("RGB", (100, 100), "green").save(photo)
    manifest = dict(images={"photo.png": sha256(photo.read_bytes()).hexdigest()}, prompt="person.")
    (batch / "inputs.json").write_text(json.dumps(manifest))
    source = tmp_path / "checks" / "review.json"
    source.parent.mkdir()
    monkeypatch.setattr(study, "SOURCE", source)
    items = [dict(rank=i, status="unassigned", evidence=dict(hit=None), label="person", box=[x, .3, x+.2, .5])
             for i, x in enumerate([.1, .7], 1)]
    source.write_text(json.dumps([dict(src="../batch/photo.png", batch="batch", photo="photo.png",
                                       size=[100, 100], subjects={}, method="dino", items=items)]))
    out = tmp_path / "deeper" / "reports"
    (out / "dino").mkdir(parents=True)
    (out / "inputs.json").write_text(json.dumps(study.manifest()))
    for key, row, item, spec in study.cases():
        with Image.open(photo) as original:
            original.crop(spec["bounds"]).save(out / (key+".png"))
        (out / "dino" / (key+".json")).write_text(json.dumps(dict.fromkeys(VIEWS, [])))
    study.report(out)
    a, b = json.loads((out / "checks.json").read_text())
    assert (out / a["src"]).resolve() == (out / b["src"]).resolve() == photo
    assert a["items"][0]["crop"]["bounds"] != b["items"][0]["crop"]["bounds"]
    Image.new("RGB", (40, 40), "blue").save(out / (a["key"]+".png"))
    with pytest.raises(ValueError, match="Crop pixels"):
        study.report(out)
