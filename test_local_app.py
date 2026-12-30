import base64
from http.client import HTTPConnection
import io
import json
from threading import Thread

import pytest
from PIL import Image

import local_app
from local_app import InvalidImage, analyze_photo, server


def encode(image, fmt="PNG", **options):
    out = io.BytesIO()
    image.save(out, fmt, **options)
    return out.getvalue()


def preview(row):
    data = base64.b64decode(row["image"].split(",", 1)[1])
    return Image.open(io.BytesIO(data))


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_native_comparison_without_review_metadata(fmt):
    image = Image.new("RGB", (300, 180), (20, 110, 30))
    image.paste((190, 30, 25), (180, 68, 220, 106))
    row = analyze_photo(encode(image, fmt))
    assert row["dimensions"] == [300, 180] and preview(row).size == image.size
    assert not row["released"] and not row["reviewed"]
    assert row["framing"]["status"] == row["color"]["status"] == row["tone"]["status"] == "candidate"
    assert row["color"]["areas"][0]["rect"][0] >= 180
    assert "study" not in row and "readings" not in row
    json.dumps(row, allow_nan=False)


def test_upright_frame_and_no_exif_in_result():
    image = Image.new("RGB", (300, 150), "white")
    image.paste("black", (0, 0, 120, 150))
    exif = Image.Exif()
    exif[274] = 6
    exif[270] = "Private description"
    row = analyze_photo(encode(image, "JPEG", exif=exif), [10, 0, 140, 110])
    assert row["source_size"] == [150, 300]
    assert row["dimensions"] == [130, 110]
    assert preview(row).getpixel((60, 50)) == (0, 0, 0)
    assert not preview(row).getexif()
    assert all(row[k]["status"] == "withheld" for k in ("color", "framing", "tone", "trace"))


def test_alpha_composited_and_invalid_files_rejected():
    row = analyze_photo(encode(Image.new("RGBA", (120, 120), (0, 0, 0, 0))))
    assert preview(row).getpixel((0, 0)) == (255, 255, 255)
    for data in (b"", b"bad", encode(Image.new("RGB", (100, 100)), "GIF"),
                 encode(Image.new("RGB", (95, 120)))):
        with pytest.raises(InvalidImage):
            analyze_photo(data)


def test_limits_and_frame_validation(monkeypatch):
    data = encode(Image.new("RGB", (100, 120)))
    for box in ([10, 10, 1, 100], [0, 0, 101, 100], [0, 0, 100], [False, 0, 100, 100], "1234"):
        with pytest.raises(InvalidImage):
            analyze_photo(data, box)
    monkeypatch.setattr(local_app, "MAX_PIXELS", 11999)
    with pytest.raises(InvalidImage, match="megapixels"):
        analyze_photo(data)
    monkeypatch.setattr(local_app, "MAX_BYTES", len(data)-1)
    with pytest.raises(InvalidImage, match="MiB"):
        analyze_photo(data)


def test_local_routes_and_privacy(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with server(0) as httpd:
        thread = Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        port = httpd.server_port
        headers = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/octet-stream"}
        data = encode(Image.new("RGB", (100, 120)))

        def request(path, body=None, **overrides):
            conn = HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET" if body is None else "POST", path, body, {**headers, **overrides})
            response = conn.getresponse()
            assert response.getheader("Cache-Control") == "no-store"
            content = response.read()
            conn.close()
            return response.status, content

        try:
            status, page = request("/")
            assert status == 200 and b"Choose a photo" in page and b"<!--UPLOAD-->" not in page
            assert request("/local_app.py")[0] == request("/subjects/../README.md")[0] == 404
            assert request("/", Host="example.invalid")[0] == 403
            assert request("/study", data, Origin="null")[0] == 403
            assert request("/study", data, **{"X-Frame": "bad"})[0] == 400
            assert request("/study", b"bad")[0] == 422
            with local_app.BUSY:
                assert request("/study", data)[0] == 409
            status, body = request("/study", data, **{"X-Frame": "[0,0,100,100]"})
            assert status == 200 and json.loads(body)["dimensions"] == [100, 100]
            assert not list(tmp_path.iterdir())
        finally:
            httpd.shutdown()
            thread.join()
