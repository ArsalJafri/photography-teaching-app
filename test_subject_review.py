import numpy as np

from subject_review import coverage, shifted_differences


def test_coverage_separates_broad_predictions_from_exclusions():
    cases = [
        dict(choice=choice, test=dict(status=status))
        for choice, status in [
            ("single", "subject_only"), ("single", "includes_background"),
            ("single", "separated"), ("none", "unreviewed"), ("multiple", "multiple")
        ]
    ]
    assert coverage(cases, "test") == dict(covered=3, separated=1, none=1, multiple=0)


def test_shifted_patches_exclude_overlap_and_outside_pixels():
    y = np.array([[0., .1, .8, 1.]])
    result = shifted_differences(y, [0, 0, 1, 1], [3, 0, 4, 1])
    assert len(result) == 4 and min(result) == -1 and max(result) < 0
    assert len(shifted_differences(y, [0, 0, 1, 1], [1, 0, 2, 1])) == 4
