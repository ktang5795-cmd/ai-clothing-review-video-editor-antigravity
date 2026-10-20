"""Smoke tests for the editable planning contracts."""

import unittest

from backend.contracts import EditDecision, EditDecisionList, OpeningOverviewPlan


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

    def test_opening_overview_preserves_user_order(self) -> None:
        overview = OpeningOverviewPlan(
            order_source="user",
            garment_order=["garment-03", "garment-01", "garment-02"],
            notes="前两套优先吸睛；正文顺序可以不同。",
        )
        edl = EditDecisionList(
            task_id="eight-garments",
            status="draft",
            decisions=[],
            opening_overview=overview,
        )
        self.assertEqual(edl.opening_overview.order_source, "user")
        self.assertEqual(edl.opening_overview.garment_order[0], "garment-03")

