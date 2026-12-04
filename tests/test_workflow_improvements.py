import json
import unittest
from dataclasses import replace,asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend.contracts import EditDecision,EditDecisionList
from backend.planning import validate_scope,PlanError
from backend.plan_audit import audit_plan
from backend.action_coverage import capacity_report
from backend.editorial_review import review_findings
from backend.revision_queue import revision_queue,join_report
from backend.review_benchmark import evaluate
from backend.task_workflow import diagnostic_allowed,local


def event(eid='e',gid='G1',a=0,b=4,topic='waist'):
    return {'id':eid,'garment_id':gid,'source_file':'a.mov','start_time':a,'end_time':b,
            'topic_id':topic,'product_part':'waist','purpose':'展示腰部空间','action':'拉开并恢复',
            'before_state':'未拉开','after_state':'恢复','observation':'测试源画面说明',
            'reason':'独立源事件','required':True,'required_reason':'完整说明宽松','result_ranges':[[b-1,b]]}


def clip(a=0,b=4,gid='G1',topic='waist',refs=None):
    return EditDecision('s','a.mov',a,b,'test',.8,garment_id=gid,topic_id=topic,action_phase='demonstration',
        review_evidence={'selection':['a.mov',a,b,1],'status':'sampled','observation':'test','event_ids':[],
                         'source_event_ids':refs or ['e']})


class WorkflowImprovementTests(unittest.TestCase):
    def test_body_only_scope_keeps_real_garment_failures(self):
        plan=EditDecisionList('t','draft',[clip()],episode_scope={'title':False,'opening_overview':False,'baseline':False,'reason':'本期明确仅正文'})
        codes={x['code'] for x in audit_plan(plan,reference_has_baseline=True)}
        self.assertFalse(codes & {'missing_title','missing_overview','garment_missing_from_overview','missing_baseline'})
        self.assertIn('missing_beauty_ending',codes)
        plan.decisions.append(replace(clip(),timeline_section='title'))
        self.assertIn('disabled_module_present',{x['code'] for x in audit_plan(plan)})

    def test_invalid_scope_cannot_disable_checks(self):
        for scope in [{'title':False},{'title':'false'},{'title':False,'reason':None},{'garment_body':False}]:
            with self.assertRaises(PlanError):validate_scope(scope)

    def test_wrong_product_and_wrong_topic_are_blocked(self):
        ledger={'schema_version':2,'events':[event()]}
        report=capacity_report(EditDecisionList('t','draft',[clip(gid='G2',topic='fabric')]),ledger)
        codes={x['code'] for x in report['findings']}
        self.assertTrue({'event_garment_mismatch','event_topic_mismatch','missing_required_action','missing_required_result'}<=codes)

    def test_split_operation_and_result_can_cover_source_event(self):
        p=EditDecisionList('t','draft',[clip(0,3),clip(3,4)])
        report=capacity_report(p,{'schema_version':2,'events':[event()]})
        self.assertEqual(report['findings'],[])
        self.assertNotIn('missing_required_action',{x['code'] for x in review_findings(p,{'schema_version':2,'events':[event()]})})
        shortened=EditDecisionList('t','draft',[clip(0,3)])
        self.assertIn('missing_required_result',{x['code'] for x in capacity_report(shortened,{'schema_version':2,'events':[event()]})['findings']})

    def test_long_pose_does_not_satisfy_missing_explanation_topic(self):
        p=EditDecisionList('t','draft',[replace(clip(),editorial_stage='beauty_ending')])
        other=event('sleeve','G1',5,8,'sleeve');other['required']=False
        report=capacity_report(p,{'schema_version':2,'events':[event(),other]}, {'G1':{'required_topics':['waist','sleeve']}})
        self.assertEqual(report['garments'][0]['missing_topics'],['sleeve','waist'])
        self.assertEqual(report['garments'][0]['explanation_seconds'],0)
        self.assertEqual(report['garments'][0]['candidate_source_seconds'],7)

    def test_revision_maps_speed_and_both_sides_of_cut(self):
        p=EditDecisionList('t','draft',[replace(clip(0,4),playback_rate=2),clip(8,10)])
        q=revision_queue(p,[{'output_range':[1.5,2.5],'reason':'切口不自然'}])[0]
        self.assertEqual([x['source_range'] for x in q['source_links']],[[3,4],[8,8.5]])
        self.assertEqual(q['affected_joins'],[0]);self.assertEqual(q['status'],'open')
        with self.assertRaises(ValueError):revision_queue(p,[{'output_range':[0,99],'reason':'bad'}])
        for invalid in [None,True,[True],[{'output_range':[0,float('nan')],'reason':'bad'}]]:
            with self.assertRaises(ValueError):revision_queue(p,invalid)

    def test_join_context_exposes_state_changes_without_visual_certification(self):
        p=EditDecisionList('t','draft',[replace(clip(),end_state='unfastened'),replace(clip(5,8),start_state='fastened',editorial_stage='beauty_ending')])
        r=join_report(p)[0]
        self.assertEqual(r['state_continuity'],'needs_context_check')
        self.assertEqual(r['priority'],'high');self.assertEqual(r['status'],'review_needed')

    def test_partial_source_reference_has_to_be_valid(self):
        c=clip();c.review_evidence['source_event_ids']='e'
        findings=review_findings(EditDecisionList('t','draft',[c]),{'schema_version':2,'events':[event()]})
        self.assertIn('invalid_event_claim',{f['code'] for f in findings})

    def test_diagnostic_permission_is_task_scoped_and_never_allows_waste(self):
        t={'task_id':'new','diagnostic_permission':{'task_id':'old','reason':'old permission','allowed_findings':['playback_pending']}}
        self.assertFalse(diagnostic_allowed(t,{'playback_pending'}))
        t['diagnostic_permission']['task_id']='new'
        self.assertTrue(diagnostic_allowed(t,{'playback_pending'}))
        self.assertFalse(diagnostic_allowed(t,{'rejected_overlap'}))

    def test_task_artifacts_cannot_escape_output_root(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError):local(Path(d),'../not-local.json')

    def test_benchmark_reports_misses_false_alarms_and_untested(self):
        cases=[{'case_id':'bad','split':'tuning','duration_seconds':10,'bad_ranges':[[2,4]]},
               {'case_id':'good','split':'holdout','duration_seconds':5,'bad_ranges':[]}]
        r=evaluate(cases,{'bad':{'method':'manual-test','flagged_ranges':[[3,5]]}})['results']
        self.assertEqual(r[0]['missed_bad_seconds'],1);self.assertEqual(r[0]['false_alarm_seconds'],1)
        self.assertEqual(r[1]['status'],'not_tested')
