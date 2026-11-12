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

    def test_explicit_trouser_mobility_may_follow_side_back(self) -> None:
        side = item("pants.mov", 10, 15, "黑裤", "garment_body", "侧背裤型")
        side.editorial_stage = "side_back"
        side.product_category = "trousers"
        activity = item("pants.mov", 20, 25, "黑裤", "garment_body", "蹲起抬腿", "活动空间")
        activity.editorial_stage = "fit_function"
        activity.product_category = "trousers"
        activity.sequence_exception = "mobility_after_side_back"
        codes = {row["code"] for row in audit_plan(EditDecisionList("pants", "draft", [side, activity]))}
        self.assertNotIn("editorial_stage_backtrack", codes)
        self.assertNotIn("invalid_sequence_exception", codes)

        activity.sequence_exception = None
        codes = {row["code"] for row in audit_plan(EditDecisionList("pants", "draft", [side, activity]))}
        self.assertIn("editorial_stage_backtrack", codes)

    def test_mobility_exception_does_not_hide_unrelated_backtrack(self) -> None:
        beauty = item("top.mov", 10, 15, "上衣", "garment_body")
        beauty.editorial_stage = "beauty_ending"
        beauty.product_category = "top"
        activity = item("top.mov", 20, 25, "上衣", "garment_body")
        activity.editorial_stage = "fit_function"
        activity.product_category = "top"
        activity.sequence_exception = "mobility_after_side_back"
        codes = {row["code"] for row in audit_plan(EditDecisionList("top", "draft", [beauty, activity]))}
        self.assertIn("editorial_stage_backtrack", codes)
        self.assertIn("invalid_sequence_exception", codes)

    def test_mobility_exception_requires_preceding_side_back(self) -> None:
        activity = item("pants.mov", 20, 25, "黑裤", "garment_body")
        activity.editorial_stage = "fit_function"
        activity.product_category = "trousers"
        activity.sequence_exception = "mobility_after_side_back"
        codes = {row["code"] for row in audit_plan(EditDecisionList("pants", "draft", [activity]))}
        self.assertIn("invalid_sequence_exception", codes)

    def test_flags_short_set_and_missing_lower_explanation(self) -> None:
        decisions = [item("set", index * 10, index * 10 + 10,
                          "套装", "garment_body") for index in range(6)]
        for decision in decisions:
            decision.garment_kind = "outfit_set"
            decision.editorial_stage = "appearance_material"
            decision.product_component = "upper"
        codes = {row["code"] for row in audit_plan(EditDecisionList("set", "draft", decisions))}
        self.assertIn("outfit_set_too_short", codes)
        self.assertIn("outfit_set_component_missing", codes)

    def test_set_with_upper_lower_coverage_and_target_duration_passes(self) -> None:
        decisions = [item("set", index * 20, index * 20 + 20,
                          "套装", "garment_body") for index in range(5)]
        stages = ["intro", "appearance_material", "appearance_material",
                  "fit_function", "beauty_ending"]
        components = ["both", "upper", "lower", "both", "both"]
        for decision, stage, component in zip(decisions, stages, components):
            decision.garment_kind = "outfit_set"
            decision.editorial_stage = stage
            decision.product_component = component
        codes = {row["code"] for row in audit_plan(EditDecisionList("set", "draft", decisions))}
        self.assertNotIn("outfit_set_too_short", codes)
        self.assertNotIn("outfit_set_component_missing", codes)

    def test_flags_near_far_near_multi_clip_intro(self) -> None:
        decisions = [item("set", 0, 2, "套装", "garment_body"),
                     item("set", 2, 4, "套装", "garment_body"),
                     item("set", 4, 6, "套装", "garment_body")]
        for decision, scale in zip(decisions, ("half_body", "full_body", "half_body")):
            decision.editorial_stage = "intro"
            decision.shot_scale = scale
        codes = {row["code"] for row in audit_plan(EditDecisionList("intro", "draft", decisions))}
        self.assertIn("fragmented_garment_intro", codes)

    def test_single_full_body_intro_passes_bookend_gate(self) -> None:
        intro = item("set", 0, 5, "套装", "garment_body")
        intro.editorial_stage = "intro"
        intro.shot_scale = "full_body"
        detail = item("set", 5, 10, "套装", "garment_body")
        detail.editorial_stage = "appearance_material"
        detail.shot_scale = "detail"
        codes = {row["code"] for row in audit_plan(EditDecisionList("intro", "draft", [intro, detail]))}
        self.assertNotIn("fragmented_garment_intro", codes)
        self.assertNotIn("intro_not_full_body", codes)
        self.assertNotIn("intro_scale_unlabeled", codes)

    def test_intro_scale_follows_product_category(self) -> None:
        expected = {"top": "half_body", "trousers": "full_body",
                    "skirt": "full_body", "dress": "full_body",
                    "outfit_set": "full_body"}
        for category, scale in expected.items():
            with self.subTest(category=category):
                intro = item(category, 0, 5, category, "garment_body")
                intro.editorial_stage = "intro"
                intro.product_category = category
                intro.shot_scale = scale
                plan = EditDecisionList("category", "draft", [intro], version=3)
                codes = {row["code"] for row in audit_plan(plan)}
                self.assertNotIn("intro_scale_mismatch", codes)
                self.assertNotIn("product_category_required", codes)
                intro.shot_scale = "full_body" if scale == "half_body" else "half_body"
                codes = {row["code"] for row in audit_plan(plan)}
                self.assertIn("intro_scale_mismatch", codes)

    def test_new_plan_requires_category_but_legacy_plan_does_not_invent_one(self) -> None:
        intro = item("unknown", 0, 5, "unknown", "garment_body")
        intro.editorial_stage = "intro"
        intro.shot_scale = "half_body"
        current = {row["code"] for row in audit_plan(
            EditDecisionList("new", "draft", [intro], version=3))}
        legacy = {row["code"] for row in audit_plan(
            EditDecisionList("old", "draft", [intro], version=1))}
        self.assertIn("product_category_required", current)
        self.assertNotIn("product_category_required", legacy)
        self.assertNotIn("intro_scale_mismatch", legacy)

    def test_overview_requires_one_half_and_one_full_body_view(self) -> None:
        half = item("set", 0, .6, "套装", "opening_overview")
        half.shot_scale = "half_body"
        codes = {row["code"] for row in audit_plan(EditDecisionList("overview", "draft", [half]))}
        self.assertIn("missing_overview_view", codes)

        full = item("set", .6, 1.2, "套装", "opening_overview")
        full.shot_scale = "full_body"
        codes = {row["code"] for row in audit_plan(EditDecisionList("overview", "draft", [half, full]))}
        self.assertNotIn("missing_overview_view", codes)

    def test_overview_duration_is_exactly_point_six_seconds(self) -> None:
        half = item("set", 0, .6, "套装", "opening_overview")
        half.shot_scale = "half_body"
        full = item("set", .6, 1.21, "套装", "opening_overview")
        full.shot_scale = "full_body"
        codes = {row["code"] for row in audit_plan(EditDecisionList("overview", "draft", [half, full]))}
        self.assertIn("overview_view_duration", codes)

    def test_single_item_duration_and_beauty_ending_are_checked(self) -> None:
        intro = item("top", 0, 5, "上衣", "garment_body")
        intro.garment_kind = "single_item"
        intro.editorial_stage = "intro"
        intro.shot_scale = "full_body"
        codes = {row["code"] for row in audit_plan(EditDecisionList("single", "draft", [intro]))}
        self.assertIn("single_item_too_short", codes)
        self.assertIn("missing_beauty_ending", codes)

    def test_ending_requires_half_and_full_body_after_explanation(self) -> None:
        intro = item("top", 0, 5, "上衣", "garment_body")
        intro.editorial_stage = "intro"
        intro.shot_scale = "half_body"
        intro.product_category = "top"
        intro.garment_kind = "single_item"
        ending = item("top", 70, 80, "上衣", "garment_body")
        ending.editorial_stage = "beauty_ending"
        ending.shot_scale = "half_body"
        ending.product_category = "top"
        ending.garment_kind = "single_item"
        codes = {row["code"] for row in audit_plan(
            EditDecisionList("ending", "draft", [intro, ending], version=3))}
        self.assertIn("ending_full_body_missing", codes)
        ending_full = item("top", 80, 90, "上衣", "garment_body")
        ending_full.editorial_stage = "beauty_ending"
        ending_full.shot_scale = "full_body"
        ending_full.product_category = "top"
        ending_full.garment_kind = "single_item"
        codes = {row["code"] for row in audit_plan(
            EditDecisionList("ending", "draft", [intro, ending, ending_full], version=3))}
        self.assertNotIn("ending_full_body_missing", codes)
        self.assertNotIn("ending_half_body_missing", codes)

    def test_overlapping_body_ranges_are_blocked(self) -> None:
        first = item("same.mov", 10, 20, "上衣", "garment_body")
        first.editorial_stage = "intro"
        second = item("same.mov", 19, 25, "上衣", "garment_body")
        second.editorial_stage = "appearance_material"
        codes = {row["code"] for row in audit_plan(EditDecisionList("overlap", "draft", [first, second]))}
        self.assertIn("overlapping_body_ranges", codes)

    def test_new_plan_requires_garment_kind_for_duration_rules(self) -> None:
        intro = item("top", 0, 5, "上衣", "garment_body")
        intro.editorial_stage = "intro"
        intro.shot_scale = "half_body"
        intro.product_category = "top"
        codes = {row["code"] for row in audit_plan(
            EditDecisionList("kind", "draft", [intro], version=3))}
        self.assertIn("garment_kind_required", codes)


if __name__ == "__main__":
    unittest.main()
