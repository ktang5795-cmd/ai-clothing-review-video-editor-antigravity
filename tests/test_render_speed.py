"""A speed edit must consume only the selected source interval."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.media_probe import probe_media
from backend.render import RenderError, render_plan


def executable(name: str) -> str | None:
    bundled = Path("work/ffmpeg-tools/ffmpeg-9.0.2-essentials_build/bin") / f"{name}.exe"
    return shutil.which(name) or (str(bundled.resolve()) if bundled.is_file() else None)


class RenderSpeedTests(unittest.TestCase):
    @unittest.skipUnless(executable("ffmpeg") and executable("ffprobe"), "FFmpeg not installed")
    def test_two_times_speed_halves_selected_source_duration(self) -> None:
        ffmpeg, ffprobe = executable("ffmpeg"), executable("ffprobe")
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            folder = Path(directory)
            sources = folder / "sources"
            sources.mkdir()
            source = sources / "source.mp4"
            subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                            "-f", "lavfi", "-i", "testsrc=size=180x320:rate=30:duration=6",
                            "-c:v", "mpeg4", str(source)], check=True, timeout=30)
            plan = folder / "plan.json"
            plan.write_text(json.dumps({"task_id": "speed-test", "status": "draft",
                                        "decisions": [{"source_id": "s1", "source_file": "source.mp4",
                                                       "start_time": 1, "end_time": 5,
                                                       "reason": "test", "confidence": 1,
                                                       "playback_rate": 2}]}), encoding="utf-8")
            output = render_plan(plan, sources, folder / "preview.mp4", ffmpeg, ffprobe,
                                 height=320)
            self.assertAlmostEqual(probe_media(output, ffprobe).duration_seconds, 2, delta=0.2)

            nested_output = sources / "results" / "preview.mp4"
            render_plan(plan, sources, nested_output, ffmpeg, ffprobe, height=320)
            self.assertTrue(nested_output.is_file())
            with self.assertRaises(RenderError):
                render_plan(plan, sources, nested_output, ffmpeg, ffprobe,
                            height=320, force=True)
            with self.assertRaises(RenderError):
                render_plan(plan, sources, source, ffmpeg, ffprobe,
                            height=320, force=True)


if __name__ == "__main__":
    unittest.main()
