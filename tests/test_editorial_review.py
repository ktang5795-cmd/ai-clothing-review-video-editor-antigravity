import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

from backend.contracts import EditDecision, EditDecisionList
from backend.editorial_review import review_findings
from backend.render import render_plan, RenderError


class EditorialReviewTests(unittest.TestCase):
    def setUp(self):
        self.clip = EditDecision('s1', 'a.mov', 94, 99, '活动测试', .9,
            review_evidence={'selection': ['a.mov', 94, 99, 1],
                             'status': 'sampled', 'observation': '下蹲至起身',
                             'event_ids': ['squat']})
        self.ledger = {'events': [{'id': 'squat', 'source_file': 'a.mov',
            'start_time': 94, 'end_time': 99, 'required': True, 'reason': '完整活动动作'}],
            'rejected_ranges': [{'source_file': 'a.mov', 'start_time': 103,
                                 'end_time': 109, 'reason': '整理吊牌'}]}

    def codes(self, clip):
        return {x['code'] for x in review_findings(EditDecisionList('test', 'draft', [clip]), self.ledger)}

    def test_sampled_is_not_playback_approval(self):
        self.assertEqual(self.codes(self.clip), {'playback_pending'})

    def test_changed_speed_invalidates_observation(self):
        self.assertIn('stale_evidence', self.codes(replace(self.clip, playback_rate=2)))

    def test_role_text_cannot_claim_absent_action(self):
        evidence = {**self.clip.review_evidence, 'selection': ['a.mov', 73, 91, 1]}
        codes = self.codes(replace(self.clip, start_time=73, end_time=91, review_evidence=evidence))
        self.assertIn('invalid_event_claim', codes)
        self.assertIn('missing_required_action', codes)

    def test_fast_filler_still_rejected(self):
        self.assertIn('rejected_overlap', self.codes(replace(self.clip,
                      start_time=103, end_time=109, playback_rate=4)))

    def test_overview_rejection_does_not_ban_body_evidence(self):
        self.ledger['rejected_ranges'] = [{'source_file': 'a.mov', 'start_time': 94,
            'end_time': 99, 'reason': '总览眼神不佳', 'timeline_section': 'opening_overview'}]
        self.assertNotIn('rejected_overlap', self.codes(self.clip))
        self.assertIn('rejected_overlap', self.codes(replace(self.clip, timeline_section='opening_overview')))

    def test_overview_does_not_fulfil_body_action(self):
        self.assertIn('missing_required_action', self.codes(replace(self.clip, timeline_section='opening_overview')))

    def test_partial_action_cannot_satisfy_requirement(self):
        evidence = {**self.clip.review_evidence, 'selection': ['a.mov', 95, 99, 1]}
        self.assertIn('invalid_event_claim', self.codes(replace(self.clip, start_time=95, review_evidence=evidence)))

    def test_invalid_ranges_fail_closed(self):
        self.ledger['rejected_ranges'][0]['end_time'] = float('nan')
        self.assertEqual(self.codes(self.clip), {'invalid_ledger'})

    def test_render_blocks_rejected_range_before_encoding(self):
        clip = replace(self.clip, start_time=103, end_time=109)
        self.assert_render_blocked(EditDecisionList('test', 'draft', [clip]), True)

    def test_approved_cannot_omit_ledger(self):
        self.assert_render_blocked(EditDecisionList('test', 'approved', [self.clip]), False)

    def test_approved_requires_playback_review(self):
        self.assert_render_blocked(EditDecisionList('test', 'approved', [self.clip]), True)

    def assert_render_blocked(self, plan, with_ledger):
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            folder = Path(directory)
            ledger_path = folder / 'review.json'
            ledger_path.write_text(json.dumps(self.ledger), encoding='utf-8')
            with patch('backend.render.load_plan', return_value=plan), \
                    patch('backend.render.validate_plan'), patch('backend.render._run') as run:
                with self.assertRaises(RenderError):
                    render_plan(folder / 'plan.json', folder / 'sources', folder / 'out.mp4',
                                review_path=ledger_path if with_ledger else None)
                run.assert_not_called()
