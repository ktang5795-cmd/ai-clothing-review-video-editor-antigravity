"""Prepare local rule navigation and provenance, never visual approval."""
from copy import deepcopy
from pathlib import Path

from backend.artifacts import digest_file, read_json, write_json


RULE_FILES = (
    'AGENTS.md', '.agents/skills/clothing-review-video-editor/SKILL.md',
    'docs/one-pass-task-workflow.md', 'docs/feedback-learning-workflow.md',
    'docs/editorial-playbook.md', 'config/creator-editorial-profile.json',
    'docs/cases/index.json', 'docs/feedback/README.md',
    'docs/rules-consolidation.md', 'config/rule-application.example.json',
    'backend/action_coverage.py', 'backend/quality_gate.py',
    'backend/plan_audit.py', 'backend/pacing_audit.py',
    'backend/render.py', 'backend/task_workflow.py', 'backend/rule_context.py',
)


def prepare_rule_context(output: Path, task_id: str, *, repo: Path | None = None,
                         application_name: str = 'rule-application.json') -> dict:
    repo = repo or Path(__file__).resolve().parents[1]
    output = output.resolve()
    application = (output / application_name).resolve()
    if not application.is_relative_to(output) or application.suffix != '.json':
        raise ValueError('规则应用记录须为本期输出目录内的JSON')
    missing = [name for name in RULE_FILES if not (repo / name).is_file()]
    if missing:
        raise ValueError('规则执行入口缺文件，请同步完整仓库：' + ', '.join(missing))
    fingerprints = {name: digest_file(repo / name) for name in RULE_FILES}
    created = not application.exists()
    if created:
        record = deepcopy(read_json(repo / 'config/rule-application.example.json'))
        record.update(task_id=task_id, rule_files_sha256=fingerprints)
        # Preserve null commit/dirty fields; this function has not checked Git.
        write_json(application, record)
    else:
        record = read_json(application)
    if not isinstance(record, dict):
        raise ValueError('规则应用记录须为JSON对象；原记录未覆盖')
    baseline = record.get('rule_files_sha256', {})
    mismatches = [name for name, value in fingerprints.items()
                  if not isinstance(baseline, dict) or baseline.get(name) != value]
    context = {
        'task_id': task_id,
        'status': 'prepared_not_read_or_applied',
        'rule_files_sha256': fingerprints,
        'application_record': str(application.relative_to(output)),
        'application_created': created,
        'application_snapshot_mismatches': mismatches,
        'reading_order': [
            'AGENTS.md → 仓库技能 → 新一期或复盘任务流程',
            '本期事实与授权 → editorial-playbook及profile摘要 → 最新反馈索引',
            '归组后按品类/动作/穿法检索cases/index.json，必要时读引用证据',
        ],
        'checkpoints': [
            {'stage': 'source_events', 'rules': ['R02', 'R03', 'R06', 'R07'],
             'action': '实际核源动作、具体前后状态/结果、弃选和待判；关键目的不明先回查案例/源上下文'},
            {'stage': 'edl', 'rules': ['R03', 'R04', 'R05', 'R08', 'R09'],
             'action': '按讲解单元择优连续take，写必要对比及切口收益，候选与入稿容量分开'},
            {'stage': 'garment_review', 'rules': ['R06', 'R07', 'R08', 'R10'],
             'action': '检查实际段内及连接，处理pacing提示；记录真实证据，抽帧不等于连续播放'},
            {'stage': 'episode_and_learning', 'rules': ['R10', 'R11', 'R12'],
             'action': '逐款同标准后查跨款/首尾与交付；反馈后归并规则，保留首版和跨期验证状态'},
        ],
        'limit': '仅准备入口/指纹及空白记录，不自动检索画面、读取规则、填写应用结论或解除门禁',
    }
    write_json(output / 'reports' / 'rules-context.json', context)
    return context
