from semantic_scores import VIEWS, category, evaluate, totals
from semantic_study import infer
from PIL import Image
import json


def prop(name, score=.9, box=(.2, .2, .5, .8)):
    return dict(label=name, score=score, box=box)


def views(*items):
    return {k: list(items) for k in VIEWS}


NO_FACE = dict(point=None, claim=None)
FACE = dict(point=[.33, .25], claim='left')
PERSON = ['person', [100, 100], [21, 20, 49, 80], [30, 21, 37, 29]]


def test_face_can_beat_center_and_reject_a_rival():
    outputs = evaluate(views(prop('person')), FACE, .5, PERSON)
    assert not outputs['top']['focal']
    assert outputs['combined']['correct_claim']
    competing = views(prop('person'), prop('person', .8, (.7, .3, .8, .6)))
    scored = evaluate(competing, FACE, .5, PERSON)
    assert scored['single']['point'] is None
    assert scored['combined']['point'] is None
    assert evaluate(views(prop('person', box=(.6,.1,.8,.7))), FACE, .5)['combined']['point'] is None


def test_combined_withholds_unstable_placement():
    face = dict(point=[.33, .25], claim=None)
    row = evaluate(views(prop('person')), face, .5, PERSON)['combined']
    assert row['focal'] and not row['correct_claim'] and row['claim'] is None
    data = views(prop('boat'))
    data['half'] = [prop('boat', box=(.25, .2, .55, .8))]
    result = evaluate(data, NO_FACE, .5)['combined']
    assert result['point'] and result['claim'] is None
    data['half'] = [prop('boat', box=(.6, .2, .9, .8))]
    assert evaluate(data, NO_FACE, .5)['combined']['point'] is None


def test_one_weak_view_prevents_boat_selection():
    data = views(prop('boat'))
    data['jpeg85'] = [prop('boat', .4)]
    assert evaluate(data, NO_FACE, .5)['combined']['point'] is None
    assert evaluate(data, NO_FACE, .35)['combined']['label'] == 'boat'


def test_category_coverage_is_not_focal_accuracy():
    label = ['boat', [100,100], [20,20,50,80], [30,65,37,75]]
    rows = evaluate(views(prop('boat')), NO_FACE, .5, label)
    assert all(rows['coverage'].values())
    assert totals([rows['combined']]) == [1, 1, 0, 0, 0, 1]
    assert not any(evaluate(views(prop('person')), NO_FACE, .5, label)['coverage'].values())
    assert category('fishing hut') == 'hut'
    assert category('guitarist') == 'person'


def test_ambiguous_and_empty_are_not_hits():
    for name in ['none', 'ambiguous']:
        label = [name, [100,100], None, None]
        rows = evaluate(views(prop('boat')), NO_FACE, .5, label)
        assert 'coverage' not in rows
        assert totals([rows['combined']]) == [1, 0, 0, int(name == 'ambiguous'), 0, 1]


def test_inference_clips_and_undoes_mirror(tmp_path):
    path = tmp_path / 'a.png'
    Image.new('RGB', (100, 100)).save(path)
    out = tmp_path / 'results'
    infer(lambda im: [prop('boat', box=(.25, -.1, .5, 1.1))], {'a': path}, out)
    data = json.loads((out/'a.json').read_text())
    assert data['gray'][0]['box'] == [.25, 0., .5, 1.]
    assert data['mirror'][0]['box'] == [.5, 0., .75, 1.]


def test_vessel_points_and_background():
    import numpy as np
    from vessel_study import mask_points
    mask = np.zeros((10, 10), dtype=int)
    box = [.1, .2, .7, .8]
    assert not mask_points(mask, box)
    mask[0:8, 5] = 1
    mask[8, 1:9] = 1
    points = mask_points(mask, box)
    np.testing.assert_allclose(points['dense'], [.4, .71])
    assert points['centroid'][1] < points['dense'][1]
    mask[0, 0] = 2
    assert not mask_points(mask, box)


def test_fixed_detail_prompt_abstains_with_rivals():
    from semantic_parts import pick
    assert pick([], .5) is None
    assert pick([prop('boat hull'), prop('human face')], .5) is None
    assert pick([prop('human face')], .5) == [.35, .5]
