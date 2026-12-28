from text_stress import subjects


def test_subject_count_preserves_neighbors_and_excludes_unassigned_lines():
    row = {'targets':{'one.a':[], 'one.b':[], 'two.a':[], 'three.a':[]}}
    proposals = [dict(hit=k,correct=c) for k,c in [('one.a',False),('one.b',True),
                                                   ('two.a',False),(None,None)]]
    assert subjects(row,proposals)=={
        'one':dict(located=True,exact=True),'two':dict(located=True,exact=False),
        'three':dict(located=False,exact=False)}
