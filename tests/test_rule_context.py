import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.rule_context import prepare_rule_context
from backend.task_workflow import initialize


class RuleContextTests(unittest.TestCase):
    def test_task_initialization_provides_navigation_without_claiming_review(self):
        with TemporaryDirectory() as temp:
            root = Path(temp);sources=root/'raw';sources.mkdir()
            (sources/'clip.mov').write_bytes(b'inventory-only-fixture')
            out=root/'output';task_path=out/'task.json'
            initialize(task_path,sources,out)
            context=json.loads((out/'reports/rules-context.json').read_text(encoding='utf-8'))
            record=json.loads((out/'rule-application.json').read_text(encoding='utf-8'))
            self.assertEqual(context['status'],'prepared_not_read_or_applied')
            self.assertIn('docs/one-pass-task-workflow.md',context['rule_files_sha256'])
            self.assertIn('backend/pacing_audit.py',context['rule_files_sha256'])
            self.assertEqual(record['review_status']['normal_speed_continuous_playback'],'not_reviewed')
            self.assertEqual(record['milestone_checks']['before_selection'],'pending')

    def test_existing_observations_are_preserved_and_stale_rules_reported(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            prepare_rule_context(root,'episode')
            file=root/'rule-application.json'
            record=json.loads(file.read_text(encoding='utf-8'))
            record['applications'][0]['observed_action']='existing source observation'
            record['rule_files_sha256']['docs/editorial-playbook.md']='old-content-hash'
            file.write_text(json.dumps(record),encoding='utf-8');before=file.read_bytes()
            context=prepare_rule_context(root,'episode')
            self.assertEqual(before,file.read_bytes())
            self.assertFalse(context['application_created'])
            self.assertIn('docs/editorial-playbook.md',context['application_snapshot_mismatches'])

    def test_record_cannot_escape_task_output(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                prepare_rule_context(Path(temp)/'out','episode',application_name='../outside.json')

    def test_invalid_existing_record_is_reported_without_overwrite(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);file=root/'rule-application.json';file.write_text('[]',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'JSON对象'):
                prepare_rule_context(root,'episode')
            self.assertEqual(file.read_text(encoding='utf-8'),'[]')


if __name__ == '__main__':
    unittest.main()
