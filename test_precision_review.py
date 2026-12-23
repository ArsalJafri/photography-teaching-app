from precision_review import VIEWS, alternatives


def item(label, x, score=.9):
    return dict(label=label, score=score, box=[x-.1, .1, x+.1, .9])


def scene():
    return {k: [item('person', 1/3)] for k in VIEWS}


def test_switch_recovers_only_different_class():
    data = scene()
    data['half'].insert(0, item('car', .8, .91))
    picks, changed, share = alternatives(data)
    assert changed and share is None
    assert picks['stable']['line'] is None and picks['switch']['line'] == 'left'
    data['half'][0]['label'] = 'person'
    picks, changed, _ = alternatives(data)
    assert not changed and picks['switch']['line'] is None


def test_solo_withholds_only_line_for_qualified_rival():
    data = scene()
    data['mirror'].extend([item('car', .7), item('person', .6, .499)])
    picks, _, share = alternatives(data)
    assert picks['solo']['line'] == 'left' and share == 1
    data['mirror'][2]['score'] = .5
    picks, _, share = alternatives(data)
    assert picks['solo'] == dict(picks['stable'], line=None)
    assert picks['switch'] == picks['stable'] and abs(share-.5) < 1e-6


def test_missing_view_cannot_trigger_rescue():
    data = scene()
    data['jpeg85'] = []
    picks, changed, share = alternatives(data)
    assert not changed and share is None
    assert all(p['label'] is None for p in picks.values())


def test_relative_results_path(tmp_path, monkeypatch):
    import json
    import runpy
    import sys
    import precision_review
    monkeypatch.chdir(tmp_path)
    folder = tmp_path/'results'/'new'
    folder.mkdir(parents=True)
    (folder/'scores.json').write_text('{}')
    monkeypatch.setattr(sys, 'argv', ['precision_review.py', 'results/new'])
    monkeypatch.setattr('cross_view_review.SETS', {})
    runpy.run_path(precision_review.__file__, run_name='__main__')
    assert json.loads((folder/'precision.json').read_text())['fresh']['rows'] == {}
