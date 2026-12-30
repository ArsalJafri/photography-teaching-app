import json

import pytest

from subject_readings import RESULTS, ROOT, build, paths_for


def test_missing_or_invalid_guide():
    with pytest.raises(ValueError):
        paths_for({"lines": {}}, {"lines": []}, (30, 40))
    with pytest.raises(ValueError):
        paths_for({"lines": {"edge": [[0, 1], [31, 5]]}}, {"lines": ["edge"]}, (30, 40))


@pytest.mark.skipif(not (RESULTS/"subject-stability-01"/"scores.json").exists(),
                    reason="Local review photographs required")
def test_local_subject_readings(tmp_path):
    out = tmp_path / "study"
    build(out)
    rows = json.loads((out / "measurements.json").read_text())
    assert len(rows) == 8
    for row in rows:
        scene, first, second = row["readings"]
        assert not scene["targets"]
        assert first["targets"].keys().isdisjoint(second["targets"])
        assert set(row["evidence"]["matched"]) <= row["evidence"]["manual"].keys()
        assert row["reviewed"] and not row["released"]
        assert (out / row["image"]).is_file()
        for reading in row["readings"]:
            assert reading["trace"]["paths"]
            assert all(reading[k] for k in ("cue", "title", "watch", "takeaway", "exercise", "numbers"))
    with pytest.raises(FileExistsError):
        build(out)


def test_rower_taps_follow_the_figure_and_its_context():
    scenes = json.loads((ROOT / "subject_readings.json").read_text())
    river = next(scene for scene in scenes if scene["photo"] == "r18.jpg")
    scene, near, far = river["readings"]
    assert scene["lines"] == ["near", "far"]
    assert near["marks"] == ["near rower", "rowing shell"]
    assert far["marks"] == ["far rower", "railway bridge"]
    assert "near" in near["lines"] and "far" not in near["lines"]
    assert "far" in far["lines"] and "near" not in far["lines"]
