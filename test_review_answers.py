import pytest

from review_answers import compare, parse


def packet(first):
    return 'Review 01\n' + first + ' N'*11


@pytest.mark.parametrize('text', [
    'Review 01 N', 'Review 02' + ' N'*12, 'Review 01' + ' N'*13,
    packet('P1,2,3'), packet('B4,1,2,3'), packet('O0,0,1000,1001'),
    packet('P0,1,1000,1'), packet('N0,0,10,10'), packet('P-1,1,2,3')
])
def test_reject_incomplete_or_invalid_entries(text):
    with pytest.raises(ValueError):
        parse(text)


def test_separate_marks_and_other():
    person = parse(packet('P200,0,460,1000'))[0]
    boat = parse(packet('B200,0,460,1000'))[0]
    other = parse(packet('O200,0,460,1000'))[0]
    assert other['category'] == 'other' and other['line'] == 'left'
    pick = dict(label='person', box=person['subject'], line='left', point=None,
                intersection=None)
    sample = dict(reference=person, stable=pick)
    row = compare(sample, boat, person)
    assert row['supported'] and row['original']['choice'] == 'same subject'
    assert row['repeat']['choice'] == 'different class'
    assert compare(sample, boat, other)['supported'] is False
    assert compare(sample, boat, parse(packet('N'))[0])['supported'] is False
    pick['label'] = 'bicycle'
    assert compare(sample, boat, other)['supported'] is None
    pick['line'] = None
    assert compare(sample, boat, person)['supported'] is None


def test_packet_order_across_batches(tmp_path, monkeypatch):
    import json
    import review_answers as reader
    monkeypatch.chdir(tmp_path)
    keys = [f'{batch}/{i}.jpg' for i in range(6) for batch in ('second', 'first')]
    monkeypatch.setattr(reader, 'packet', lambda rows: keys)
    monkeypatch.setattr(reader, 'SOURCES', dict(first='one', second='two'))
    monkeypatch.setattr(reader, 'SETS', {'first': ('one', None), 'second': ('two', None)})
    monkeypatch.setattr(reader, 'ROOT', tmp_path)
    (tmp_path/'repeat-01.json').write_text('{"rows": {}}')
    labels = {}
    for source in ('one', 'two'):
        scores = {}
        lines = []
        for i in range(6):
            key = source+str(i)
            labels[key] = ['none', [10, 10], None, None]
            lines.append(f'{key}  fixtures/{i}.jpg')
            scores[f'{i}.jpg'] = dict(reference=dict(subject=None, line=None),
                                       stable=dict(line=None))
        (tmp_path/source).write_text(json.dumps(scores))
        (tmp_path/(source+'_validation.sha256')).write_text('\n'.join(lines))
    (tmp_path/'subject_repeat.json').write_text(json.dumps(labels))
    result = reader.review('Review 01 ' + ' '.join(f'P{i},0,400,800' for i in range(12)))
    assert list(result) == keys
    for i, key in enumerate(keys):
        assert result[key]['answer']['subject'][0] == i/1000
