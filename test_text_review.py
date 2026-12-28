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
