import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from subject_roles import audit


class RoleTest(unittest.TestCase):
    def check_role(self, role, box):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            text = json.dumps(dict(role=role,focus='test'))
            reply = dict(message=dict(content=text),finish_reason='stop')
            (folder/'x.json').write_text(json.dumps(dict(choices=[reply])))
            sample = dict(primary=dict(box=[.1,.1,.5,.5]),language=dict(box=box),supported=True)
            return audit({'x':sample},folder)['cases']['x']['rules']

    def test_only_single_passes(self):
        for role in ('relationship','scene','group','single'):
            self.assertEqual(self.check_role(role,[.1,.1,.5,.5])['combined'],role=='single')

    def test_single_does_not_override_missing_support(self):
        self.assertFalse(self.check_role('single',None)['combined'])

    def test_invalid_role(self):
        with self.assertRaises(ValueError):
            self.check_role('unknown',None)
