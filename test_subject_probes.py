import unittest

from subject_probes import inspect


class ProbeTests(unittest.TestCase):
    def test_enclosing_person_and_weak_detail_stay_separate(self):
        points = {'face': (.2, .2), 'phone': (.7, .8)}
        boxes = [dict(label='car', score=.97, box=[0, 0, .1, .1]),
                 dict(label='person', score=.93, box=[0, 0, 1, 1]),
                 dict(label='cell phone', score=.23, box=[.5, .5, 1, 1])]
        hits = inspect(points, boxes)
        self.assertEqual([(h['rank'], h['covers'], h['area']) for h in hits],
                         [(2, ['face', 'phone'], 1), (3, ['phone'], .25)])

    def test_same_label_can_cover_different_objects(self):
        boxes = [dict(label='boat', score=.8, box=[x, 0, x+.4, 1]) for x in (.6, 0)]
        hits = inspect({'sign': (.6, .5), 'kayak': (.3, .5)}, boxes)
        self.assertEqual([h['covers'] for h in hits], [['sign'], ['kayak']])
