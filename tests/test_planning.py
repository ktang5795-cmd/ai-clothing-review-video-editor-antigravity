"""Plan validation keeps rendered excerpts inside the chosen source files."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.contracts import EditDecision, EditDecisionList, OpeningOverviewPlan
from backend.planning import PlanError, create_draft, ordered_decisions, resolve_source, validate_plan


class PlanningTests(unittest.TestCase):
    def test_rejects_parent_path_and_overlong_excerpt(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / "source.mov").touch()
            with self.assertRaisesRegex(PlanError, "相对路径"):
                resolve_source(root, "../other.mov")
            decision = EditDecision("s1", "source.mov", 3, 12, "展示侧面", 0.8)
            plan = EditDecisionList("test", "draft", [decision])
            with patch("backend.planning.probe_media") as probe:
                probe.return_value.duration_seconds = 10
                with self.assertRaisesRegex(PlanError, "超过素材时长"):
                    validate_plan(plan, root, "ffprobe")

    def test_user_overview_order_is_used_without_moving_body(self) -> None:
        items = [
            EditDecision("s1", "a.mov", 0, 2, "正文 A", .7, garment_id="A"),
            EditDecision("s2", "b.mov", 0, 1, "总览 B", .8, garment_id="B", timeline_section="opening_overview"),
            EditDecision("s1", "a.mov", 4, 5, "总览 A", .9, garment_id="A", timeline_section="opening_overview"),
        ]
        plan = EditDecisionList("test", "draft", items,
                                OpeningOverviewPlan(order_source="user", garment_order=["A", "B"]))
        self.assertEqual([d.reason for d in ordered_decisions(plan)],
                         ["总览 A", "总览 B", "正文 A"])

    def test_rejects_invalid_playback_rate(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / "source.mov").touch()
            for rate in (0, 9, float("nan")):
                decision = EditDecision("s1", "source.mov", 0, 2, "动作展示", .8,
                                        playback_rate=rate)
                with self.subTest(rate=rate), self.assertRaises(PlanError):
                    validate_plan(EditDecisionList("test", "draft", [decision]), root, "ffprobe")

    def test_baseline_stays_between_overview_and_body(self) -> None:
        items = [
            EditDecision("s1", "a.mov", 0, 2, "正文", .7),
            EditDecision("s2", "b.mov", 0, 2, "身材基线", .7, timeline_section="baseline"),
            EditDecision("s3", "c.mov", 0, 1, "总览", .8, timeline_section="opening_overview"),
        ]
        plan = EditDecisionList("test", "draft", items)
        self.assertEqual([d.reason for d in ordered_decisions(plan)],
                         ["总览", "身材基线", "正文"])

    def test_rejects_empty_wearing_state_and_invalid_category(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / "source.mov").touch()
            decision = EditDecision("s1", "source.mov", 0, 2, "展示", .8,
                                    wearing_state=" ")
            with patch("backend.planning.probe_media") as probe:
                probe.return_value.duration_seconds = 10
                with self.assertRaisesRegex(PlanError, "wearing_state"):
                    validate_plan(EditDecisionList("test", "draft", [decision]), root, "ffprobe")
            decision.wearing_state = "normal"
            decision.product_category = "coat"
            with self.assertRaisesRegex(PlanError, "product_category"):
                validate_plan(EditDecisionList("test", "draft", [decision]), root, "ffprobe")

    def test_new_draft_uses_current_schema_version(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / "source.mov").touch()
            with patch("backend.planning.media_info_dict", return_value={"duration_seconds": 10}):
                draft = create_draft(root, "new", "ffprobe")
        self.assertEqual(draft["version"], 4)


if __name__ == "__main__":
    unittest.main()
