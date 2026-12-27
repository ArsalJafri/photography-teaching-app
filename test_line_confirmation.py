import unittest
from line_confirmation import evaluate


def case(other, supported=False):
    return dict(primary=dict(label='person',box=[.23,.1,.43,.7],line='left'),
                language=dict(label='rider',box=other),supported=supported)


class ConfirmationTest(unittest.TestCase):
    def test_same_line_different_subject(self):
        r = evaluate(case([.23,.8,.43,.9]))
        self.assertTrue(r['rules']['side'])
        self.assertFalse(r['rules']['both'])

    def test_same_region_different_line(self):
        r = evaluate(case([.3,.1,.5,.7]))
        self.assertTrue(r['rules']['region'])
        self.assertFalse(r['rules']['both'])

    def test_grade_never_affects_decision(self):
        box = [.23,.1,.43,.7]
        self.assertTrue(evaluate(case(box))['rules']['both'])
        self.assertEqual(evaluate(case(box))['rules'],evaluate(case(box,True))['rules'])

    def test_abstention_and_no_new_claim(self):
        row = case(None)
        self.assertFalse(evaluate(row)['rules']['both'])
        row['primary']['line'] = None
        with self.assertRaises(ValueError):
            evaluate(row)
