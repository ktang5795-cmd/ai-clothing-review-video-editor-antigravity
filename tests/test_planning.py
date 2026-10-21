"""Plan validation keeps rendered excerpts inside the chosen source files."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.contracts import EditDecision, EditDecisionList, OpeningOverviewPlan
from backend.planning import PlanError, ordered_decisions, resolve_source, validate_plan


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


if __name__ == "__main__":
    unittest.main()
