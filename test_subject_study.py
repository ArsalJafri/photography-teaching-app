import numpy as np
from PIL import Image
from subject_study import LINEAR, assess, choose, decide, evaluate, recolor, regions


def test_background_and_ambiguity():
    assert not choose(np.ones((80, 100)))
    assert decide([dict(point=[.2, .3], score=.1), dict(score=.09)])[0] is None
    assert decide([dict(point=[.2, .3], score=.001)])[0] is None


def test_component_edges_do_not_wrap():
    mask = np.zeros((10, 10), bool)
    mask[1, -1] = mask[2, 0] = True
    assert len(list(regions(mask))) == 2


def test_location_and_reflection():
    y = np.zeros((100, 160))
    y[30:70, 20:60] = 1
    for image, x in [(y, .25), (y[:, ::-1], .75)]:
        point, _ = decide(choose(image))
        np.testing.assert_allclose(point, [x, .5], atol=.02)


def test_placement_requires_focus_and_consensus():
    label = ['person', [100, 100], [20, 10, 50, 90], [30, 15, 40, 30]]
    body = assess(label, [.33, .6], [])
    assert body['outcome'] == 'hit' and not body['correct_claim']
    assert assess(label, [.33, .2], [[.4, .2]])['claim'] is None
    assert assess(label, [.33, .2], [[.34, .2]])['correct_claim']


def test_recolor():
    im = Image.new('RGB', (10, 10), (80, 140, 100))
    changed = recolor(im)
    assert changed.tobytes() != im.tobytes()
    def y(image):
        return LINEAR[np.asarray(image)] @ [.2126, .7152, .0722]
    np.testing.assert_allclose(y(im), y(changed), atol=.005)


def test_no_overwrite(tmp_path):
    import pytest
    with pytest.raises(FileExistsError):
        evaluate(tmp_path, {}, tmp_path)
