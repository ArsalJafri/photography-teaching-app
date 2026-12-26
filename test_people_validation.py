import json

import people_validation as validation
from line_competition import VIEWS


def test_count_missed_targets_and_controls(tmp_path, monkeypatch):
    labels = {'a': ['person', [300, 200], [70, 0, 130, 200], None],
              'b': ['ambiguous', [300, 200], None, None]}
    manifest = tmp_path/'labels.json'
    manifest.write_text(json.dumps(labels))
    monkeypatch.setattr(validation, 'LABELS', manifest)
    monkeypatch.setattr(validation, 'inputs', lambda: labels)
    path = tmp_path/'r18'
    path.mkdir()
    (path/'a.json').write_text(json.dumps({k: [] for k in VIEWS}))
    rival = [dict(label='person', box=[x-.1,0,x+.1,1], score=.8) for x in (1/3,2/3)]
    (path/'b.json').write_text(json.dumps({k: rival for k in VIEWS}))
    result = validation.score(tmp_path)
    assert result['photos'] == 2 and result['targets'] == 1
    assert result['summary']['original']['unsupported'] == ['b']
    assert result['summary']['filtered']['unsupported'] == []
