from placement_layers import reference
from visibility_validation import labels_for_run


def test_notes_cannot_affect_targets():
    label = ['person', [100,100], [10,5,55,95], [25,25,41,41]]
    for note in ('obscured', 'visible', 'uncertain'):
        assert labels_for_run({'sample': label+[note]})['sample'] == label
    assert reference(label)['intersection'] == 'upper left'


def test_competing_subjects_count_as_neither_layer():
    labels = labels_for_run({'scene': ['ambiguous', [100,100], None, None, 'two faces']})
    ref = reference(labels['scene'])
    assert ref['category'] is None
    assert ref['line'] is None
    assert ref['intersection'] is None
