import pytest

from boat_extent import VIEWS, axes, geometry, load_parts, measure


def item(box, score=.5, label='boat'):
    return dict(label=label, score=score, box=box)


def test_separate_horizontal_and_vertical_agreement():
    target = [.2, .3, .8, .7]
    hull = [.2, .55, .8, .65]
    assert axes(hull, target) == (True, False)
    assert geometry([item(hull)], target)['state'] == 'extent'
    assert geometry([item(hull)], hull)['state'] == 'matched'


def test_no_combining_boxes_or_promoting_low_scores():
    target = [.2, .3, .8, .7]
    items = [item([.2, .1, .8, .2]), item([.8, .3, .9, .7])]
    g = geometry(items, target)
    assert g['horizontal'] and g['vertical'] and g['state'] == 'extent'
    assert geometry(items + [item(target, .499)], target)['state'] == 'weak'
    assert geometry([], target)['state'] == 'absent'


def test_crew_and_control_do_not_create_boat_evidence():
    box = [.2, .3, .8, .7]
    data = {k: [item(box, .99, 'person')] for k in VIEWS}
    view = measure(data, box, [box, box])['gray']
    assert view['people_in_crew'] == 1 and view['hull']['state'] == 'absent'
    assert measure(data, None, None)['gray'] == dict(boats=0, leader='person')


def test_validate_reference_preview(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.chdir(tmp_path)
    path = tmp_path/'fixtures'/'precision-01'
    path.mkdir(parents=True)
    Image.new('RGB', (700, 526)).save(path/'x.jpg')
    with pytest.raises(ValueError, match='dimensions'):
        load_parts('x.jpg', [[351, 263], None, None])
