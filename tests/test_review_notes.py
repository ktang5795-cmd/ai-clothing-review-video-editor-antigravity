import copy
import unittest

from backend.review_notes import merge_notes


class ReviewNotesTests(unittest.TestCase):
    def setUp(self):
        self.ledger = {'status': 'sampled_only_not_ready', 'events': [],
                       'rejected_ranges': [], 'uncertain_ranges': []}
        self.notes = {'source_file': 'C:/task/IMG_2062.MOV', 'source_start': 10,
                      'duration': 20, 'ranges': [
                          {'source_file': 'C:/task/IMG_2062.MOV', 'start_time': 12,
                           'end_time': 13, 'kind': 'rejected', 'reason': '看镜子'},
                          {'source_file': 'C:/task/IMG_2062.MOV', 'start_time': 14,
                           'end_time': 15, 'kind': 'uncertain', 'reason': '动作目的待判'},
                          {'source_file': 'C:/task/IMG_2062.MOV', 'start_time': 16,
                           'end_time': 17, 'kind': 'candidate', 'reason': '正面展示'}]}

    def test_import_does_not_approve_or_promote_candidate(self):
        merged, counts = merge_notes(self.ledger, self.notes)
        self.assertEqual(merged['status'], 'sampled_only_not_ready')
        self.assertEqual(len(merged['rejected_ranges']), 1)
        self.assertEqual(len(merged['uncertain_ranges']), 1)
        self.assertEqual(merged['rejected_ranges'][0]['source_file'], 'IMG_2062.MOV')
        self.assertEqual(counts['candidate_skipped'], 1)
        self.assertEqual(self.ledger['rejected_ranges'], [])
        again, counts = merge_notes(merged, self.notes)
        self.assertEqual(counts['duplicates'], 2)
        self.assertEqual(len(again['rejected_ranges']), 1)

    def test_rejects_ranges_outside_review_window(self):
        notes = copy.deepcopy(self.notes)
        notes['ranges'][0]['end_time'] = 40
        with self.assertRaises(ValueError):
            merge_notes(self.ledger, notes)

    def test_rejects_different_source(self):
        notes = copy.deepcopy(self.notes)
        notes['ranges'][0]['source_file'] = 'other.MOV'
        with self.assertRaises(ValueError):
            merge_notes(self.ledger, notes)


if __name__ == '__main__':
    unittest.main()
