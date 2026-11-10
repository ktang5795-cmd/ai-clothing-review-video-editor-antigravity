import unittest
from unittest.mock import patch

from backend.contracts import EditDecision, EditDecisionList
from backend.delivery_check import check_delivery


class DeliveryCheckTests(unittest.TestCase):
    def test_required_wearing_state_needs_stable_result_clip(self):
        evidence = {"status": "playback_reviewed", "observation": "稳定结果",
                    "selection": ["a.mov", 0, 80, 1], "event_ids": []}
        clip = EditDecision("s1", "a.mov", 0, 80, "立领结果", .9,
                            garment_id="上衣", garment_kind="single_item",
                            product_category="top", wearing_state="folded_collar",
                            visual_role="穿法结果", suggested_voiceover_cue="领型",
                            review_evidence=evidence)
        plan = EditDecisionList("delivery", "draft", [clip], version=3)
        with patch("backend.delivery_check.run_quality_gate",
                   return_value={"ready": True}), \
                patch("backend.delivery_check.load_plan", return_value=plan):
            report = check_delivery("plan.json", "sources", "review.json", {
                "上衣": {"minimum_seconds": 80,
                         "required_wearing_states": ["folded_collar", "stand_collar"]}
            })
        self.assertFalse(report["delivery_ready"])
        self.assertIn("上衣: wearing_state_missing: stand_collar", report["delivery_failures"])

    def test_duration_target_is_advisory_not_delivery_failure(self):
        evidence = {"status": "playback_reviewed", "observation": "简单款已确认",
                    "selection": ["a.mov", 0, 60, 1], "event_ids": []}
        clip = EditDecision("s1", "a.mov", 0, 60, "简单款", .9,
                            garment_id="上衣", wearing_state="normal",
                            review_evidence=evidence)
        plan = EditDecisionList("delivery", "draft", [clip], version=3)
        with patch("backend.delivery_check.run_quality_gate",
                   side_effect=[{"ready": True}, {"ready": True}]), \
                patch("backend.delivery_check.load_plan", return_value=plan):
            report = check_delivery("plan.json", "sources", "review.json", {
                "上衣": {"target_seconds": [80, 120]}
            })
        self.assertTrue(report["delivery_ready"])
        self.assertEqual(report["delivery_failures"], [])
        self.assertIn("上衣: 60.0s outside advisory 80–120s",
                      report["duration_advisories"])

    def test_legacy_minimum_is_advisory_for_old_requirement_files(self):
        evidence = {"status": "playback_reviewed", "observation": "有效内容已审",
                    "selection": ["a.mov", 0, 50, 1], "event_ids": []}
        clip = EditDecision("s1", "a.mov", 0, 50, "有效内容", .9,
                            garment_id="上衣", review_evidence=evidence)
        plan = EditDecisionList("delivery", "draft", [clip], version=3)
        with patch("backend.delivery_check.run_quality_gate",
                   return_value={"ready": True}), \
                patch("backend.delivery_check.load_plan", return_value=plan):
            report = check_delivery("plan.json", "sources", "review.json", {
                "上衣": {"minimum_seconds": 80}
            })
        self.assertTrue(report["delivery_ready"])
        self.assertIn("上衣: 50.0s below legacy advisory 80s",
                      report["duration_advisories"])

    def test_requirement_for_missing_garment_is_blocking(self):
        plan = EditDecisionList("delivery", "draft", [], version=4)
        with patch("backend.delivery_check.run_quality_gate",
                   return_value={"ready": True}), \
                patch("backend.delivery_check.load_plan", return_value=plan):
            report = check_delivery("plan.json", "sources", "review.json", {
                "漏掉的上衣": {"minimum_seconds": 80}
            })
        self.assertIn("漏掉的上衣: garment_missing_from_plan",
                      report["delivery_failures"])
        self.assertFalse(report["delivery_ready"])


if __name__ == "__main__":
    unittest.main()
