from pathlib import Path
import unittest

from backend.media_probe import MediaProbeError, _frame_rate, probe_media


class MediaProbeTests(unittest.TestCase):
    def test_frame_rate_parses_fraction(self) -> None:
        self.assertAlmostEqual(_frame_rate("30000/1001"), 29.97003, places=4)

    def test_frame_rate_handles_invalid_value(self) -> None:
        self.assertIsNone(_frame_rate("0/0"))
        self.assertIsNone(_frame_rate("not-a-rate"))

    def test_missing_file_is_reported_before_ffprobe(self) -> None:
        with self.assertRaisesRegex(MediaProbeError, "文件不存在"):
            probe_media(Path("missing-video.mov"))
