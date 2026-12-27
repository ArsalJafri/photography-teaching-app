import unittest

from candidate_ranks import VIEWS
from subject_candidates import compare


class CandidateCoverage(unittest.TestCase):
    def test_duplicate_boxes_and_unstable_person(self):
        row = dict(primary='A', subjects={'A':'person','B':'person'},
                   anchors=[dict(subject='A',point=[.2,.5]),dict(subject='B',point=[.8,.5])])
        left = dict(label='person',score=.5,box=[0,0,.4,1])
        right = dict(left,box=[.6,0,1,1])
        data = {v:[left,left,right] for v in VIEWS}
        data['mirror'] = [left]
        result = compare(row,data,{})
        self.assertEqual(result['gray'],['A','B'])
        self.assertEqual(result['consistent'],['A'])
        self.assertEqual(result['consistent_boxes'],2)
