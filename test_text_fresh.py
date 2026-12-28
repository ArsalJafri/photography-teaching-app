from text_fresh import summarize


def test_count_subjects_separately_from_proposals_and_incidental_text():
    row = dict(targets={'a.top':[], 'a.lower':[], 'b.name':[]})
    items = [dict(accepted=ok,region=dict(hit=k,correct=True)) for ok,k in
             [(True,'a.top'),(True,'a.top'),(True,'a.lower'),(True,None),(False,'b.name')]]
    result = summarize(row,items)
    assert result['proposed']==5 and result['accepted']==4
    assert result['lines']==['a.lower','a.top'] and len(result['unassigned'])==1
    assert result['subjects']['a']['located'] and not result['subjects']['b']['located']
