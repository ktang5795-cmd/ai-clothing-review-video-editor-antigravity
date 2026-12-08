"""CRF0 preserves filtered pixels; this does not claim source byte identity."""
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.render import render_plan,video_filter_chain
from backend.runtime_config import configured_tools

TOOLS=configured_tools()

@unittest.skipUnless(TOOLS['ffmpeg'] and TOOLS['ffprobe'],'FFmpeg unavailable')
class LosslessEncodingTests(unittest.TestCase):
    def test_lossless_profile_matches_filtered_reference_frames(self):
        ff,fp=TOOLS['ffmpeg'],TOOLS['ffprobe']
        def run(args):
            return subprocess.run([str(ff),'-v','error',*map(str,args)],capture_output=True,check=True,timeout=60).stdout
        def hashes(data):
            return [line.split(',')[-1].strip() for line in data.decode().splitlines() if not line.startswith('#') and line.strip()]
        with TemporaryDirectory(dir=Path.cwd()) as td:
            root=Path(td);raw=root/'raw';raw.mkdir();src=raw/'pattern.mkv'
            run(['-f','lavfi','-i','testsrc2=size=180x320:rate=30:duration=3','-c:v','ffv1',src])
            plan=root/'plan.json';plan.write_text(json.dumps({'task_id':'pixel-test','status':'draft','decisions':[{'source_id':'s','source_file':src.name,'start_time':.5,'end_time':1.5,'reason':'pixel preservation check','confidence':1}]}),encoding='utf-8')
            out=root/'lossless.mp4'
            render_plan(plan,raw,out,ff,fp,height=320,profile='lossless_1080')
            expected=hashes(run(['-ss','0.500','-t','1','-i',src,'-an','-vf',video_filter_chain(180,320,1),'-f','framemd5','-']))
            actual=hashes(run(['-i',out,'-an','-f','framemd5','-']))
            self.assertEqual(len(actual),30)
            self.assertEqual(actual,expected)
