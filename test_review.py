import pytest

from review import measure


def test_impression_and_geometry_are_independent():
    photo = dict(id="example", width=600, height=400)
    answer = dict(choice="single", anchor=[200, 120], impression="right")
    result = measure([photo], {"example": answer})[0]
    assert result["impression"] == "right"
    assert result["measurement"]["nearest"] == ["left"]
    assert result["measurement"]["distance"] == 0


def test_unsure_has_no_measurement():
    assert measure([{"id": "x"}], {"x": {"choice": "unsure"}}) == [{"id": "x", "choice": "unsure"}]


@pytest.mark.parametrize("answers", [{}, {"x": {"choice": "single", "anchor": [600, 1]}}])
def test_missing_or_invalid_answer(answers):
    with pytest.raises(ValueError):
        measure([dict(id="x", width=600, height=400)], answers)
