from text_review import VIEWS, card, photo


def test_crops_show_every_vote_and_escape_text():
    row = dict(region=dict(text='<item>'),answers={v:'other' for v in VIEWS},accepted=False)
    html = card('example','key',row)
    assert 'Held' in html and '&lt;item&gt;' in html
    assert all(f'key-{v}.png' in html for v in VIEWS)


def test_review_keeps_misses_and_incidental_lines_separate():
    box = [0,0,.5,.5]
    row = dict(targets={'ref':box+['Marked text']},native=[],
               confirmed=[dict(box=box,text='Outside',hit=None)])
    html = photo('sample',row)
    assert '<td>Marked text</td><td>—</td><td>—</td>' in html
    assert 'title="Outside"' in html


def test_geometry_is_never_displayed_as_an_ocr_reading():
    row = dict(region=dict(hit='left'),answers={v:'sign' for v in VIEWS},accepted=True)
    html = card('example','region',row)
    assert 'Location only · left' in html and 'Manual' not in html


def test_subject_table_keeps_locations_separate_from_exact_text():
    from text_stress_review import subject_table
    row = {m:{'oval':dict(located=l,exact=e)} for m,l,e in [
        ('native',True,True),('confirmed',True,False),('context',False,False)]}
    html = subject_table({'shop':row})
    assert html.count('shop · oval')==1
    assert '<strong>Exact</strong>' in html and '<em>Located</em>' in html and '<td>—</td>' in html
