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


def test_preview_preserves_all_source_views(tmp_path,monkeypatch):
    from text_transfer import prepare, views, VIEWS
    from hashlib import sha256
    import json
    from PIL import Image
    monkeypatch.chdir(tmp_path)
    source = tmp_path/'fixtures/identity-02/one.jpg'
    source.parent.mkdir(parents=True)
    Image.new('RGB',(800,600)).save(source)
    (tmp_path/'text_transfer_hashes.json').write_text(json.dumps({'one':sha256(source.read_bytes()).hexdigest()}))
    prepare(tmp_path,{'one':['transfer',[396,297],{},{}]})
    for v,im in views(Image.open(source).convert('RGB')):
        if v in VIEWS:
            saved = Image.open(tmp_path/'one.jpg'/(v+'.png'))
            assert saved.size == im.size and saved.tobytes() == im.tobytes()
