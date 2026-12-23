from intersection_controls import reference, views


def test_equal_size_intersections_and_center():
    label = ['person', [200, 100], [10, 10, 103, 92], [50, 20, 75, 36]]
    group = views(label, (961, 641))
    assert len({tuple(mark[1]) for _, _, mark in group}) == 1
    assert [pos for pos, _, _ in group] == [
        'upper left', 'upper right', 'lower left', 'lower right', 'center']
    for pos, (l, t, r, b), mark in group:
        assert 0 <= l < r <= 961 and 0 <= t < b <= 641
        assert (reference(mark)['intersection'] or 'center') == pos
        assert all(0 <= v <= 1 for v in reference(mark)['subject'])
        assert all(0 <= v <= 1 for v in reference(mark)['detail'])


def test_controls_exclude_whole_group_on_clipping_or_ambiguity():
    assert views(['ambiguous', [200, 100], None, None], (960, 640)) == []
    broad = ['boat', [200, 100], [0, 10, 150, 90], [0, 40, 146, 70]]
    assert views(broad, (960, 640)) == []
