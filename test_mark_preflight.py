import unittest
from mark_preflight import normalized


class PreflightTest(unittest.TestCase):
    def test_rounded_and_unpadded(self):
        mark = ['person',[107,160],[0,40,107,120],None]
        self.assertEqual(normalized(mark,(640,960)),(0,.25,1,.75))

    def test_rejects_padding_and_invalid_box(self):
        mark = ['person',[200,160],[0,0,50,50],None]
        with self.assertRaises(ValueError):
            normalized(mark,(640,960))
        mark[2]=[0,0,201,50]
        with self.assertRaises(ValueError):
            normalized(mark,(200,160))

    def test_unmarked_scene(self):
        self.assertIsNone(normalized(['ambiguous',[160,160],None,None],(900,900)))
