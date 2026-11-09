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

    def test_short_exception_requires_creator_reason(self):
        evidence = {"status": "playback_reviewed", "observation": "简单款已确认",
                    "selection": ["a.mov", 0, 60, 1], "event_ids": []}
        clip = EditDecision("s1", "a.mov", 0, 60, "简单款", .9,
                            garment_id="上衣", wearing_state="normal",
                            review_evidence=evidence)
        plan = EditDecisionList("delivery", "draft", [clip], version=3)
        with patch("backend.delivery_check.run_quality_gate",
                   side_effect=[{"ready": True}, {"ready": True}]), \
                patch("backend.delivery_check.load_plan", return_value=plan):
            missing = check_delivery("plan.json", "sources", "review.json", {
                "上衣": {"minimum_seconds": 60}
            })
            accepted = check_delivery("plan.json", "sources", "review.json", {
                "上衣": {"minimum_seconds": 60,
                         "creator_exception_reason": "创作者确认简单款60秒足够"}
            })
        self.assertIn("上衣: unexplained_short_exception", missing["delivery_failures"])
        self.assertTrue(accepted["delivery_ready"])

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
