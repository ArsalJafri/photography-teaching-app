from paired_feedback import VIEWS, audit, multiple
from boat_agreement import candidates


def example():
    return {k: [dict(label='boat', score=.9, box=[x-.08,.2,x+.08,.6])
                for x in (1/3, 2/3)] for k in VIEWS}


def test_rival_must_persist():
    data = example()
    assert multiple(data)
    data['half'].pop()
    assert not multiple(data)


def test_recovery_cannot_create_a_line():
    data = example()
    for v in data.values():
        v.pop()
    other = example()
    other['mirror'].reverse()
    row = candidates(other, data)
    assert row['picks']['combined']
    assert audit(other, {}, row) is None
