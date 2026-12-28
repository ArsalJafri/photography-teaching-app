import unittest

from identity_summary import comparison


class ComparisonTest(unittest.TestCase):
    def test_unavailable_lists_do_not_change_other_arms(self):
        phone = dict(label='phone', box=[0,0,1,1])
        scene = dict(target='phone', positive=True, subjects={'p':dict(phone, point=[.5,.5])})
        row = dict(single=[], retained=[], listed=[phone], renamed=[],
                   incomplete={'listed':[], 'renamed':[]}, gray_list=[phone], gray_regions={})
        missing = dict(row, listed=None, untested={'listed':['mirror']}, retained=[phone])
        result = comparison({'a':scene,'b':scene}, {'a':row,'b':missing})
        self.assertEqual(result['paired_names'], ['a'])
        self.assertEqual(result['paired']['retained']['counts']['targets'], 0)
        self.assertEqual(result['by_method']['retained']['counts']['targets'], 1)
        self.assertEqual(result['versus_retained']['listed'], dict(gains=[['a','p']], losses=[]))
        self.assertEqual(result['versus_retained']['renamed']['losses'], [['b','p']])
        self.assertEqual(result['gray']['gray_list']['b']['targets'], ['p'])
