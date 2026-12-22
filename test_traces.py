from PIL import Image, ImageDraw
import numpy as np
from traces import detect


def opening(cx, closed=False):
    canvas = Image.new("RGB", (320, 240), "gray")
    draw = ImageDraw.Draw(canvas)
    for radius, color in [(85, "black"), (68, "white")]:
        draw.ellipse((cx-radius, 110-radius, cx+radius, 110+radius), fill=color)
    if not closed:
        draw.rectangle((cx-46, 140, cx+46, 210), fill="white")
    draw.rectangle((cx-12, 85, cx+12, 135), fill="black")
    return canvas


def test_trace_moves_with_opening_and_ignores_closed_ring():
    for cx in (120, 205):
        result = detect(opening(cx))
        assert result["kind"] == "arch"
        assert abs(result["radius"] - 68) < 2
        points = np.array(result["path"])
        distance = np.linalg.norm(points - [cx, 110], axis=1)
        assert max(abs(distance - 68)) < 2
        assert points[:, 1].max() < 175
        assert detect(opening(cx, closed=True))["status"] == "withheld"


def test_trace_follows_sloped_lower_layer():
    y, x = np.indices((144, 192))
    edge = 93 + x // 24
    rgb = np.repeat((60 + 100 * (x % 2))[:, :, None], 3, axis=2).astype("uint8")
    rgb[y >= edge] = [50, 145, 80]
    result = detect(Image.fromarray(rgb))
    assert result["kind"] == "layer"
    for u, v in result["path"]:
        assert abs(v - (93 + u // 24)) <= 2
    rgb[:, :50] = 120
    assert detect(Image.fromarray(rgb))["status"] == "withheld"


def test_withhold_on_plain_small_and_graphic_inputs():
    image = Image.new("RGB", (320, 240))
    assert detect(image)["status"] == "withheld"
    ImageDraw.Draw(image).line((0, 180, 320, 165), fill="white", width=4)
    assert detect(image)["status"] == "withheld"
    assert detect(image.resize((64, 48)))["reason"] == "small_frame"


def test_curved_span_tracks_shifted_strip_and_requires_repetition():
    from traces import curved_span

    y, x = np.indices((320, 480))
    for center in (175, 285):
        line = 177 - .001 * (x - center)**2
        gray = np.full(x.shape, 60.)
        gray[(abs(y - line) < 3) & (abs(x - center) < 120)] = 220
        assert curved_span(gray) is None
        gray[(y > line + 5) & (y < line + 23) & (x % 12 < 4)] = 200
        path, changes = curved_span(gray)
        assert changes >= 12
        assert abs(path[:, 0].mean() - center) <= 4
        assert max(abs(path[:, 1] - (177 - .001 * (path[:, 0] - center)**2))) < 3


def test_upper_contour_tracks_slope_and_rejects_broken_edge():
    from traces import upper_contour

    y, x = np.indices((320, 480))
    gray = np.where(y < 40 + x // 10, 210., 90.)
    path = upper_contour(gray)
    assert max(abs(path[:, 1] - (40 + path[:, 0] // 10))) <= 2
    gray[:, 180:210] = 100
    assert upper_contour(gray) is None
