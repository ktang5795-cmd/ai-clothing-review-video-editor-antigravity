"""Synthetic media checks workflow mechanics, not clothing recognition."""
import json
import subprocess
import unittest
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.artifacts import read_json,write_json,digest_file
from backend.runtime_config import configured_tools
from backend.contracts import EditDecision
from backend.task_workflow import initialize,run_task
from backend.render import render_plan,RenderError
from backend import render as renderer

TOOLS=configured_tools()


@unittest.skipUnless(TOOLS['ffmpeg'] and TOOLS['ffprobe'],'FFmpeg runtime not configured')
class TaskWorkflowIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(dir=Path.cwd());self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.sources=self.base/'raw';self.sources.mkdir()
        self.out=self.base/"results' & 中文";self.task_path=self.out/'task.json'
        self.source=self.sources/'中文 sample.mov'
        subprocess.run([TOOLS['ffmpeg'],'-v','error','-f','lavfi','-i',
                        'testsrc=size=90x160:rate=30:duration=3','-c:v','mpeg4',str(self.source)],check=True,timeout=30)
        self.task=initialize(self.task_path,self.sources,self.out)
        self.task.update(profile='preview',episode_scope={'title':False,'opening_overview':False,'baseline':False,'reason':'测试仅正文'},
                         body_order=['G1','G2'],garments=[],diagnostic_permission={
                             'task_id':self.task['task_id'],'reason':'仅验证合成图案的流程与缓存，不验收画面',
                             'allowed_findings':['playback_pending']})
        stages=['intro','appearance_material','fit_function','side_back','beauty_ending','beauty_ending']
        for gid in self.task['body_order']:
            ds=[];events=[]
            for i,stage in enumerate(stages):
                a,b=i*.5,(i+1)*.5;eid=f'{gid}-e{i}';topic=f'topic-{i}'
                ds.append(asdict(EditDecision('s',self.source.name,a,b,'synthetic mechanical test',.5,
                    garment_id=gid,garment_kind='single_item',product_category='top',
                    shot_scale='full_body' if i in [3,5] else 'half_body',editorial_stage=stage,
                    visual_role='synthetic',suggested_voiceover_cue='synthetic',display_order=i,
                    topic_id=topic,action_phase='beauty' if stage=='beauty_ending' else 'demonstration',
                    review_evidence={'selection':[self.source.name,a,b,1],'status':'sampled','observation':'合成测试图案，无视觉验收','event_ids':[], 'source_event_ids':[eid]})))
                events.append({'id':eid,'garment_id':gid,'source_file':self.source.name,'start_time':a,'end_time':b,
                    'topic_id':topic,'product_part':'test','purpose':'test','action':'test','before_state':'a','after_state':'b',
                    'observation':'人工构造测试输入，非视频语义结论','reason':'synthetic','required':i==1,
                    'required_reason':'测试源动作覆盖','result_ranges':[[b-.1,b]]})
            write_json(self.out/f'{gid}-plan.json',{'task_id':'synthetic','status':'draft','version':3,'decisions':ds})
            write_json(self.out/f'{gid}-ledger.json',{'schema_version':2,'events':events,'rejected_ranges':[],'uncertain_ranges':[]})
            self.task['garments'].append({'garment_id':gid,'source_hints':[self.source.name],
                    'plan':f'{gid}-plan.json','ledger':f'{gid}-ledger.json','requirements':{'required_topics':['topic-1','topic-2']}})
        write_json(self.task_path,self.task)

    def run_task(self):
        return run_task(self.task_path,render=True,ffmpeg=TOOLS['ffmpeg'],ffprobe=TOOLS['ffprobe'])

    def review(self,state,gid):
        s=state['garments'][gid]
        write_json(self.out/'reviews'/f'{gid}.json',{'input_sha256':s['input_sha256'],'output_sha256':s['video_sha256'],
                   'method':'sampled','observation':'测试审片数据绑定，不声明真实视觉审片','issues':[]})

    def test_resume_review_gate_and_selective_reencoding(self):
        initial=run_task(self.task_path,render=True,ffmpeg=TOOLS['ffmpeg'],ffprobe=TOOLS['ffprobe'],garments={'G1'})
        self.assertEqual(initial['garments']['G1']['status'],'output_review_needed')
        self.assertEqual(initial['garments']['G2']['status'],'render_needed')
        self.assertEqual(initial['rule_context']['status'],'prepared_not_read_or_applied')
        self.assertTrue((self.out/initial['rule_context']['report']).is_file())
        self.assertTrue(initial['editorial_reminders'])
        first=self.run_task()
        self.assertNotIn('episode',first)
        for gid in ['G1','G2']:
            self.assertEqual(first['garments'][gid]['status'],'output_review_needed');self.review(first,gid)
        second=self.run_task();self.assertIn('episode',second);self.assertFalse(second['episode']['ready'])
        g2file=self.out/second['garments']['G2']['video'];g2hash=digest_file(g2file)
        self.assertEqual(read_json(g2file.with_suffix('.render.json'))['cache_hits'],6)
        plan=read_json(self.out/'G1-plan.json');c=plan['decisions'][-1];c['end_time']=2.9;c['review_evidence']['selection'][2]=2.9
        write_json(self.out/'G1-plan.json',plan)
        third=self.run_task()
        self.assertNotIn('episode',third)
        self.assertEqual(third['garments']['G1']['status'],'output_review_needed')
        self.assertEqual(third['garments']['G2']['video_sha256'],g2hash)
        f=self.out/third['garments']['G1']['video']
        self.assertEqual(read_json(f.with_suffix('.render.json'))['cache_hits'],5)
        self.assertEqual(digest_file(self.source),self.task['source_inventory'][0]['sha256'])
        (self.sources/'added.mov').write_bytes(b'new source')
        changed=self.run_task()
        self.assertEqual(changed['status'],'sources_changed_requires_reanalysis');self.assertNotIn('episode',changed)

    def test_interrupted_encode_recovers_completed_cached_clip(self):
        original=renderer._run;failed=False
        def fail_second(command,stage):
            nonlocal failed
            if stage=='第 2 段编码' and not failed:
                failed=True;raise RenderError('模拟编码中断')
            return original(command,stage)
        self.task['body_order']=['G1'];self.task['garments']=self.task['garments'][:1];write_json(self.task_path,self.task)
        with patch('backend.render._run',side_effect=fail_second):
            first=self.run_task()
        self.assertIn('模拟编码中断',first['garments']['G1']['error'])
        recovered=self.run_task();f=self.out/recovered['garments']['G1']['video']
        self.assertEqual(read_json(f.with_suffix('.render.json'))['cache_hits'],1)
        self.assertFalse(list((self.out/'garments'/'.render-cache').glob('*.partial.mp4')))

    def test_known_output_problem_blocks_assembly_and_maps_to_source(self):
        state=self.run_task()
        for gid in ['G1','G2']:self.review(state,gid)
        p=self.out/'reviews'/'G1.json';r=read_json(p);r['issues']=[{'output_range':[.6,.8],'reason':'测试已知问题'}];write_json(p,r)
        state=self.run_task()
        self.assertNotIn('episode',state);self.assertEqual(state['garments']['G1']['status'],'revision_needed')
        queue=read_json(self.out/'reports'/'G1-revision-queue.json')
        self.assertEqual(queue[0]['source_links'][0]['source_file'],self.source.name)
        self.assertEqual(queue[0]['mapping'],'rendered_timeline')

    def test_single_diagnostic_does_not_need_episode_waiver(self):
        self.task['diagnostic_permission']=None;write_json(self.task_path,self.task)
        state=self.run_task()
        self.assertIn('video',state['garments']['G1']);self.assertFalse(state['garments']['G1']['ready'])
        for gid in ['G1','G2']:self.review(state,gid)
        state=self.run_task();self.assertNotIn('episode',state)

    def test_unified_hd_profile_is_source_rendered_and_not_lossless(self):
        output=self.out/'quality'/'hd.mp4';cache=output.parent/'cache'
        plan=read_json(self.out/'G1-plan.json');plan['decisions']=plan['decisions'][:1];write_json(self.out/'short-plan.json',plan)
        render_plan(self.out/'short-plan.json',self.sources,output,TOOLS['ffmpeg'],TOOLS['ffprobe'],profile='hd',cache_dir=cache)
        report=read_json(output.with_suffix('.render.json'))
        self.assertEqual(report['dimensions'],[1080,1920]);self.assertEqual(report['profile']['crf'],16)
        self.assertFalse(report['lossless']);self.assertFalse(report['visual_approval'])

    def test_rendered_timeline_preserves_explicit_overview_order(self):
        plan=read_json(self.out/'G1-plan.json');plan['decisions']=plan['decisions'][:2]
        for i,c in enumerate(plan['decisions']):
            c.update(timeline_section='opening_overview',garment_id='A' if i==0 else 'B')
        plan['opening_overview']={'enabled':True,'garment_order':['B','A']}
        p=self.out/'overview.json';write_json(p,plan);f=self.out/'overview'/'preview.mp4'
        render_plan(p,self.sources,f,TOOLS['ffmpeg'],TOOLS['ffprobe'],height=320)
        self.assertEqual([c['garment_id'] for c in read_json(f.with_suffix('.render.json'))['timeline']],['B','A'])
