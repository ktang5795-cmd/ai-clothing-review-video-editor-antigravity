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

    def test_cancelled_module_keeps_inventory_without_creating_body_gap(self):
        intake = {'garments': [{'garment_id': 'A', 'source_hints': ['body.MOV']}],
                  'episode_scope': {'title': False, 'reason': '本期只做正文'},
                  'scope_excluded_sources': [{'source_file': 'intro.MOV', 'module': 'title',
                                              'reason': '已经核对为报期数原片'}]}
        ledger = {'events': [{'source_file': 'body.MOV', 'start_time': 0, 'end_time': 4}]}
        result = audit(intake, ledger, {'body.MOV': 4., 'intro.MOV': 3.})
        self.assertEqual(result['unassigned_files'], [])
        self.assertEqual(result['total_unindexed_seconds'], 0.)
        self.assertEqual(result['total_duration_seconds'], 7.)
        self.assertEqual(result['scope_excluded_seconds'], 3.)
        row = next(x for x in result['sources'] if x['source_file'] == 'intro.MOV')
        self.assertEqual(row['indexed_seconds'], 0.)
        self.assertEqual(row['unindexed_seconds'], 3.)
        self.assertEqual(row['status'], 'outside_current_episode_scope')

    def test_scope_exclusion_cannot_hide_an_assigned_product(self):
        intake = {'garments': [{'garment_id': 'A', 'source_hints': ['body.MOV']}],
                  'episode_scope': {'title': False, 'reason': '只做正文'},
                  'scope_excluded_sources': [{'source_file': 'body.MOV', 'module': 'title',
                                              'reason': '不能同时当商品和范围外'}]}
        with self.assertRaises(ValueError):
            audit(intake, {}, {'body.MOV': 4.})

    def test_scope_exclusion_requires_actual_disabled_module_and_known_file(self):
        for scope, item in [
            ({'title': True, 'reason': '仍需开场'}, {'source_file': 'intro.MOV', 'module': 'title', 'reason': '排除'}),
            ({'title': False}, {'source_file': 'intro.MOV', 'module': 'title', 'reason': '排除'}),
            ({'title': False, 'reason': '只正文'}, {'source_file': 'missing.MOV', 'module': 'title', 'reason': '排除'}),
            ({'title': False, 'reason': '只正文'}, {'source_file': 'intro.MOV', 'module': 'garment_body', 'reason': '排除'}),
        ]:
            with self.subTest(scope=scope, item=item), self.assertRaises(ValueError):
                audit({'episode_scope': scope, 'scope_excluded_sources': [item]}, {}, {'intro.MOV': 3.})


if __name__ == '__main__':
    unittest.main()
