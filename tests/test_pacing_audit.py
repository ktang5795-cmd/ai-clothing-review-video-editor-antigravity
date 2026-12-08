import unittest
from backend.contracts import EditDecision
from backend.pacing_audit import pacing_findings
from backend.quality_gate import classify_findings


def clip(start, end, topic='collar', stage='appearance_material', state='closed', file='a.mov'):
    return EditDecision(file, file, start, end, 'observed', .8, garment_id='G01',
                        editorial_stage=stage, topic_id=topic, wearing_state=state,
                        product_component='upper')


class PacingAuditTests(unittest.TestCase):
    def codes(self, clips):
        return {x['code'] for x in pacing_findings(clips)}

    def test_contiguous_bilateral_actions_are_not_a_short_cluster(self):
        self.assertNotIn('short_shot_cluster_review', self.codes([
            clip(0, 1.5, 'squat'), clip(1.5, 3, 'left'), clip(3, 5, 'right')]))

    def test_three_independent_short_shots_are_a_review_prompt(self):
        self.assertIn('short_shot_cluster_review', self.codes([
            clip(0, 2), clip(10, 12), clip(20, 22)]))

    def test_speed_change_does_not_merge_shots(self):
        cs = [clip(0, 2), clip(2, 4), clip(4, 6)]
        cs[1].playback_rate = 2
        self.assertIn('short_shot_cluster_review', self.codes(cs))

    def test_same_topic_return_is_flagged_but_state_change_is_not(self):
        self.assertIn('topic_return_review', self.codes([
            clip(0, 5), clip(10, 15, 'sleeve'), clip(20, 25)]))
        self.assertNotIn('topic_return_review', self.codes([
            clip(0, 5), clip(10, 15, 'sleeve'), clip(20, 25, state='open')]))

    def test_beauty_capacity_is_not_a_fixed_seconds_limit(self):
        self.assertIn('ending_capacity_review', self.codes([
            clip(0, 10), clip(20, 45, stage='beauty_ending')]))
        self.assertNotIn('ending_capacity_review', self.codes([
            clip(0, 150), clip(151, 281, stage='beauty_ending')]))

    def test_wearing_state_return_is_prompted_across_explanation_stages(self):
        self.assertIn('wearing_state_return_review', self.codes([
            clip(0, 5, state='inner'), clip(10, 15, state='cape'),
            clip(20, 25, stage='fit_function', state='inner')]))
        self.assertNotIn('wearing_state_return_review', self.codes([
            clip(0, 5, state='inner'), clip(10, 15, state='cape')]))

    def test_all_new_findings_stay_nonblocking(self):
        findings = pacing_findings([clip(0, 2), clip(10, 12, 'sleeve'), clip(20, 22),
                                   clip(30, 60, stage='beauty_ending')])
        self.assertTrue(findings)
        self.assertTrue(all(x['severity'] == 'warning'
                            for x in classify_findings(findings, 'episode', 'draft')))
