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
