import unittest

from anchor_review import STUDY, items, order, page, score


class AnchorTest(unittest.TestCase):
    def setUp(self):
        self.answers = {order(k)[:16]:dict(choice='unsure',anchors=[]) for k in items()}
        self.reply = dict(study=STUDY,answers=self.answers)

    def test_membership_and_blinding(self):
        self.assertEqual(len(self.answers),18)
        self.assertEqual(len(score(self.reply)),18)
        html = page()
        self.assertEqual(html.count('data:image/png;base64,'),18)
        for k in items():
            self.assertNotIn(k,html)

    def test_multiple_marks_can_overlap_both(self):
        key,case = next(iter(items().items()))
        self.answers[order(key)[:16]] = dict(choice='anchors',anchors=[
            dict(name='one',point=[.1,.8]),dict(name='two',point=[.7,.5])])
        self.assertEqual([p['name'] for p in score(self.reply)[key]['anchors']],['one','two'])

    def test_incomplete_or_invalid(self):
        answer = next(iter(self.answers.values()))
        answer.update(choice='anchors',anchors=[dict(name='x',point=[2,0])])
        with self.assertRaises(ValueError):
            score(self.reply)
        self.answers.popitem()
        with self.assertRaises(ValueError):
            score(self.reply)
