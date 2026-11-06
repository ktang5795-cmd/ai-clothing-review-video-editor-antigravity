"""Section previews support fast visual iteration without touching the full cut."""

import unittest

from backend.contracts import EditDecision, EditDecisionList
from backend.render import RenderError, select_render_decisions, video_filter_chain


class RenderSelectionTests(unittest.TestCase):
    def test_selects_opening_only_in_timeline_order(self) -> None:
        plan = EditDecisionList("test", "draft", [
            EditDecision("a", "a.mov", 0, 1, "正文", .8),
            EditDecision("b", "b.mov", 0, 1, "总览", .8, timeline_section="opening_overview"),
            EditDecision("c", "c.mov", 0, 1, "开头", .8, timeline_section="title"),
        ])
        selected = select_render_decisions(plan, {"title", "opening_overview"})
        self.assertEqual([item.reason for item in selected], ["开头", "总览"])

    def test_rejects_empty_or_unknown_section(self) -> None:
        plan = EditDecisionList("test", "draft", [
            EditDecision("a", "a.mov", 0, 1, "正文", .8),
        ])
        with self.assertRaises(RenderError):
            select_render_decisions(plan, {"title"})
        with self.assertRaises(RenderError):
            select_render_decisions(plan, {"unknown"})

    def test_playback_rate_changes_video_timestamps(self) -> None:
        self.assertTrue(video_filter_chain(405, 720, 2.0).startswith(
            "setpts=(PTS-STARTPTS)/2.000000,"))


if __name__ == "__main__":
    unittest.main()
