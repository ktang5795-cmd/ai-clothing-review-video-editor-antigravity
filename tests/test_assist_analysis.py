"""Auxiliary analysis produces suggestions, never automatic edit decisions."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.assist_analysis import AssistAnalysisError, analyze, parse_auto_editor_v2, speech_timeline
from backend.contracts import MediaInfo


class AssistAnalysisTests(unittest.TestCase):
    def test_auto_editor_v2_is_converted_to_advisory_ranges(self) -> None:
        payload = {"version": "2", "source": "untrusted-other-file.mp4", "tb": "30/1",
                   "effects": [[], ["cut"], ["speed:2.0"]],
                   "clips": [[0, 30, 0], [30, 60, 1], [60, 120, 2]]}
        ranges = parse_auto_editor_v2(payload, duration=4)
        self.assertEqual([(item["start_time"], item["end_time"]) for item in ranges],
                         [(0, 1), (2, 4)])
        self.assertNotIn("source_file", ranges[0])

    def test_auto_editor_v2_rejects_out_of_bounds_clip(self) -> None:
        payload = {"version": "2", "tb": "30/1", "effects": [[]],
                   "clips": [[0, 300, 0]]}
        with self.assertRaises(AssistAnalysisError):
            parse_auto_editor_v2(payload, duration=2)

    def test_speech_requires_local_model_and_audio(self) -> None:
        self.assertEqual(speech_timeline(Path("missing.mov"), None, False)["status"],
                         "unavailable")
        self.assertEqual(speech_timeline(Path("missing.mov"), None, True)["status"],
                         "unavailable")
        self.assertEqual(speech_timeline(Path("missing.mov"), Path("missing-model"), True)["status"],
                         "error")

    def test_report_is_advisory_and_does_not_create_edit_decisions(self) -> None:
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            source = Path(directory) / "example.mp4"
            source.touch()
            with patch("backend.assist_analysis.probe_media") as probe, \
                 patch("backend.assist_analysis.scene_candidates") as scenes:
                probe.return_value = MediaInfo(10, 720, 1280, 30, False)
                scenes.return_value = {"status": "ok", "cut_times": [2.0]}
                result = analyze(source, kind="reference", ffmpeg="ffmpeg",
                                 ffprobe="ffprobe", components={"scenes"})
            self.assertTrue(result["advisory_only"])
            self.assertEqual(result["analysis"]["scenes"]["cut_times"], [2.0])
            self.assertNotIn("decisions", result)


if __name__ == "__main__":
    unittest.main()
