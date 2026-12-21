import json
import subprocess
import sys

import pytest
from PIL import Image, ImageCms

from photo_probe import analyze


def check(tmp_path, image, **fields):
    path = tmp_path / "test.data"
    image.save(path, format="PNG", exif=image.info.get("exif", b""))
    return analyze({"id": "test", "path": path.name, **fields}, tmp_path)[0]


def pair(offset=0):
    return {"subject": [offset, 0, offset+1, 1], "background": [offset+1, 0, offset+2, 1]}


@pytest.mark.parametrize("value,expected", [(0, 0), (128, 0.2158605), (255, 1)])
def test_gray(tmp_path, value, expected):
    result = check(tmp_path, Image.new("L", (2, 1), value), regions=pair())
    assert result["tone"]["subject_y"] == pytest.approx(expected, abs=1e-6)
    assert result["tone"]["direction"] == "equal"
    bins = result["histograms"]["full"]
    assert len(bins) == 64 and bins[min(int(expected*64), 63)] == 1


def test_alpha(tmp_path):
    result = check(tmp_path, Image.new("RGBA", (2, 1), (0, 0, 0, 128)), regions=pair())
    assert result["tone"]["subject_y"] == pytest.approx(127/255)


def test_profile(tmp_path):
    image = Image.new("RGB", (2, 1), "red")
    image.info["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    assert check(tmp_path, image, regions=pair())["tone"]["subject_y"] == pytest.approx(.2126)
    image.info["icc_profile"] = b"broken"
    assert check(tmp_path, image)["reason"] == "broken_profile"


@pytest.mark.parametrize("orientation,sign", [(6, 1), (8, -1)])
def test_rotation(tmp_path, orientation, sign):
    image = Image.new("RGB", (1, 2))
    image.putpixel((0, 1), (255, 255, 255))
    image.getexif()[274] = orientation
    image.info["exif"] = image.getexif().tobytes()
    result = check(tmp_path, image, regions=pair())
    assert result["dimensions"] == [2, 1]
    assert result["tone"]["difference"] == sign


def test_simulated_viewport(tmp_path):
    image = Image.new("L", (3, 1), 255)
    image.putpixel((0, 0), 0)
    frame = Image.new("L", (7, 3))
    frame.paste(image, (2, 0))
    original = check(tmp_path, image, regions=pair(), anchor=[1, 0])
    framed = check(tmp_path, frame, regions=pair(2), anchor=[3, 0], crop=[2, 0, 5, 1])
    assert framed["histograms"]["full"] != original["histograms"]["full"]
    assert framed["histograms"]["crop"] == original["histograms"]["full"]
    assert framed["tone"]["difference"] == original["tone"]["difference"] == -1
    assert framed["composition"]["u"] == original["composition"]["u"] == 1/3


@pytest.mark.parametrize("x,lines,distance", [
    (2, ["left"], 0), (4, ["right"], 0), (3, ["left", "right"], 1/6),
    (1, ["left"], 1/6), (5, ["right"], 1/6)])
def test_thirds(tmp_path, x, lines, distance):
    result = check(tmp_path, Image.new("RGB", (6, 2)), anchor=[x, 0])
    assert "tone" not in result
    assert result["composition"]["nearest"] == lines
    assert result["composition"]["distance"] == distance


@pytest.mark.parametrize("subject", [[0,0,0,1], [1,0,2,1], [-1,0,1,1], [0,0,4,1], [True,0,1,1], None])
def test_invalid_patch(tmp_path, subject):
    result = check(tmp_path, Image.new("RGB", (3, 1)), regions={**pair(), "subject": subject}, anchor=[0,0])
    assert result["tone"]["status"] == "invalid"
    assert result["composition"]["status"] == "ok"


def test_missing_and_crop(tmp_path):
    image = Image.new("RGB", (4, 1))
    result = check(tmp_path, image, crop=[1,0,4,1], regions=pair(), anchor=[4,0])
    assert result["tone"]["status"] == result["composition"]["status"] == "invalid"
    absent = {"status": "absent"}
    result = check(tmp_path, image, regions={**pair(), "background": absent}, anchor=absent)
    assert result["tone"]["status"] == result["composition"]["status"] == "uncomparable"
    assert check(tmp_path, image, regions={})["tone"]["status"] == "invalid"


def test_cli(tmp_path):
    image = Image.new("RGB", (12, 10))
    image.save(tmp_path / "photo.bin", format="WEBP", lossless=True)
    image.save(tmp_path / "other.bmp")
    image.save(tmp_path / "animated.png", save_all=True, append_images=[Image.new("RGB", image.size, "red")])
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"variants": [
        {"id": name, "path": name, "anchor": [4,5]}
        for name in ("missing", "other.bmp", "animated.png", "photo.bin")
    ]}))
    out = tmp_path / "out"
    subprocess.run([sys.executable, "-m", "photo_probe", str(manifest), "--out", str(out)], check=True)
    results = json.loads((out / "report.json").read_text())["variants"]
    assert [r["status"] for r in results] == ["error", "invalid", "invalid", "ok"]
    assert "photo.bin" in (out / "comparison.md").read_text()
    assert Image.open(out / results[-1]["preview"]).size == image.size


def test_hdr_png(tmp_path):
    import struct
    import zlib

    path = tmp_path / "hdr.png"
    Image.new("RGB", (2, 2)).save(path)
    png = path.read_bytes()
    payload = b"cICP" + bytes((9, 16, 0, 1))
    chunk = struct.pack(">I", 4) + payload + struct.pack(">I", zlib.crc32(payload))
    path.write_bytes(png[:33] + chunk + png[33:])
    result, preview = analyze({"id": "hdr", "path": path.name}, tmp_path)
    assert result["reason"] == "hdr_input"
    assert preview is None


def test_grayscale_with_rgb_profile(tmp_path):
    image = Image.new("L", (2, 1), 128)
    image.info["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    result = check(tmp_path, image, regions=pair())
    assert result["status"] == "ok"
    assert result["tone"]["subject_y"] == pytest.approx(.2158605, abs=1e-6)
