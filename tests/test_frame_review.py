import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.frame_review import prepare


class FrameReviewTest(unittest.TestCase):
    def test_prepare_preserves_source_and_marks_page_unreviewed(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as folder:
            root = Path(folder)
            source = root / 'raw.MOV'
            source.write_bytes(b'original')
            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b'proxy')
            with patch('backend.frame_review.probe', return_value=(30.0, 40.0)), \
                    patch('backend.frame_review.subprocess.run', side_effect=fake_run):
                page = prepare(source, root / 'review', ffmpeg='ffmpeg', ffprobe='ffprobe', start=5, duration=20)
            meta = json.loads((page.parent / 'review_metadata.json').read_text(encoding='utf-8'))
            self.assertEqual(source.read_bytes(), b'original')
            self.assertEqual(meta['source_start'], 5)
            self.assertEqual(meta['duration'], 20)
            self.assertEqual(meta['review_status'], 'unreviewed')
            self.assertIn('pending_continuous_review', page.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
