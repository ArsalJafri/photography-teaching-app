from context_transfer import outcomes


def test_transfer_never_restores_withheld_claims():
    def row(retained, supported, larger):
        return dict(retained=retained, supported=supported, any_rival=True,
                    larger=larger, below_split=True)

    result = outcomes([row(False, True, False), row(True, True, False),
                       row(True, False, True)])
    assert result['locked'] == dict(supported=1, unsupported=1)
    assert result['larger'] == dict(supported=1, unsupported=0)
    assert result['any_rival'] == result['below_split'] == dict(supported=0, unsupported=0)
