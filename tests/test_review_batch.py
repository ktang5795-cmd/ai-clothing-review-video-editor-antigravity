import unittest

from backend.review_batch import source_names


class ReviewBatchTests(unittest.TestCase):
    def test_lists_all_sources_and_opening(self):
        intake = {'garments': [{'source_hints': ['a.MOV', 'b.mp4']}],
                  'opening_source': 'open.MOV'}
        self.assertEqual(source_names(intake), ['a.MOV', 'b.mp4', 'open.MOV'])

    def test_rejects_path_traversal_and_deduplicates_sources(self):
        with self.assertRaises(ValueError):
            source_names({'garments': [{'source_hints': ['../other.MOV']}]})
        self.assertEqual(source_names({'garments': [{'source_hints': ['a.MOV', 'a.MOV']}],
                                       'opening_source': 'a.MOV'}), ['a.MOV'])


if __name__ == '__main__':
    unittest.main()
