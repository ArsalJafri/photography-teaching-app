from text_geometry import additional
from text_trial import METHODS,VIEWS


def test_geometry_needs_all_views_and_yields_no_duplicate_word():
    def empty():
        return {'results':{m:{v:[] for v in VIEWS} for m in METHODS}}
    a,b = empty(),empty()
    rect = dict(box=[.1,.1,.3,.2])
    word = dict(rect,text='SHOP')
    a['results']['rectangles']['gray'] = [rect]
    a['results']['words']['jpeg85'] = [word]
    b['results']['rectangles']['half'] = [rect]
    assert not additional(a,b)
    b['results']['words']['mirror'] = [word]
    assert additional(a,b)==[rect]
    a['results']['words']['gray'] = [word]
    assert not additional(a,b)
