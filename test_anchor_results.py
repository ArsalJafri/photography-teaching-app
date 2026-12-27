import unittest
from anchor_results import identify, summarize


class SubjectResults(unittest.TestCase):
    def check_marks(self, marks, guide):
        row = dict(choice='anchors',anchors=marks)
        case = dict(primary=dict(label='person'),language=dict(label='group'))
        identify(row,case,dict(marks=guide,labels={'person':'person','group':None}))
        return row

    def test_order_details_and_enclosed_objects(self):
        marks = [dict(point=[x,0],name=n,primary=True,secondary=True)
                 for x,n in enumerate(['face','body','phone'])]
        guide = [('face','A','person'),('body','A','person'),('phone','B','phone')]
        row = self.check_marks(marks,guide)
        self.assertEqual(row,self.check_marks(marks[::-1],guide))
        self.assertEqual(row['primary'],'A')
        result = summarize([row,dict(choice='scene'),dict(choice='unsure')])
        self.assertEqual(result['subjects'],2)
        self.assertEqual((result['primary'],result['secondary']),(1,0))

    def test_multiple_people_in_one_box(self):
        marks = [dict(point=[x,0],name='person',primary=True,secondary=True) for x in (0,1)]
        row = self.check_marks(marks,[('person',i,'person') for i in ('A','B')])
        self.assertIsNone(row['primary'])
        self.assertEqual(summarize([row])['subjects'],2)

    def test_wrong_label_or_outside(self):
        marks = [dict(point=[0,0],name='phone',primary=True,secondary=True),
                 dict(point=[1,0],name='man',primary=False,secondary=True)]
        row = self.check_marks(marks,[('phone','A','phone'),('man','B','person')])
        self.assertIsNone(row['primary'])
