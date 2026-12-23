import json

from competition_validation import report
from placement_layers import VIEWS


def test_unselected_positives_still_count_as_missed(tmp_path):
    folder = tmp_path / 'raw'
    folder.mkdir()
    scores = {}
    for name, truth, claim in [('one', 'left', 'left'), ('two', None, 'left'),
                               ('three', 'right', None)]:
        scores[name] = dict(reference=dict(line=truth),
                            stable=dict(line=claim, line_hit=claim == truth))
        proposal = dict(label='person', score=.9, box=[.2,.1,.4,.9])
        (folder / (name+'.json')).write_text(json.dumps({k:[proposal] for k in VIEWS}))
    (tmp_path/'scores.json').write_text(json.dumps(scores))
    summary = report(tmp_path)
    assert summary['positives'] == 2
    assert list(summary['comparisons']) == [2]
    for counts in summary['comparisons'][2].values():
        assert counts['hits'] == counts['withheld'] == counts['unsupported'] == counts['missed'] == 1


def test_empty_ranking_has_no_accuracy(tmp_path):
    (tmp_path/'scores.json').write_text(json.dumps({
        'one':dict(reference=dict(line='left'),stable=dict(line=None))}))
    result = report(tmp_path)
    assert result['positives'] == 1
    assert not result['comparisons']
