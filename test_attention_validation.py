from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from attention_validation import cohort, inputs, sha256
from line_competition import VIEWS


def scene(*lefts):
    return {v:[dict(label='person',score=.95,box=[x,0,x+.1,1]) for x in lefts]
            for v in VIEWS}


class FrozenCohortTest(unittest.TestCase):
    def test_abstentions_are_not_negatives(self):
        self.assertEqual(cohort(scene(),.67)[0],'abstained')

    def test_only_existing_lines_get_area_filter(self):
        self.assertEqual(cohort(scene(.28),.67)[0],'rows')
        self.assertEqual(cohort(scene(.28,.63),.67)[0],'filtered')
        self.assertEqual(cohort(scene(.45,.63),.67)[0],'non_line_controls')

    def test_detects_duplicate_bytes(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            for n in ['a','b']:
                (source/n).write_bytes(b'photo')
            digest = sha256(b'photo').hexdigest()
            (source/'hashes.json').write_text('{"a":"%s","b":"%s"}' % (digest,digest))
            with self.assertRaisesRegex(ValueError,'Duplicate'):
                inputs(source)
