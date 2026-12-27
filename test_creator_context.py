import unittest

from creator_context import evaluate, whole
from subject_context import VIEWS


class CreatorTest(unittest.TestCase):
    def test_car_center_has_no_detail_claim(self):
        ref = whole(['car', [300,200], [150,100,250,180], None])
        self.assertEqual(ref['category'], 'car')
        self.assertEqual(ref['line'], 'right')
        self.assertIsNone(ref['intersection'])

    def test_ambiguous_has_no_target(self):
        self.assertIsNone(whole(['ambiguous', [300,200], None, None])['line'])

    def test_marks_only_change_grade(self):
        data = {k: [dict(label='car', box=[.55,.5,.8,.8], score=.9)] for k in VIEWS}
        ungraded = evaluate(data, .67, None)
        graded = evaluate(data, .67, ['car', [100,100], [55,50,80,80], None])
        self.assertEqual(ungraded, {k:graded[k] for k in ungraded})
        self.assertTrue(graded['grade']['line_hit'])
        self.assertTrue(graded['retained'])

    def test_larger_rival_cannot_replace_pick(self):
        data = {k: [dict(label='person', box=[.3,.5,.37,.8], score=.9),
                    dict(label='boat', box=[.1,.5,.55,.9], score=.8)] for k in VIEWS}
        result = evaluate(data, .67, None)
        self.assertTrue(result['locked'])
        self.assertFalse(result['retained'])
        self.assertEqual(result['pick']['label'], 'person')
