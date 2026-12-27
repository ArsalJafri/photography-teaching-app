from attention_reciprocal import support


def test_offset_nested_object():
    outer,inner = [0,0,1,1],[.1,.7,.3,.9]
    assert support(outer,inner)==dict(forward=True,reverse=False,mutual=False)
    assert support(inner,outer)==dict(forward=False,reverse=True,mutual=False)


def test_concentric_boxes_are_ambiguous():
    assert support([0,0,1,1],[.4,.4,.6,.6])['mutual']


def test_no_secondary_box():
    assert not any(support([0,0,1,1],None).values())
