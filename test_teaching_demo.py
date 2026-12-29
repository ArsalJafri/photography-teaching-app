import json
from hashlib import sha256

import pytest
from PIL import Image

from teaching_demo import GALLERY, ROOT, build, samples, studies


def test_lesson_catalog():
    entries = [lesson for file in ("composition.json", "studies.json")
               for group in json.loads((ROOT / file).read_text()).values()
               for key, lesson in group.items() if key not in ("crop", "foreground")]
    assert sorted(entry["id"] for entry in entries) == list(range(6, 16))
    for entry in entries:
        assert all(entry[field] for field in ("short", "label", "cue", "title", "watch",
                                              "takeaway", "exercise", "numbers"))


def test_reviewed_regions_use_original_pixels():
    photo = Image.new("RGB", (4, 2), "black")
    photo.paste("white", (0, 0, 2, 2))
    light, dark = samples(photo, {"light": [0, 0, 2, 2], "dark": [2, 0, 4, 2]})
    assert light["luminance"] == pytest.approx(1)
    assert dark["rgb"] == [0, 0, 0]
    with pytest.raises(ValueError, match="Outside photograph"):
        list(samples(photo, {"outside": [-1, 0, 3, 1]}))


local = pytest.mark.skipif(not (GALLERY / "measurements.json").is_file(),
                           reason="Local review photographs required")


@local
def test_reviewed_sources_and_relationships():
    rows = studies()
    assert [r["study"]["id"] for r in rows] == list(range(6, 16))
    assert [r["trace"]["kind"] for r in rows[1:5]] == ["leading", "symmetry", "arch", "layer"]
    assert rows[0]["framing"]["anchor"] == [694, 114]
    assert rows[0]["framing"]["added_width"] == 88
    assert rows[0]["trace"]["kind"] == "layer"
    assert rows[0]["foreground"]["id"] == 10
    skier, snow = rows[5]["space"]["areas"]
    assert skier["rect"][3] < snow["rect"][1]
    floor, wall = rows[6]["tone"]["areas"]
    assert floor["luminance"] > wall["luminance"]
    left, right = rows[6]["study"]["rays"]
    assert left[-1][0] < floor["rect"][0] < floor["rect"][2] < right[-1][0]
    assert rows[7]["image"] == rows[9]["image"]
    assert rows[7]["credit"]["artist"] == "CEphoto, Uwe Aranas"
    sleeve, hillside = rows[7]["color"]["areas"]
    assert sleeve["rgb"][0] > sleeve["rgb"][1]
    assert hillside["rgb"][1] > hillside["rgb"][0]
    high, low = rows[8]["study"]["saturation"]
    assert high > 100 > low > 0


@local
def test_standalone_edition_preserves_reviewed_inputs(tmp_path):
    out = tmp_path / "edition"
    build(out)
    rows = json.loads((out / "measurements.json").read_text())
    assert all(r["reviewed"] and not r["released"] for r in rows)
    assert "/*DATA*/[]" not in (out / "index.html").read_text()
    assert {r["name"]: sha256((out / r["image"]).read_bytes()).hexdigest()[:16]
            for r in rows} == {
        "l44.png": "ef85749537bb3242", "a27.png": "ab93275ba288128b",
        "a30.png": "77771136849640f4", "doorway-crop.png": "d567817a1965d75c",
        "l7.png": "795b6ca22a987586", "l29.png": "bc4ef3e89e9c234e",
        "p20.png": "d3d2f04e5595c7a7",
        "a2.png": "48541f085a20339f", "l0.png": "9ea83d68e5597c7c",
    }
    portrait = rows[9]
    face, hills = portrait["detailStudy"]["areas"]
    with Image.open(out / portrait["image"]) as before, Image.open(out / portrait["comparison"]) as after:
        assert before.size == after.size
        assert before.crop(face["rect"]).tobytes() == after.crop(face["rect"]).tobytes()
        assert before.crop(hills["rect"]).tobytes() != after.crop(hills["rect"]).tobytes()
    with Image.open(out / portrait["image"]) as before, Image.open(out / rows[7]["comparison"]) as olive:
        for area in (face, hills):
            assert before.crop(area["rect"]).tobytes() == olive.crop(area["rect"]).tobytes()
        original, _ = samples(before, rows[7]["study"]["regions"])
        recolored, _ = samples(olive, rows[7]["study"]["regions"])
        assert recolored["rgb"][1] > recolored["rgb"][0]
        assert recolored["luminance"] == pytest.approx(original["luminance"], abs=.002)
    with pytest.raises(FileExistsError):
        build(out)
