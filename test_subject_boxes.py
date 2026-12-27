import unittest
from subject_boxes import pairs, inspect


class SubjectBoxes(unittest.TestCase):
    def test_same_label_and_both_centers_required(self):
        a = dict(label='person', box=[0,0,.6,1])
        boxes = {4:dict(a,box=[.55,0,.7,1]), 3:dict(a,label='bike'),
                 2:dict(a,box=[.1,0,.65,1]), 1:a}
        self.assertEqual(pairs(boxes), [(1,2)])

    def test_missing_notes_do_not_count_as_correct(self):
        with self.assertRaises(ValueError):
            inspect({'photo':dict(consistent_boxes=1)}, {})
