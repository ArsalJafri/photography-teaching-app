from text_trial import evaluate, VIEWS, score, stable


def test_geometry_can_survive_mirror_even_when_spelling_changes():
    marks = {'x':['main',[100,100],{'sign':[10,20,30,40,'Shop']},{}]}
    raw = {'x':{v:dict(rectangles=[],words=[dict(text='pohS' if v=='mirror' else 'SH OP',
                box=[.7,.2,.9,.4] if v=='mirror' else [.1,.2,.3,.4])]) for v in VIEWS}}
    views = evaluate(raw,marks)['x']['results']['words']
    assert views['stable'][0]['hit']=='sign' and views['stable'][0]['correct']
    assert not views['mirror'][0]['correct']


def test_overwide_box_does_not_identify_two_signs():
    refs={'a':[0,0,.5,1,'A'],'b':[.5,0,1,1,'B']}
    row=score([dict(box=[0,0,1,1])],refs,{})[0]
    assert row['hit'] is None and row['spans']==['a','b']


def test_consistency_requires_all_pairs():
    views={v:[dict(box=[.25,0,.75,1])] for v in VIEWS}
    views['mirror']=[dict(box=[0,0,.5,1])]
    views['half']=[dict(box=[.5,0,1,1])]
    assert stable(views)==[]
