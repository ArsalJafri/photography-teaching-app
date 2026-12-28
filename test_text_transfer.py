from text_transfer import paired


def test_reading_uses_geometry_not_reference_transcription():
    box = [0,0,1,1]
    detection = dict(box=box, hit='a')
    words = [dict(box=box,text='something else')]
    row = dict(targets={'a':[*box,'shop']},
               results=dict(rectangles=dict(stable=[detection]),words=dict(gray=words)))
    assert paired(row)[0]['correct'] is False
    words.append(dict(box=box,text='shop'))
    assert paired(row)[0]['text'] is None
    words.clear()
    assert paired(row)[0]['readers']==0
