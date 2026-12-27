import unittest
from anchor_results import summarize


class TapResults(unittest.TestCase):
    def test_later_hit_does_not_change_first_choice(self):
        a = dict(primary=False,secondary=True)
        b = dict(primary=True,secondary=True)
        result = summarize([dict(choice='anchors',anchors=[a,b,b]),
                            dict(choice='scene',anchors=[]),dict(choice='unsure',anchors=[])])
        self.assertEqual(result['primary'],dict(first=0,any_mark=1,additional=2,all_marks=0))
        self.assertEqual(result['secondary'],dict(first=1,any_mark=1,additional=2,all_marks=1))
        self.assertEqual(result['multiple'],1)
        self.assertEqual(result['choices'],dict(anchors=1,scene=1,unsure=1))

    def test_no_taps(self):
        result = summarize([dict(choice='unsure',anchors=[])])
        self.assertEqual(result['additional'],0)
        self.assertEqual(result['primary']['all_marks'],0)
