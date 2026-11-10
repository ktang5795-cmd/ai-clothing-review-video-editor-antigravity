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

    def test_playback_pending_blocks_only_after_approval(self):
        finding = [{"code": "playback_pending", "message": "待播放"}]
        self.assertEqual(classify_findings(finding, "garment", "draft")[0]["severity"],
                         "warning")
        self.assertEqual(classify_findings(finding, "garment", "approved")[0]["severity"],
                         "blocker")
