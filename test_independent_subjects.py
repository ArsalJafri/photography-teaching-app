import json

from PIL import Image
import pytest

import independent_subjects as check


def test_paired_outcomes_distinguish_repeats_extras_and_controls():
    def row(found, evidence):
        return {"retained": dict(found=found, evidence=evidence, missed=[])}

    def box(label, hit=None, repeat=False):
        return dict(label=label, hit=hit, repeat=repeat, box=[0, 0, 1, 1])

    old = row(["cat"], [box("cat", "cat")])
    new = row(["door"], [box("door", "door"), box("door", "door", True), box("tower")])
    empty = row([], [])
    photos = {
        "pair": dict(subjects={"cat": {}, "door": {}}, dino=old, extended=old, study=new),
        "landscape": dict(subjects={}, dino=empty, study=empty, extended=row([], [box("person")]))
    }
    scores = check.paired(photos, "retained")
    assert scores["study"]["totals"] == dict(gained=1, lost=1, unassigned=1, repeats=1)
    assert scores["study"]["by_photo"]["pair"]["lost"] == ["cat"]
    assert scores["study"]["boxes"][0]["fraction"] == 1
    assert scores["extended"]["control_predictions"] == ["landscape"]
    assert not scores["study"]["control_predictions"]


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "fixtures" / "local"
    folder.mkdir(parents=True)
    Image.new("RGB", (40, 60)).save(folder / "x.jpg")
    source = "https://commons.wikimedia.org/wiki/File:Example.jpg"
    (folder / "x.credit.json").write_text(json.dumps(dict(source=source)))
    check.MARKS.write_text(json.dumps({"local/x.jpg": {}}))
    (tmp_path / "lesson_subject_marks.json").write_text("{}")
    batch = tmp_path / "results" / "sign-study-03"
    batch.mkdir(parents=True)
    (batch / "index.html").write_text("")
    return batch, source


def test_reject_correction_batch(sample):
    batch, source = sample
    (batch / "index.html").write_text(source)
    with pytest.raises(ValueError, match="Check source"):
        check.inputs()


def test_reject_lesson(sample):
    check.Path("lesson_subject_marks.json").write_text('{"x.png": {}}')
    with pytest.raises(ValueError, match="Check source"):
        check.inputs()


def test_reject_changed_pixels(sample):
    folder, _ = sample
    images, manifest = check.inputs()
    (folder / "inputs.json").write_text(json.dumps(manifest))
    Image.new("RGB", (40, 60), "blue").save(images["x.jpg"])
    with pytest.raises(ValueError, match="inputs changed"):
        check.report(folder)


def test_missing_box_and_weak_box_are_distinct():
    views = {v: [dict(hit="rower", score=.5)] for v in check.VIEWS}
    views["gray"].append(dict(hit="rower", score=.8))
    views["half"] = [dict(hit="boat", score=.9)]
    views["mirror"] = [dict(hit="rower", score=.49)]
    observation = check.missed_views(dict(retained={"missed": ["rower"]}, views=views))["rower"]
    assert observation["absent"] == ["half"]
    assert observation["below"] == ["mirror"]
    assert observation["scores"]["gray"] == .8
    assert observation["scores"]["half"] is None


def test_complete_report_replays_all_prompts(sample, monkeypatch):
    folder, source = sample
    template = check.Path(__file__).with_name("lesson_subject_review.html")
    check.Path("lesson_subject_review.html").write_text(template.read_text())
    photo = check.Path("fixtures/local/x.jpg")
    photo.with_suffix(".credit.json").write_text(json.dumps(dict(
        source=source, Artist="<b>Photographer</b>", LicenseShortName="CC0",
        LicenseUrl="https://creativecommons.org/publicdomain/zero/1.0/")))
    check.MARKS.write_text(json.dumps({"local/x.jpg": {"door": ["door", [20, 30], [8, 12, 32, 48]]}}))
    _, manifest = check.inputs()
    (folder / "inputs.json").write_text(json.dumps(manifest))
    for method in check.PROMPTS:
        boxes = [] if method == "dino" else [dict(label="door", score=.8, box=[.2, .2, .8, .8])]
        (folder / method).mkdir()
        (folder / method / "x.jpg.json").write_text(json.dumps(dict.fromkeys(check.VIEWS, boxes)))
    check.report(folder)
    pairs = json.loads((folder / "paired.json").read_text())
    assert pairs["retained"]["extended"]["totals"]["gained"] == 1
    assert pairs["single"]["study"]["by_photo"]["x.jpg"]["gained"] == ["door"]
    assert json.loads((folder / "scores.json").read_text())["x.jpg"]["credit"]["artist"] == "Photographer"
    assert "__DATA__" not in (folder / "index.html").read_text()


def test_stability_excludes_first_batch_and_omits_short_prompt(sample, monkeypatch):
    folder, source = sample
    monkeypatch.setattr(check, "STABILITY", folder / "stability.json")
    check.STABILITY.write_text(check.MARKS.read_text())
    with pytest.raises(ValueError, match="Check source"):
        check.inputs(True)
    check.MARKS.write_text("{}")
    _, manifest = check.inputs(True)
    assert set(manifest["prompts"]) == {"dino", "extended"}
