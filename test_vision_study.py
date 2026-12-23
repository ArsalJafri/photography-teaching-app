import numpy as np
from PIL import Image

from vision_study import box_centers, gray, mask_centers, score


LABEL = ['person', [100, 100], [20, 10, 50, 90], [30, 15, 40, 30]]


def test_mask_centers_use_pixels_and_preserve_instances():
    assert mask_centers(np.zeros((1, 1))) == []
    points = mask_centers(np.array([[1, 1, 0, 0], [0, 0, 0, 3]]))
    assert points == [[.25, .25], [.875, .75]]
    assert score(LABEL, points)['outcome'] == 'withheld'


def test_box_in_mirror_maps_back_to_original():
    points = box_centers([[.6, .1, .7, .3]])
    result = score(LABEL, points, mirrored=True)
    assert result['focal'] and result['correct_claim']
    assert result['claim'] == 'left'
    assert score(LABEL, points)['outcome'] == 'wrong'


def test_gate_and_ambiguous_label():
    assert score(LABEL, [])['point'] is None
    assert score(LABEL, [[.31, .2], [.6, .5]])['point'] is None
    result = score(['ambiguous', [100, 100], None, None], [[.33, .2]])
    assert result['outcome'] == 'ambiguous' and not result['correct_claim']


def test_grayscale_preserves_neutrals_and_removes_chroma():
    image = Image.new('RGB', (2, 1), (100, 100, 100))
    image.putpixel((1, 0), (255, 0, 0))
    result = gray(image)
    assert result.getpixel((0, 0)) == (100, 100, 100)
    assert result.getpixel((1, 0)) == (127, 127, 127)


def test_agreement_requires_corresponding_faces_and_stable_placement():
    from face_consensus import consensus
    boxes = dict(original=[[.28, .1, .40, .3]], mirror=[[.60, .1, .72, .3]])
    assert consensus(boxes)['claim'] == 'left'
    boxes['half'] = [[.32, .1, .46, .3]]
    assert consensus(boxes)['reason'] == 'placement unstable'
    assert consensus(boxes)['claim'] is None
    boxes['half'] = [[.6, .1, .7, .3]]
    assert consensus(boxes)['point'] is None
    boxes['half'] = []
    assert consensus(boxes)['point'] is None


def test_object_gate():
    from face_consensus import object_gate
    face = dict(point=[.34, .2], claim='left')
    person = [.2, .1, .5, .8]
    other = [.6, .1, .9, .8]
    assert object_gate(face, [person]) == face
    for objects in ([], [person, other], [other]):
        result = object_gate(face, objects)
        assert result['claim'] is None and result['point'] is None
