import unittest

from subject_context import context, VIEWS


def scene(widths, label='person'):
    return {v: [dict(label='umbrella', score=.9, box=[0, 0, .4, 1]),
                dict(label=label, score=.5, box=[0, 0, w, 1])]
            for v, w in zip(VIEWS, widths)}


class SubjectContextTest(unittest.TestCase):
    def test_consistent_larger_competitor(self):
        result = context(scene([.6]*4), .67)
        self.assertTrue(result['larger'])
        self.assertEqual(result['rivals'][0]['ranks'], [2]*4)

    def test_equal_size_in_one_view(self):
        result = context(scene([.6, .4, .6, .6]), .67)
        self.assertFalse(result['larger'])
        self.assertTrue(result['below_split'])

    def test_requires_four_views(self):
        data = scene([.6]*4)
        data['half'][1]['score'] = .49
        self.assertFalse(context(data, .67)['any_rival'])

    def test_same_class_is_separate(self):
        self.assertFalse(context(scene([.6]*4, 'umbrella'), .67)['any_rival'])
