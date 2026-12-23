from competition_review import compare, evidence


def test_area_uses_largest_same_class_above_cutoff():
    def obj(label, score, w):
        return dict(label=label, score=score, box=[0,0,w,1])
    values = evidence([obj('person', .9, .5), obj('car', .85, 1),
                       obj('person', .7, .125), obj('person', .5, .25),
                       obj('person', .49, 1)])
    assert values['share'] == 2/3
    assert round(values['gap'], 3) == .2


def test_equal_coverage_never_splits_ties():
    rows = {'a':dict(confidence=.9,gap=.8,share=1,supported=False),
            'b':dict(confidence=.8,gap=.7,share=1,supported=True),
            'c':dict(confidence=.7,gap=.6,share=.5,supported=True)}
    assert list(compare(rows)) == [2,3]
    assert compare(rows)[2]['share']['hits'] == 1
