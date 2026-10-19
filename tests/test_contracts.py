"""Smoke tests for the editable planning contracts."""

import unittest

from backend.contracts import EditDecision, EditDecisionList


class ContractTests(unittest.TestCase):
    def test_edl_preserves_explanation_for_automatic_choice(self) -> None:
        decision = EditDecision(
            source_id="source-001",
            source_file="source.mp4",
            start_time=1.2,
            end_time=4.8,
            reason="示例：语义完整且节奏符合参考视频",
            confidence=0.85,
        )
        edl = EditDecisionList(task_id="example-task", status="draft", decisions=[decision])
        self.assertTrue(edl.decisions[0].reason)
        self.assertEqual(edl.decisions[0].confidence, 0.85)

