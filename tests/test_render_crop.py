import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
from backend.contracts import EditDecision, EditDecisionList
from backend.planning import validate_plan, PlanError
from backend.render import video_filter_chain
from backend.editorial_review import review_findings

class CropTests(unittest.TestCase):
    def test_source_bounds_and_integer_only(self):
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'a.mp4').touch()
            c=EditDecision('a','a.mp4',0,1,'test',.8)
            with patch('backend.planning.probe_media',return_value=SimpleNamespace(duration_seconds=2,width=1080,height=1920)):
                c.crop={'x':200,'y':800,'width':600,'height':1080}
                validate_plan(EditDecisionList('x','draft',[c]),root,'ffprobe')
                for box in [dict(x=600,y=800,width=600,height=1080),dict(x=1,y=0,width=600,height=1080),dict(x='0;bad',y=0,width=600,height=1080)]:
                    c.crop=box
                    with self.assertRaises(PlanError):validate_plan(EditDecisionList('x','draft',[c]),root,'ffprobe')

    def test_crop_precedes_scaling_and_speed(self):
        box=dict(x=200,y=800,width=600,height=1080)
        chain=video_filter_chain(1080,1920,1.25,box)
        self.assertTrue(chain.startswith('crop=600:1080:200:800,setpts='))
        self.assertIn('/1.250000',chain)
        self.assertFalse(video_filter_chain(1080,1920,1).startswith('crop='))

    def test_changed_crop_invalidates_source_evidence(self):
        c=EditDecision('a','a.mp4',0,1,'test',.8,crop=dict(x=200,y=800,width=600,height=1080),review_evidence={'selection':['a.mp4',0,1,1],'status':'sampled','observation':'actual source observed'})
        result=review_findings(EditDecisionList('x','draft',[c]),{})
        self.assertIn('stale_evidence',{x['code'] for x in result})
