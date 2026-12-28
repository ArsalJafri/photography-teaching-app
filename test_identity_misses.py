from identity_misses import evidence, paths, VIEWS


def test_broad_boxes_cover_two_signs_but_partial_overlap_is_not_a_mark_hit():
    scene = dict(target='sign', subjects={
        'a':dict(label='sign', point=[.2,.5], box=[.1,.4,.3,.6]),
        'b':dict(label='sign', point=[.8,.5], box=[.7,.4,.9,.6])})
    boxes = [dict(label='car', score=.8, box=[0,0,.1,.1]),
             dict(label='truck', score=.3, box=[0,0,1,1]),
             dict(label='sign', score=.2, box=[.1,.4,.15,.6])]
    views = evidence(scene, {v:boxes for v in VIEWS})
    broad, partial = views['gray']['proposals']
    assert broad['covers'] == ['a','b']
    assert partial['covers'] == [] and partial['iou']['a'] > 0
    assert paths(views,'a')[0]['ranks'] == [2]*4
    assert paths(views,'b')[0]['label'] == 'truck'


def test_correct_name_and_point_do_not_ensure_consistent_geometry():
    scene = dict(target='bicycle', subjects={
        'bike':dict(label='bicycle', point=[.5,.5], box=[0,0,1,1])})
    data = {v:[dict(label='bicycle',score=.25,box=[0,0,1,1])] for v in VIEWS}
    assert paths(evidence(scene,data),'bike')[0]['minimum_score'] == .25
    data['mirror'][0]['box'] = [.48,.48,.52,.9]
    data['half'][0]['box'] = [0,0,.51,.51]
    assert not paths(evidence(scene,data),'bike')


def test_review_shows_shared_path_only_once():
    from identity_miss_review import page
    target = dict(label='sign',point=[.5,.5],box=[.4,.4,.6,.6])
    scene = dict(target='sign',subjects={'a':target,'b':target})
    data = {v:[dict(label='truck',score=.22,box=[0,0,1,1])] for v in VIEWS}
    views = evidence(scene,data)
    row = dict(scene=scene,views=views,retained=[],paths={k:paths(views,k) for k in ('a','b')})
    html = page({'main/example.jpg':row})
    assert html.count('<span class="weak"') == 4
    assert html.count('<span class="target"') == 2
