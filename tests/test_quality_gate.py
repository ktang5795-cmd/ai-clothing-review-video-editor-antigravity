import unittest

from backend.quality_gate import classify_findings


class QualityGateTests(unittest.TestCase):
    def test_duration_findings_are_advisory(self) -> None:
        findings = [
            {"code": "single_item_too_short", "message": "short"},
            {"code": "outfit_set_too_short", "message": "short set"},
        ]
        result = classify_findings(findings, "episode", "approved")
        self.assertEqual([item["severity"] for item in result],
                         ["warning", "warning"])

    def test_episode_requires_overview_views_but_garment_scope_does_not(self):
        findings = [{"code": "missing_overview_view", "message": "缺半身"}]
        self.assertEqual(classify_findings(findings, "episode", "draft")[0]["severity"],
                         "blocker")
        self.assertEqual(classify_findings(findings, "garment", "draft")[0]["severity"],
                         "warning")

    def test_playback_pending_blocks_draft_and_approved_readiness(self):
        finding = [{"code": "playback_pending", "message": "待播放"}]
        self.assertEqual(classify_findings(finding, "garment", "draft")[0]["severity"],
                         "blocker")
        self.assertEqual(classify_findings(finding, "garment", "approved")[0]["severity"],
                         "blocker")

    def test_uncertain_selected_action_blocks_both_scopes(self):
        finding = [{"code": "selected_uncertain_range", "message": "动作含义未知"}]
        for scope in ("garment", "episode"):
            self.assertEqual(classify_findings(finding, scope, "draft")[0]["severity"], "blocker")

    def test_invalid_sequence_exception_blocks(self):
        finding = [{"code": "invalid_sequence_exception", "message": "顺序例外不适用"}]
        self.assertEqual(classify_findings(finding, "garment", "draft")[0]["severity"], "blocker")
