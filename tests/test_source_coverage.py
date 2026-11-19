import unittest

from backend.source_coverage import audit


class SourceCoverageTests(unittest.TestCase):
    def test_gaps_and_grouping_are_progress_only(self):
        intake = {'garments': [{'garment_id': 'A', 'source_hints': ['one.MOV']}],
                  'opening_source': 'open.MOV'}
        ledger = {'events': [{'source_file': 'one.MOV', 'start_time': 2, 'end_time': 4}],
                  'uncertain_ranges': [{'source_file': 'one.MOV', 'start_time': 3, 'end_time': 5}],
                  'rejected_ranges': []}
        result = audit(intake, ledger, {'one.MOV': 10., 'open.MOV': 3.})
        self.assertEqual(result['status'], 'progress_only_not_delivery_approval')
        row = next(x for x in result['sources'] if x['source_file'] == 'one.MOV')
        self.assertEqual(row['indexed_seconds'], 3.)
        self.assertEqual(row['longest_unindexed'], [[5., 10.], [0., 2.]])
        self.assertEqual(result['total_unindexed_seconds'], 10.)

    def test_missing_and_unassigned(self):
        result = audit({'garments': [{'garment_id': 'A', 'source_hints': ['missing.MOV']}]},
                       {}, {'extra.MOV': 2.})
        self.assertEqual(result['missing_assigned_files'], ['missing.MOV'])
        self.assertEqual(result['unassigned_files'], ['extra.MOV'])

    def test_shared_source_can_cover_two_garments_and_opening(self):
        intake = {'garments': [{'garment_id': 'A', 'source_hints': ['shared.MOV']},
                               {'garment_id': 'B', 'source_hints': ['shared.MOV']}],
                  'opening_source': 'shared.MOV'}
        result = audit(intake, {}, {'shared.MOV': 4.})
        self.assertEqual(result['sources'][0]['garment_ids'], ['A', 'B', 'opening'])


if __name__ == '__main__':
    unittest.main()
