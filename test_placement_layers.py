from placement_layers import VIEWS, grade, intersection, predict, reference


def fixture(box):
    return {k: [dict(label='boat', box=box, score=.8)] for k in VIEWS}


def test_line_needs_no_detail():
    label = ['boat', [100, 100], [50, 5, 82, 89], [56, 70, 75, 85]]
    result = predict(fixture([.5, .05, .82, .89]), {}, {k: {} for k in VIEWS}, 'stable')
    assert result['point'] is None and result['intersection'] is None
    assert result['line'] == 'right'
    assert grade(result, reference(label))['line_hit']


def test_detail_needs_no_center_line():
    label = ['boat', [100, 100], [20, 5, 80, 90], [60, 60, 70, 70]]
    result = predict(fixture([.2, .05, .8, .9]), {},
                     {k: dict(dense=[.65, .65]) for k in VIEWS}, 'stable')
    assert result['line'] is None and result['intersection'] == 'lower right'
    assert grade(result, reference(label))['intersection_hit']
    assert not grade(result, reference(['ambiguous',[100,100],None,None]))['intersection_hit']


def test_intersection_requires_both_axes_and_agreement():
    assert intersection([.33, .5]) is None
    assert intersection([.5, .67]) is None
    assert intersection([.33, .33]) == 'upper left'
    masks = {k: dict(dense=[.33, .67]) for k in VIEWS}
    masks['half'] = dict(dense=[.33, .74])
    result = predict(fixture([.2, .1, .46, .9]), {}, masks, 'stable')
    assert result['line'] == 'left' and result['intersection'] is None


def test_wrong_subject_cannot_earn_a_line():
    ref = reference(['person', [200, 100], [30,10,104,90], [57,25,75,40]])
    result = predict(fixture([.2, .1, .46, .9]), {}, {k: {} for k in VIEWS}, 'stable')
    assert result['line'] == ref['line'] == 'left'
    assert not grade(result, ref)['line_hit']


def test_face_center_is_not_body_center():
    data = {k: [dict(label='person', box=[.25, .1, .75, .8], score=.9)] for k in VIEWS}
    faces = dict(face=dict(point=[.33, .33]), boxes={
        k: [[.62 if k == 'mirror' else .28, .28, .72 if k == 'mirror' else .38, .38]]
        for k in ('original', 'jpeg85', 'half', 'mirror')})
    result = predict(data, faces, {}, 'prior')
    assert result['line'] is None
    assert result['intersection'] == 'upper left'
