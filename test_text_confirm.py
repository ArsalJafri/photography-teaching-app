from text_confirm import confirmed
from text_trial import METHODS, VIEWS


def test_geometry_can_cross_scales_but_transcription_must_be_native():
    def empty():
        return {'results':{m:{v:[] for v in VIEWS} for m in METHODS}}
    a,b = empty(),empty()
    word = dict(text='Été!',box=[0,0,.5,.5])
    words = a['results']['words']
    words['gray'] = [word]
    words['jpeg85'] = [dict(word,text='été')]
    words['half'] = [word]
    assert not confirmed(a,b)
    b['results']['rectangles']['mirror'] = [dict(box=word['box'])]
    assert confirmed(a,b)==[word]
    b['results']['words']['jpeg85'] = [word]
    for wrong in [dict(word,text='ete'),dict(word,box=[.6,.6,1,1])]:
        words['jpeg85'] = [wrong]
        assert not confirmed(a,b)
