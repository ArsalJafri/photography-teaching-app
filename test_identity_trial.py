import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from identity_trial import VIEWS, compare, consistent, decode
from identity_score import score, evaluate, ARMS


class TestIdentity(unittest.TestCase):
    def setUp(self):
        self.person = dict(label='man', box=[0,0,1,1])
        self.phone = dict(label='cell phone', box=[.5,.5,1,1])
        self.scene = dict(target='phone', positive=True, subjects={
            'p':dict(label='person', point=[.2,.2], box=[0,0,1,1]),
            'f':dict(label='phone', point=[.7,.7], box=[.5,.5,1,1])})

    def test_evidence(self):
        row = score(self.scene, [self.person, self.phone, self.phone])
        self.assertEqual(row['targets'], ['f'])
        self.assertEqual(row['evidence'][0]['covered'], ['p','f'])
        self.assertTrue(row['evidence'][2]['repeat'])
        self.assertEqual(row['evidence'][1]['iou'], 1)

    def test_group(self):
        self.scene['subjects']['other'] = dict(label='person', point=[.4,.4], box=[0,0,.5,.5])
        row = score(self.scene, [self.person])
        self.assertTrue(row['evidence'][0]['ambiguous'])
        self.assertFalse(row['found'])

    def test_negative(self):
        del self.scene['subjects']['f']
        self.scene['positive'] = False
        arms = {arm:[] for arm in ARMS}
        arms.update(retained=[self.person], listed=[self.phone])
        row = evaluate({'a':self.scene}, {'a':arms})['a']
        self.assertTrue(row['listed']['false_target'])
        self.assertEqual(row['listed']['lost_controls'], ['p'])
        self.assertTrue(row['single']['abstained'])

    def test_mirror(self):
        item = decode(dict(label='mobile phone', box_2d=[100,200,300,400]), 'mirror')
        self.assertEqual(item,dict(label='phone',box=[.6,.1,.8,.3]))
        data = {v:[item] for v in VIEWS}
        self.assertEqual(consistent(data), [item])
        data['half'] = []
        self.assertEqual(consistent(data), [])

    @patch('identity_trial.predict')
    def test_independent_prompts(self, predict):
        import json
        def reply(image, prompt, schema, max_tokens, timeout):
            self.assertGreaterEqual(timeout, max_tokens)
            self.assertNotIn('boat',prompt)
            if 'objects' in schema['properties']:
                answer = dict(objects=[dict(label='sign',box_2d=[0,0,1000,1000])])
            else:
                if image.stem == 'mirror':
                    self.assertIn('[0, 600, 1000, 1000]',prompt)
                answer = dict(label='none' if image.stem=='half' else 'sign')
            return dict(choices=[dict(finish_reason='stop',message=dict(content=json.dumps(answer)))])
        predict.side_effect = reply
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'photo.jpg'
            Image.new('RGB',(100,100)).save(source)
            data = {v:[dict(label='boat',box=[0,0,.4,1],score=.5)] for v in VIEWS}
            row = compare(source,data,Path(tmp)/'out')
        self.assertEqual(predict.call_count,8)
        self.assertEqual(row['listed'][0]['label'],'sign')
        self.assertEqual(row['retained'][0]['label'],'boat')
        self.assertFalse(row['renamed'])

    def test_paired_summary(self):
        from identity_score import summarize
        arms = {arm:[] for arm in ARMS}
        arms.update(retained=[self.person], listed=[self.phone,self.phone])
        scenes = {'a':self.scene}
        row = summarize(scenes,evaluate(scenes,{'a':arms}))['listed']
        self.assertEqual(row['counts']['gained_targets'], 1)
        self.assertEqual(row['counts']['lost_controls'], 1)
        self.assertEqual(row['counts']['repeats'], 1)
        self.assertEqual(row['review'], {'a':[2]})
        self.assertEqual(row['median_iou_all_matching_boxes'], 1)

    def test_length_limit_is_neither_abstention_nor_clean_negative(self):
        from identity_score import summarize
        from identity_trial import ask
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'answer.json'
            target.write_text('{"choices":[{"finish_reason":"length"}]}')
            self.assertIsNone(ask(None, None, None, 4096, target))
        scenes = {'a':self.scene}
        arms = {arm:[] for arm in ARMS}
        arms.update(listed=None, incomplete={'listed':['jpeg85']})
        rows = evaluate(scenes,{'a':arms})
        self.assertEqual(rows['a']['listed'], {'incomplete':['jpeg85']})
        result = summarize(scenes,rows)
        self.assertEqual(result['listed']['counts'], {'incomplete':1})
        self.assertEqual(result['retained']['counts']['complete'], 1)

    @patch('identity_trial.predict')
    def test_regions_only_reuses_existing_lists_without_requesting_new_ones(self, predict):
        import json
        from identity_score import summarize
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'photo.jpg'
            Image.new('RGB',(100,100)).save(source)
            folder = Path(tmp)/'out'
            folder.mkdir()
            answer = dict(finish_reason='stop', message=dict(content='{"objects":[]}'))
            (folder/'gray.json').write_text(json.dumps(dict(choices=[answer])))
            predict.return_value = dict(choices=[dict(finish_reason='stop',
                                                      message=dict(content='{"label":"phone"}'))])
            data = {v:[dict(self.phone,score=.8)] for v in VIEWS}
            row = compare(source,data,folder,regions_only=True)
            self.assertEqual(predict.call_count,4)
            self.assertEqual(row['gray_list'], [])
            self.assertIsNone(row['listed'])
            self.assertFalse((folder/'mirror.json').exists())
            scenes = {'a':self.scene}
            rows = evaluate(scenes,{'a':row})
            self.assertEqual(rows['a']['listed'], {'untested':list(VIEWS[1:])})
            self.assertEqual(rows['a']['renamed']['targets'], ['f'])
            self.assertEqual(summarize(scenes,rows)['listed']['counts'], {'untested':1})
