"""Retrospective checks catch the mechanical choices in the first 22号 cut."""

import unittest

from backend.contracts import EditDecision, EditDecisionList, OpeningOverviewPlan
from backend.plan_audit import audit_plan


def item(file: str, start: float, end: float, garment: str, section: str,
         role: str = "正面", cue: str = "版型") -> EditDecision:
    return EditDecision(file, file, start, end, "有可见的测评信息", .8,
                        garment_id=garment, timeline_section=section,
                        visual_role=role, suggested_voiceover_cue=cue)


class PlanAuditTests(unittest.TestCase):
    def test_catches_wrong_overview_missing_baseline_and_fixed_four_chunks(self) -> None:
        decisions = [item("title", 0, 4, "合集", "title")]
        for garment in ("A", "B", "C"):
            decisions.append(item(garment, 1, 2, garment, "opening_overview"))
            for index in range(4):
                decisions.append(item(garment, index * 10, index * 10 + 8,
                                      garment, "garment_body", "全身总结"))
        plan = EditDecisionList("test", "draft", decisions,
                                OpeningOverviewPlan(garment_order=["A", "B", "C"]))
        codes = {row["code"] for row in audit_plan(
            plan, reference_overview_order=["C", "A", "B"], reference_has_baseline=True)}
        self.assertIn("overview_order_mismatch", codes)
        self.assertIn("missing_baseline", codes)
        self.assertIn("uniform_clip_template", codes)
        self.assertIn("generic_summary_fillers", codes)

    def test_complete_varied_plan_does_not_get_mechanical_warning(self) -> None:
        decisions = [item("title", 0, 5, "合集", "title"),
                     item("baseline", 0, 6, "身材基线", "baseline")]
        for garment in ("A", "B", "C"):
            decisions.append(item(garment, 1, 2, garment, "opening_overview"))
        for count, garment in enumerate(("A", "B", "C"), 2):
            for index in range(count):
                decisions.append(item(garment, index * 4, index * 4 + 3,
                                      garment, "garment_body", "活动测试", "蹲起"))
        plan = EditDecisionList("test", "draft", decisions,
                                OpeningOverviewPlan(order_source="user", garment_order=["A", "B", "C"]))
        codes = {row["code"] for row in audit_plan(
            plan, reference_overview_order=["A", "B", "C"], reference_has_baseline=True)}
        self.assertNotIn("uniform_clip_template", codes)
        self.assertNotIn("missing_baseline", codes)

    def test_flags_overlong_overview_hold(self) -> None:
        plan = EditDecisionList("test", "draft", [
            item("A", 0, 2, "A", "opening_overview"),
            item("A", 2, 4, "A", "garment_body"),
        ], OpeningOverviewPlan(garment_order=["A"]))
        codes = {row["code"] for row in audit_plan(plan)}
        self.assertIn("slow_overview_clip", codes)

    def test_flags_material_after_fit_and_explanation_after_beauty(self) -> None:
        stages = ["intro", "fit_function", "appearance_material", "beauty_ending", "fit_function"]
        decisions = [item("A", index * 2, index * 2 + 2, "A", "garment_body")
                     for index in range(len(stages))]
        for decision, stage in zip(decisions, stages):
            decision.editorial_stage = stage
        plan = EditDecisionList("test", "draft", decisions)
        codes = [row["code"] for row in audit_plan(plan)]
        self.assertEqual(codes.count("editorial_stage_backtrack"), 2)


if __name__ == "__main__":
    unittest.main()
