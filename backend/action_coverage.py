"""Source-observed action/topic coverage. Labels are not visual recognition."""
from __future__ import annotations

import math
from backend.planning import ordered_decisions


def source_refs(clip):
    evidence=clip.review_evidence or {}
    result=[]
    for field in ('event_ids','source_event_ids'):
        values=evidence.get(field,[])
        if not isinstance(values,list) or any(not isinstance(x,str) or not x for x in values):
            return []
        result.extend(values)
    return result


def union_seconds(ranges):
    merged = []
    for a, b in sorted(ranges):
        if b <= a:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return sum(b-a for a, b in merged)


def capacity_report(plan, ledger: dict, requirements: dict | None = None) -> dict:
    """Count independently observed candidate information, not just output length.

    V2 events require garment_id, topic_id, product_part, purpose, action,
    before_state, after_state, observation, and an explicit required boolean.
    required=True additionally needs required_reason. Result ranges come from
    source observation, before selection, and can be covered by several clips.
    """
    strict = ledger.get('schema_version') == 2
    findings, reports = [], []
    events = ledger.get('events', [])
    decisions = [c for c in ordered_decisions(plan) if c.timeline_section == 'garment_body']
    requirements = requirements or {}
    def note(code, message):
        findings.append({'code': code, 'message': message})
    if not isinstance(events, list):
        return {'garments': [], 'findings': [{'code': 'invalid_action_semantics', 'message': 'events 必须是列表'}]}
    if strict:
        ids={e.get('id') for e in events if isinstance(e,dict)}
        for c in decisions:
            refs=source_refs(c)
            if not c.topic_id or not c.action_phase or not refs or any(r not in ids for r in refs):
                note('invalid_action_semantics',f'{c.source_file} {c.start_time:g}s 缺源事件引用、主题或动作阶段')
    for e in events:
        if not isinstance(e, dict):
            note('invalid_action_semantics', '源事件必须是对象'); continue
        if strict:
            fields = ('id', 'garment_id', 'topic_id', 'product_part', 'purpose',
                      'action', 'before_state', 'after_state', 'observation')
            if any(not isinstance(e.get(k), str) or not e[k].strip() for k in fields) or \
                    type(e.get('required')) is not bool or \
                    (e.get('required') and (not isinstance(e.get('required_reason'),str) or not e['required_reason'].strip())):
                note('invalid_action_semantics', f'{e.get("id", "未知事件")} 缺少独立源动作语义或必需原因')
        gid = e.get('garment_id')
        a, b = e.get('start_time'), e.get('end_time')
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (a,b)) or not 0 <= a < b:
            note('invalid_action_semantics', f'{e.get("id")} 源事件区间无效'); continue
        matches = [c for c in decisions if c.source_file == e.get('source_file') and
                   min(b,c.end_time) > max(a,c.start_time) and (not gid or c.garment_id == gid) and
                   (not strict or e.get('id') in source_refs(c))]
        # Other products may share the source. Only an explicit event claim is a
        # wrong-product claim; an overlapping unrelated event is not proof of it.
        for c in decisions:
            if e.get('id') in source_refs(c):
                if gid and c.garment_id != gid:
                    note('event_garment_mismatch', f'{e["id"]} 属于 {gid}，却被 {c.garment_id} 声称使用')
                if e.get('topic_id') and c.topic_id and c.topic_id != e['topic_id']:
                    note('event_topic_mismatch', f'{e["id"]} 的源主题与 EDL 不同')
                if c.source_file != e.get('source_file') or min(b,c.end_time)<=max(a,c.start_time):
                    note('invalid_action_semantics',f'{e["id"]} 引用与实际来源区间不相交')
        if strict and e.get('required') and union_seconds([(max(a,c.start_time),min(b,c.end_time)) for c in matches])<b-a-.001:
            note('missing_required_action',f'{e["id"]} 独立源事件未被完整覆盖')
        result_ranges = e.get('result_ranges', [])
        if strict and e.get('required') and not result_ranges:
            note('invalid_action_semantics',f'{e.get("id")} 必需动作未登记必要结果区间')
        if not isinstance(result_ranges, list):
            note('invalid_action_semantics', f'{e.get("id")} result_ranges 必须是列表'); continue
        for rr in result_ranges:
            if not isinstance(rr, list) or len(rr) != 2 or not all(
                isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in rr
            ) or not a <= rr[0] < rr[1] <= b:
                note('invalid_action_semantics', f'{e.get("id")} 结果区间须位于源事件内部'); continue
            covered = union_seconds([(max(rr[0],c.start_time),min(rr[1],c.end_time)) for c in matches])
            if e.get('required') and covered < rr[1]-rr[0]-.001:
                note('missing_required_result', f'{e["id"]} 必需完成结果 {rr} 没有留全')
    gids = sorted({c.garment_id for c in decisions if c.garment_id} | set(requirements))
    for gid in gids:
        clips = [c for c in decisions if c.garment_id == gid]
        rows = []
        candidate_by_file, selected_by_file = {}, {}
        selected_topics = set()
        for e in events:
            if not isinstance(e, dict) or e.get('garment_id') != gid:
                continue
            a,b=e.get('start_time'),e.get('end_time')
            if not isinstance(a,(int,float)) or not isinstance(b,(int,float)) or not 0 <= a < b:
                continue
            ranges=[(max(a,c.start_time),min(b,c.end_time)) for c in clips if c.source_file==e['source_file'] and min(b,c.end_time)>max(a,c.start_time)]
            sec=union_seconds(ranges)
            topic=e.get('topic_id')
            if topic and any(c.editorial_stage in {'appearance_material','fit_function'} and
                             c.source_file==e['source_file'] and min(b,c.end_time)>max(a,c.start_time)
                             for c in clips): selected_topics.add(topic)
            candidate_by_file.setdefault(e['source_file'],[]).append((a,b))
            selected_by_file.setdefault(e['source_file'],[]).extend(ranges)
            rows.append({'event_id':e.get('id'),'topic_id':topic,'source_file':e['source_file'],
                         'source_range':[a,b],'selected_source_seconds':sec,'unselected_source_seconds':b-a-sec,
                         'disposition':'selected_full' if sec>=b-a-.001 else 'selected_partial' if sec else 'unselected_candidate'})
        wanted=requirements.get(gid,{}).get('required_topics',[])
        if not isinstance(wanted,list) or any(not isinstance(t,str) or not t for t in wanted):
            note('invalid_action_semantics',f'{gid} required_topics 须为非空主题字符串列表');wanted=[]
        missing=sorted(set(wanted)-selected_topics)
        for topic in missing: note('required_topic_missing',f'{gid} 缺少源事件支持的讲解主题：{topic}')
        explanation=[c for c in clips if c.editorial_stage in {'appearance_material','fit_function'}]
        reports.append({'garment_id':gid,'output_seconds':sum((c.end_time-c.start_time)/c.playback_rate for c in clips),
                        'explanation_seconds':sum((c.end_time-c.start_time)/c.playback_rate for c in explanation),
                        'candidate_source_seconds':sum(union_seconds(v) for v in candidate_by_file.values()),
                        'selected_candidate_source_seconds':sum(union_seconds(v) for v in selected_by_file.values()),
                        'selected_topics':sorted(selected_topics),'missing_topics':missing,'events':rows})
    if strict and events and not any(e.get('required') for e in events if isinstance(e,dict)):
        note('required_actions_not_identified','全部源事件均非必需：请核对是否漏标关键动作及完成结果；不自动把所有事件改为必需')
    return {'status':'bookkeeping_only_not_visual_approval','garments':reports,'findings':findings}
