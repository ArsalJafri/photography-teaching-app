from face_placements import crops


def test_equal_width_and_target_positions():
    label = ['face', [200, 150], [20, 15, 110, 145], [50, 20, 75, 65]]
    views = list(crops(label, 961))
    assert len({r-l for _, l, r, _ in views}) == 1
    for (_, l, r, mark), target in zip(views, [1/3, .5, 2/3], strict=True):
        assert 0 <= l < r <= 961
        assert abs((mark[3][0]+mark[3][2])/2 - target*(r-l)) <= .5
        assert mark[3][1::2] == [20, 65]


def test_truncated_focus_rejected():
    assert crops(['face', [200, 150], [0, 0, 40, 100], [0, 10, 30, 40]], 960) == []
