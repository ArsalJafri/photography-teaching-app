import pytest

from subjects import assess, decode_model, patch


def test_subject_and_background_must_be_separated():
    target = {"subject": [20, 10, 24, 14], "background": [60, 12, 63, 14]}
    small = [[.1, .1, .3, .3]]
    assert assess(small, target, (100, 100))["status"] == "separated"
    assert assess([[0, 0, 1, 1]], target, (100, 100))["status"] == "includes_background"
    assert assess(small * 2, target, (100, 100))["status"] == "multiple"
    assert assess([], target, (100, 100))["status"] == "absent"


def test_coordinates_and_model_rejection():
    assert patch([0, 0], (960, 640)) == [0, 0, 3, 2]
    assert patch([959, 639], (960, 640)) == [957, 638, 960, 640]
    with pytest.raises(ValueError):
        patch([960, 640], (960, 640))
    message = {"content": '{"subjects":[{"name":"bench","box":[20,0,1002,501]}]}'}
    with pytest.raises(ValueError):
        decode_model({"choices":[{"finish_reason":"stop","message":message}]})


def test_local_subject_response():
    # Captured response content from the local bench fixture.
    content = '```json\n{"subjects": [{"name": "bench", "box": [304, 736, 698, 912]}]}\n```'
    boxes, description = decode_model({"choices": [{"finish_reason": "stop", "message": {"content": content}}]})
    assert description == "bench"
    assert boxes == [[.304, .736, .698, .912]]
