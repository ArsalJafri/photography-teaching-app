import numpy as np
from PIL import Image

from lessons import analyze
from photo_probe import LINEAR


def examine(pixels):
    return analyze(Image.fromarray(pixels), LINEAR[pixels] @ [.2126, .7152, .0722])


def test_accent_without_marks():
    pixels = np.full((180, 300, 3), [20, 110, 30], dtype=np.uint8)
    pixels[68:106, 180:220] = [190, 30, 25]
    color = examine(pixels)["color"]
    assert color["status"] == "candidate"
    red, green = color["areas"]
    assert red["rgb"] == [190, 30, 25]
    assert green["rgb"] == [20, 110, 30]
    assert red["rect"][0] >= 180 and red["rect"][2] <= 220


def test_tone_and_no_unsubstantiated_color():
    pixels = np.zeros((120, 150, 3), dtype=np.uint8)
    pixels[:, 75:] = 255
    result = examine(pixels)
    assert result["tone"]["difference"] == 1
    assert result["color"]["status"] == "withheld"


def test_uniform_and_single_pixel_do_not_create_lessons():
    pixels = np.full((120, 120, 3), 128, dtype=np.uint8)
    for value in (128, 255):
        pixels[22, 40] = value
        assert all(item["status"] == "withheld" for item in examine(pixels).values())


def test_color_is_withheld_for_unstable_patterns():
    pixels = np.full((160, 240, 3), [35, 120, 30], dtype=np.uint8)
    pixels[:, ::2] = [210, 24, 10]
    assert examine(pixels)["color"]["status"] == "withheld"


def test_yellow_field_is_not_a_red_accent():
    pixels = np.full((180, 300, 3), [35, 55, 20], dtype=np.uint8)
    pixels[:, :150] = [144, 130, 56]
    assert examine(pixels)["color"]["status"] == "withheld"


def test_gray_and_white_do_not_count_as_red():
    pixels = np.full((180, 300, 3), [35, 55, 20], dtype=np.uint8)
    pixels[:, :150] = [249, 248, 243]
    assert examine(pixels)["color"]["status"] == "withheld"


def test_fractional_grid_stays_aligned_across_panorama():
    from lessons import grid

    full, _, _ = grid((960, 243))
    half, _, _ = grid((480, 122))
    shared = min(len(full), len(half))
    assert np.max(np.abs(full[:shared] / 960 - half[:shared] / 480)) < .01


def test_selection_and_measurement_are_independent():
    from lesson_stability import corresponding, transferred

    areas = [{"rect": [0, 0, 8, 8]}, {"rect": [8, 0, 16, 8]}]
    first = dict(status="candidate", areas=areas)
    y = np.zeros((4, 8))
    y[:, :4] = 1
    assert transferred("tone", first, None, y, (2, 2))
    assert not corresponding(first, {"status": "withheld"}, (2, 2))
    assert not transferred("tone", first, None, 1-y, (2, 2))


def test_framing_demo_preserves_scale_on_both_sides():
    from lessons import framing_demo

    for x, third in [(250, "left"), (740, "right")]:
        red = dict(status="candidate", areas=[dict(rect=[x-5, 80, x+5, 90])])
        demo = framing_demo((1000, 250), red)
        first, last = demo["positions"]
        assert first["u"] == .5
        assert last["distance"] == 0 and last["nearest"] == [third]
        assert len({(r-l, b-t) for l,t,r,b in demo["crops"]}) == 1
        for l,t,r,b in demo["crops"]:
            assert 0 <= l < x < r <= 1000 and 0 <= t < b <= 250


def test_framing_needs_room_and_an_anchor():
    from lessons import framing_demo

    assert framing_demo((100, 100), {"status":"withheld"})["status"] == "withheld"
    edge = dict(status="candidate", areas=[dict(rect=[0, 20, 12, 32])])
    assert framing_demo((100, 100), edge)["status"] == "withheld"


def test_repeated_red_must_cross_the_centered_crop_boundary():
    from lessons import crossing_accent

    image = Image.new("RGB", (200, 80), "gray")
    demo = {"crops": [[40, 0, 160, 80], [20, 0, 140, 80]]}
    image.paste("red", (40, 35, 48, 40))
    assert crossing_accent(image, demo) == {}
    image.paste("red", (32, 35, 40, 40))
    assert crossing_accent(image, demo)["crossing"] == [38, 35, 42, 40]


def test_color_replay_reports_a_moved_patch_separately_from_transfer():
    from lesson_stability import color_replay

    pixels = np.full((180, 300, 3), [20, 110, 30], dtype=np.uint8)
    pixels[70:80, 180:190] = [190, 30, 25]
    first = examine(pixels)["color"]
    pixels[70:80, 150:160] = [0, 255, 0]
    replay = color_replay(first, (300, 180), Image.fromarray(pixels))
    assert replay["transferred"] and not replay["both_overlap"]
    assert replay["overlap"] == {"red": True, "green": False}
    assert replay["same_cells"]["score"] < replay["selected"]["score"]
    assert replay["selected"]["minimum_shifted"] == replay["proposal"]["minimum_shifted_color_scores"]


def test_color_replay_withholds_missing_pair():
    from lesson_stability import color_replay

    pixels = np.full((180, 300, 3), [20, 110, 30], dtype=np.uint8)
    pixels[68:106, 180:220] = [190, 30, 25]
    first = examine(pixels)["color"]
    replay = color_replay(first, (300, 180), Image.new("RGB", (150, 90), "gray"))
    assert not replay["transferred"] and not replay["both_overlap"]
    assert replay["same_cells"]["score"] == 0
    assert replay["proposal"]["status"] == "withheld"
    assert "selected" not in replay
