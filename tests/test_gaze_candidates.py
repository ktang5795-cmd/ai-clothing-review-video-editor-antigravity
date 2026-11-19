import unittest

from backend.gaze_candidates import attention_windows


class GazeCandidateTests(unittest.TestCase):
    def test_side_action_is_attention_not_rejection(self):
        rows = [{'time': i / 10, 'head_yaw_proxy': .05 if i < 10 or i >= 20 else .25}
                for i in range(30)]
        windows = attention_windows(rows, 0, 1)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]['status'], 'attention_only_not_rejected')
        self.assertEqual(windows[0]['start_time'], 1)

    def test_baseline_requires_evidence(self):
        with self.assertRaises(ValueError):
            attention_windows([{'time': 0, 'head_yaw_proxy': ''}], 0, 1)


if __name__ == '__main__':
    unittest.main()
