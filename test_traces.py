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


def test_sequence_requires_separate_ordered_contours():
    y, x = np.indices((320, 480))
    gray = np.where(y < 40 + x // 10, 210, 60)
    line = 177 - .001 * (x - 240)**2
    gray[(abs(y - line) < 3) & (abs(x - 240) < 120)] = 220
    gray[(y > line + 5) & (y < line + 23) & (x % 12 < 4)] = 200
    rgb = np.repeat(gray[:, :, None], 3, axis=2).astype("uint8")
    rgb[200:240, ::2] = 100
    rgb[240:] = [50, 145, 80]
    result = detect(Image.fromarray(rgb))
    assert result["kind"] == "layer"
    extra = result["contours"]
    assert extra["brightness_changes"] >= 12
    assert max(y for x, y in extra["upper"]) < min(y for x, y in extra["span"])
    assert max(y for x, y in extra["span"]) < min(y for x, y in result["path"])
    rgb[:100] = 60
    assert "contours" not in detect(Image.fromarray(rgb))


def test_opening_is_one_continuous_left_to_right_sweep():
    result = detect(opening(160))
    assert "contours" not in result
    x, y = np.asarray(result["path"]).T
    assert x[0] < 160 < x[-1]
    assert y[0] > 110 and y[-1] > 110
    assert np.max(np.hypot(np.diff(x), np.diff(y))) < 2
    assert np.all(np.diff(np.unwrap(np.arctan2(y - 110, x - 160))) > 0)


def test_stair_edges_need_two_sides_and_a_landing():
    from traces import stair_edges

    arc = np.array([[140., 130.], [190., 45.], [240., 130.]])
    image = Image.new("L", (380, 230), 40)
    draw = ImageDraw.Draw(image)
    draw.rectangle((140, 130, 239, 159), fill=210)
    assert np.array_equal(stair_edges(image, arc, 100), arc)
    draw.polygon([(100, 160), (280, 160), (301, 229), (79, 229)], fill=210)
    path = stair_edges(image, arc, 100)
    assert np.array_equal(path[3:-3], arc)
    assert np.allclose(path[[0, -1]], [[79, 229], [301, 229]], atol=4)
    draw.rectangle((247, 160, 379, 229), fill=40)
    assert np.array_equal(stair_edges(image, arc, 100), arc)


def corridor(center=160, slope=1, stripes=False, missing=False):
    y, x = np.indices((200, 320))
    half = 50 - slope * (199 - y)
    inside = abs(x - center) <= half
    if stripes:
        inside &= abs(x - center) >= half - 6
    if missing:
        inside |= (x >= center) & (half > 0)
    return Image.fromarray(np.where(inside, 205, 40).astype("uint8")).convert("RGB")


def test_recognize_converging_edges_only_with_paired_support():
    from traces import leading_lines
    assert detect(corridor())["kind"] == "leading"
    for control in (corridor(slope=0), corridor(slope=-1), corridor(stripes=True),
                    corridor(missing=True), corridor().rotate(180)):
        assert leading_lines(control) is None


def test_measure_both_edges_off_center_and_after_mirroring():
    from PIL import ImageOps
    from trace_evaluation import compare
    for center in (95, 215):
        photo = corridor(center, .9)
        result = detect(photo)
        for side, path in [(-1, result["path"]), (1, result["contours"]["right"])]:
            assert path[0][1] > path[-1][1]
            for x, y in path:
                assert abs(x - (center + .5 + side * (50 - .9 * (199.5-y)))) < 2
        check = compare(photo, result, "mirror", ImageOps.mirror(photo))
        assert check["max_pixels"] < 2


def mirrored_posts(center, paired=True):
    image = Image.new("RGB", (384, 288), "gray")
    draw = ImageDraw.Draw(image)
    for side in ([-1, 1] if paired else [-1]):
        x = center + side * 96
        draw.rectangle((x-10, 40, x+9, 247), fill="white")
        x = center + side * 48
        draw.rectangle((x-8, 95, x+7, 192), fill="black")
    return image


def test_symmetry_requires_visual_correspondence():
    from traces import symmetry
    assert symmetry(mirrored_posts(192, paired=False)) is None
    assert symmetry(Image.new("RGB", (384, 288), "gray")) is None
    assert symmetry(mirrored_posts(192).rotate(90, expand=True)) is None


def test_symmetry_axis_and_matched_segments_move_together():
    from trace_evaluation import compare
    from PIL import ImageOps
    for center in (168, 212):
        image = mirrored_posts(center)
        result = detect(image)
        assert result["kind"] == "symmetry"
        assert result["path"] == [[center, 0], [center, 288]]
        for side, name in [(-1, "left"), (1, "right")]:
            (x, y), (_, bottom) = result["contours"][name]
            assert abs(abs(x-center-side*96)-10) <= 2
            assert abs(y-40) <= 6 and abs(bottom-248) <= 6
        assert compare(image, result, "mirror", ImageOps.mirror(image))["max_pixels"] <= 2


def test_leading_lines_continue_to_visible_end_and_stop_at_obstruction():
    from traces import leading_lines

    image = corridor()
    full = leading_lines(image)
    assert abs(full["path"][-1][1] - 150) <= 2
    assert full["contours"]["right"][-1][0] > full["path"][-1][0]
    # A short occlusion is followed by the same visible borders.
    draw = ImageDraw.Draw(image)
    draw.line((0, 168, 319, 168), fill="gray")
    assert leading_lines(image)["path"] == full["path"]
    # A closed end must not be extended to an imaginary meeting point.
    draw.rectangle((0, 0, 319, 160), fill="gray")
    cut = leading_lines(image)
    assert abs(cut["path"][-1][1] - 161) <= 2
    assert all(0 <= value <= 1 for value in cut["support"])
