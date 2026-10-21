from pathlib import Path
import unittest
from unittest.mock import patch

from backend.media_probe import MediaProbeError, _frame_rate, probe_media
from backend.inventory import build_inventory
from backend.inventory import media_files
from backend.contact_sheet import sample_timestamps
from tempfile import TemporaryDirectory


class MediaProbeTests(unittest.TestCase):
    def test_recursive_media_files_keep_nested_sources(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            nested = root / "25号"
            nested.mkdir()
            (nested / "补拍.MOV").touch()
            (root / "说明.txt").touch()
            self.assertEqual([item.relative_to(root).as_posix() for item in media_files(root)],
                             ["25号/补拍.MOV"])

    def test_short_take_samples_include_later_seconds(self) -> None:
        points = sample_timestamps(12.9, 5)
        self.assertEqual(len(points), 5)
        self.assertGreater(points[-1], 10)

    def test_frame_rate_parses_fraction(self) -> None:
        self.assertAlmostEqual(_frame_rate("30000/1001"), 29.97003, places=4)

    def test_frame_rate_handles_invalid_value(self) -> None:
        self.assertIsNone(_frame_rate("0/0"))
        self.assertIsNone(_frame_rate("not-a-rate"))

    def test_missing_file_is_reported_before_ffprobe(self) -> None:
        with self.assertRaisesRegex(MediaProbeError, "文件不存在"):
            probe_media(Path("missing-video.mov"))

    def test_inventory_keeps_short_source_and_marks_pairing_unverified(self) -> None:
        with patch("backend.inventory.media_files", return_value=[Path("sources/short.mov")]):
            with patch("backend.inventory.media_info_dict") as media_info:
                media_info.side_effect = [
                    {"duration_seconds": 12.9},
                    {"duration_seconds": 500.0},
                ]
                result = build_inventory(Path("reference.mov"), Path("sources"), "ffprobe")
        self.assertEqual(result["short_source_count_under_30_seconds"], 1)
        self.assertFalse(result["pairing_verified"])
        self.assertEqual(result["source_count"], 1)
