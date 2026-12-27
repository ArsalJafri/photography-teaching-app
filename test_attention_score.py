import json
import numpy as np

from attention_score import language, peak, votes, summarize


def reply(label,box):
    text = json.dumps(dict(label=label,box_2d=box))
    return dict(choices=[dict(finish_reason='stop',message=dict(content=text))])


def test_peak_normalized_pixel_centers():
    assert peak(np.array([[0,1,0,0],[0,0,0,0]])) == [.375,.25]
    assert peak(np.ones((2,3))) is None


def test_axes_and_no_subject():
    assert language(reply('boat',[100,500,300,900]))['point'] == [.7,.2]
    assert language(reply('none',[0]*4))['point'] is None
    assert language(reply('boat',[100,600,300,500]))['status']=='invalid'


def test_missing_signal_does_not_lower_majority():
    hit = votes({'deepgaze':[.2,.2],'apple':None,'foreground':None,'gemma':None},[0,0,.3,.3])
    assert hit['deepgaze'] and not hit['majority'] and not hit['center']
    hit = votes({'deepgaze':[.2,.2],'apple':None,'foreground':[.21,.2],'gemma':None},[0,0,.3,.3])
    assert hit['majority'] and not hit['unanimous']


def test_partition_excludes_ungraded():
    rows = {'a':dict(supported=True,support=dict(apple=True)),
            'b':dict(supported=False,support=dict(apple=False)), 'c':{}}
    assert summarize(rows,'support')['apple']==dict(kept=['a'],prevented=['b'],remaining=[],lost=[])
