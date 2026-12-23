from review_comparison import frame, outcome, summary


def test_no_claim_is_never_a_line_match():
    rows = [dict(issued=issued, supported=hit, answer=dict(line=line))
            for issued, hit, line in [(None, None, None), (None, None, 'right'),
                                      ('left', True, 'left'), ('right', False, 'right'),
                                      ('left', False, 'right'), ('right', False, None)]]
    assert summary(rows).startswith('4 line claims in 6 selected photos. 2 matched your line. 1 passed')
    assert [outcome(r) for r in rows] == [
        'No claim', 'No claim', 'Supported', 'Same line, box or class differs',
        'Different line', 'Outside both bands']


def test_missing_layer_does_not_shift_colors():
    markup = frame('', [None, [.25, 0, .75, 1]])
    assert '<rect class="c1" x="250.0" y="0" width="500.0" height="1000"' in markup
    assert 'class="c0"' not in markup
