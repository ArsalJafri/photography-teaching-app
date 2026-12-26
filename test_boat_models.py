from boat_models import VIEWS, evaluate


def scene():
    box = [.22, .3, .44, .6]
    boat = dict(box=box, label='boat', score=.5)
    ref = dict(subject=box, category='boat', line='left', detail=None)
    return {k: [boat.copy()] for k in VIEWS}, ref


def test_proposal_evidence_is_distinct_from_top_selection():
    data, ref = scene()
    data['jpeg85'].insert(0, dict(box=[.2, .2, .4, .5], label='person', score=.6))
    result = evaluate(data, ref, None)
    assert all(t['whole']['state'] == 'matched' for t in result['views'].values())
    assert result['label'] is None and not result['line_hit']


def test_ambiguous_boat_counts_as_unsupported():
    data, ref = scene()
    marked = evaluate(data, ref, None)
    ref.update(subject=None, category=None, line=None)
    control = evaluate(data, ref, None)
    assert marked['line'] == control['line'] == 'left'
    assert marked['subject_hit'] and marked['line_hit']
    assert not control['subject_hit'] and not control['line_hit']


def test_alternate_hull_cannot_change_subject_grade():
    data, ref = scene()
    hull = ref['subject']
    ref['subject'] = [.22, .01, .44, .4]
    result = evaluate(data, ref, [hull, ref['subject']])
    assert result['views']['gray']['hull']['state'] == 'matched'
    assert result['views']['gray']['whole']['state'] == 'extent'
    assert not result['subject_hit']


def test_second_model_only_on_abstention():
    from boat_models import compare
    data, ref = scene()
    hit = evaluate(data, ref, None)
    empty = evaluate({k: [] for k in VIEWS}, ref, None)
    wrong = dict(hit, label='person', line=None, subject_hit=False, line_hit=False)
    control = dict(hit, subject_hit=False, line_hit=False)
    rows = dict(a=dict(control=False, r18=wrong, dino=hit),
                b=dict(control=False, r18=empty, dino=hit),
                c=dict(control=True, r18=empty, dino=control))
    result = compare(rows)['second']
    assert result == dict(matched=['b'], wrong=['a'], controls=['c'], control_boats=['c'],
                          supported_lines=['b'], unsupported_lines=['c'])
