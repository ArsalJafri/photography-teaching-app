from text_distant import locations


def test_distinct_subjects_do_not_require_a_transcript():
    row = dict(targets={'sign.top':[], 'sign.bottom':[], 'plate.top':[]})
    ps = [dict(hit=k,correct=None) for k in ('sign.top','sign.bottom',None)]
    assert locations(row,ps)==['sign']
    assert locations(row,[])==[]
