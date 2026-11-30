import unittest

from backend.source_coverage import audit


class SourceCoverageTests(unittest.TestCase):
    def test_ranges_from_different_categories_merge_in_time_order(self):
        ledger = {
            'events': [{'source_file': 'one.MOV', 'start_time': 8, 'end_time': 10}],
            'rejected_ranges': [{'source_file': 'one.MOV', 'start_time': 0, 'end_time': 4}],
            'uncertain_ranges': [{'source_file': 'one.MOV', 'start_time': 4, 'end_time': 8}],
        }
        row = audit({}, ledger, {'one.MOV': 10.})['sources'][0]
        self.assertEqual(row['indexed_seconds'], 10.)
        self.assertEqual(row['unindexed_seconds'], 0.)
        self.assertEqual(row['longest_unindexed'], [])

    def test_earlier_rejected_range_is_not_lost_after_later_event(self):
        ledger = {
            'events': [{'source_file': 'retake.MOV', 'start_time': 37, 'end_time': 40}],
            'rejected_ranges': [{'source_file': 'retake.MOV', 'start_time': 14, 'end_time': 19}],
        }
        row = audit({}, ledger, {'retake.MOV': 46.646})['sources'][0]
        self.assertEqual(row['indexed_seconds'], 8.)
        self.assertEqual(row['unindexed_seconds'], 38.646)
        self.assertEqual(row['longest_unindexed'], [[19., 37.], [0., 14.], [40., 46.646]])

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
