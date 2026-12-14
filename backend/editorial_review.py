"""Check a manually observed source ledger against an exact edit plan.

This validates evidence bookkeeping, not whether an action looks good.
Rejected ranges apply regardless of playback speed or the EDL's role label.
"""
from __future__ import annotations

import math
from backend.planning import SECTION_ORDER


def review_findings(plan, ledger: dict) -> list[dict]:
    findings = []

    def note(code, message):
        findings.append({'code': code, 'message': message})

    events = ledger.get('events', [])
    rejected = ledger.get('rejected_ranges', [])
    uncertain = ledger.get('uncertain_ranges', [])
    if not all(isinstance(items, list) for items in (events, rejected, uncertain)):
        return [{'code': 'invalid_ledger', 'message': '动作与弃选区间必须是列表'}]
    ids = set()
    for entry in events + rejected + uncertain:
        if not isinstance(entry, dict):
            return [{'code': 'invalid_ledger', 'message': '区间必须是对象'}]
        if entry.get('timeline_section') is not None and entry['timeline_section'] not in SECTION_ORDER:
            return [{'code': 'invalid_ledger', 'message': '区间章节无效'}]
        start, end = entry.get('start_time'), entry.get('end_time')
        if (not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in (start, end))
                or start < 0 or end <= start
                or not isinstance(entry.get('source_file'), str)
                or not entry.get('reason')):
            return [{'code': 'invalid_ledger', 'message': '区间缺少有效时间、文件或观察原因'}]
        if entry in events:
            if not isinstance(entry.get('id'), str) or not entry['id'] or entry['id'] in ids:
                return [{'code': 'invalid_ledger', 'message': '动作编号缺失或重复'}]
            ids.add(entry['id'])

    covered = set()
    for index, clip in enumerate(plan.decisions, 1):
        for pending in uncertain:
            if (pending.get('timeline_section') in (None, clip.timeline_section) and
                    clip.source_file == pending['source_file'] and
                    min(clip.end_time, pending['end_time']) - max(clip.start_time, pending['start_time']) > 0.001):
                note('selected_uncertain_range', f'第 {index} 段使用尚未理解或确认的画面：{pending["reason"]}')
        for bad in rejected:
            if (bad.get('timeline_section') in (None, clip.timeline_section) and
                    clip.source_file == bad['source_file'] and
                    min(clip.end_time, bad['end_time']) - max(clip.start_time, bad['start_time']) > 0.001):
                note('rejected_overlap', f'第 {index} 段含弃选区间：{bad["reason"]}')
        evidence = clip.review_evidence
        if not isinstance(evidence, dict):
            note('unreviewed_clip', f'第 {index} 段缺少精确区间的审片记录')
            continue
        expected = [clip.source_file, clip.start_time, clip.end_time, clip.playback_rate]
        if evidence.get('selection') != expected:
            note('stale_evidence', f'第 {index} 段时间或倍速已变，须重新审片')
            continue
        if evidence.get('crop') != clip.crop:
            note('stale_evidence', f'第 {index} 段裁切已变，须重新审片')
            continue
        if evidence.get('status') not in {'sampled', 'playback_reviewed'} or not evidence.get('observation'):
            note('unreviewed_clip', f'第 {index} 段缺少观察内容或有效审片状态')
            continue
        if evidence.get('status') != 'playback_reviewed':
            note('playback_pending', f'第 {index} 段已抽帧，尚待连续播放验收')
        claimed = evidence.get('event_ids', [])
        source_refs = evidence.get('source_event_ids', [])
        if not isinstance(source_refs, list) or not all(isinstance(x,str) and x for x in source_refs):
            note('invalid_event_claim', f'第 {index} 段源事件引用格式错误')
            continue
        if not isinstance(claimed, list) or not all(isinstance(x, str) for x in claimed):
            note('invalid_event_claim', f'第 {index} 段动作引用格式错误')
            continue
        for event_id in claimed:
            event = next((x for x in events if x['id'] == event_id), None)
            if (event is None or clip.source_file != event['source_file'] or
                    clip.start_time > event['start_time'] + 0.001 or
                    clip.end_time < event['end_time'] - 0.001):
                note('invalid_event_claim', f'第 {index} 段没有完整覆盖声称的动作 {event_id}')
            elif clip.timeline_section == 'garment_body':
                covered.add(event_id)
    for event in events:
        if ledger.get('schema_version')!=2 and event.get('required') and event['id'] not in covered:
            note('missing_required_action', f'缺少必须展示的动作：{event["id"]}')
    from backend.action_coverage import capacity_report
    findings.extend(capacity_report(plan, ledger)['findings'])
    return findings
