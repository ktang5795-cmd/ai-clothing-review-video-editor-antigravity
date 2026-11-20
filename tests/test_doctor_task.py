"""A new computer must detect task-specific input and output failures early."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from backend.doctor import task_preflight


class TaskPreflightTests(unittest.TestCase):
    def test_result_video_does_not_count_as_raw_source(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            result = root / "03_剪辑结果"
            result.mkdir()
            (result / "old-preview.mp4").write_bytes(b"placeholder")
            report = task_preflight(root, result, "ffprobe")
            self.assertFalse(report["ready"])
            self.assertEqual(report["source_count"], 0)

    def test_task_checks_raw_sample_and_scratch_write(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "short-retake.mov").write_bytes(b"placeholder")
            output = root / "03_剪辑结果"
            with patch("backend.doctor.probe_media", return_value=SimpleNamespace(
                    duration_seconds=12.5, width=1080, height=1920)):
                report = task_preflight(root, output, "ffprobe")
            self.assertTrue(report["ready"])
            self.assertEqual(report["source_count"], 1)
            self.assertEqual(report["sample"]["duration_seconds"], 12.5)
            self.assertFalse(list(output.glob("editor-write-check-*")))

    def test_unwritable_output_is_reported(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "raw.mp4").write_bytes(b"placeholder")
            output = root / "not-a-directory"
            output.write_text("occupied", encoding="utf-8")
            with patch("backend.doctor.probe_media", return_value=SimpleNamespace(
                    duration_seconds=1.0, width=1080, height=1920)):
                report = task_preflight(root, output, "ffprobe")
            self.assertFalse(report["ready"])
            self.assertTrue(any("输出目录" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
