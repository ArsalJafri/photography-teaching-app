import pytest
from PIL import Image

from evaluate import frame_proposal, score_faces, model_boxes


def test_frame():
    frame = Image.new("RGB", (10, 30))
    frame.paste("white", (0, 5, 10, 15))
    frame.paste("white", (0, 25, 10, 30))
    assert frame_proposal(frame) == [0, 5, 10, 15]
    assert frame_proposal(Image.new("RGB", (10, 30))) is None


def test_review_gate():
    box = [0.6, .3, .74, .5]
    assert score_faces([box], [300, 200], [[201, 80]], False)["withheld"]
    assert score_faces([box, box], [300, 200], [[201, 80]], True)["withheld"]
    assert score_faces([], [300, 200], [[201, 80]], True)["misses"] == 1
    assert score_faces([box], [300, 200], [], False)["false_detections"] == 1
    result = score_faces([box], [300, 200], [[201, 80]], True)
    assert result["agreement"] and result["error_x"] == 0


def test_model_contract():
    # Content field captured from the local photographer request.
    message = {"content": '```json\n{"faces": [[634, 358, 791, 520]]}\n```'}
    assert model_boxes({"choices":[{"message": message}]}) == [[.634, .358, .791, .52]]
    message["content"] = '{"faces":[[-1,0,100,200]]}'
    with pytest.raises(ValueError):
        model_boxes({"choices":[{"message": message}]})
