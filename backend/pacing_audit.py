"""Review prompts for annotated EDL pacing; never a visual verdict or auto-trim."""
from collections import defaultdict


def pacing_findings(ordered):
    groups = defaultdict(list)
    for clip in ordered:
        if clip.timeline_section == 'garment_body':
            groups[clip.garment_id].append(clip)
    findings = []
    for garment, clips in groups.items():
        seconds = lambda c: (c.end_time - c.start_time) / c.playback_rate
        explanation = sum(seconds(c) for c in clips if c.editorial_stage in
                          {'appearance_material', 'fit_function'})
        ending = sum(seconds(c) for c in clips if c.editorial_stage == 'beauty_ending')
        if explanation > 0 and ending > explanation:
            findings.append({'code': 'ending_capacity_review', 'message':
                f'{garment} 精美结尾 {ending:.1f}s 多于细节/功能 {explanation:.1f}s；'
                '核对是否有真实总结口播用途。优选正文，其他干净候选留备选；不能据此自动裁切或设时长上限。'})
        # Adjacent source intervals at the same speed are one physical shot even
        # when action/topic labels differ. Do not penalize a complete multi-part action.
        runs = []
        for c in clips:
            if runs:
                prev = runs[-1][-1]
                adjacent = (prev.source_file == c.source_file and
                            abs(prev.end_time - c.start_time) < 1e-6 and
                            abs(prev.playback_rate - c.playback_rate) < 1e-6)
            else:
                adjacent = False
            if adjacent:
                runs[-1].append(c)
            else:
                runs.append([c])
        streak = 0
        for run in runs:
            streak = streak + 1 if sum(seconds(c) for c in run) < 3 else 0
            if streak == 3:
                findings.append({'code': 'short_shot_cluster_review', 'message':
                    f'{garment} 有连续三个不足3秒的独立镜头；逐切口检查新增信息、动作结果与景别，'
                    '这是定位提示，不能按最短秒数强行延长、合并废片或判不合格。'})
        last_key = None
        seen = set()
        reported = set()
        last_state = None
        seen_states = set()
        reported_states = set()
        for c in clips:
            if c.editorial_stage in {'appearance_material', 'fit_function', 'side_back'} and c.wearing_state:
                state = c.wearing_state
                if state != last_state and state in seen_states and state not in reported_states:
                    findings.append({'code': 'wearing_state_return_review', 'message':
                        f'{garment} 讲解/侧背再次回到 {state} 穿法；核对是否为必要对比，'
                        '或阶段排序拆散了同一穿法的信息。仅提示复查，不自动重排或放宽阶段门禁。'})
                    reported_states.add(state)
                seen_states.add(state)
                last_state = state
            if c.editorial_stage not in {'appearance_material', 'fit_function'} or not c.topic_id:
                last_key = None
                continue
            key = (c.editorial_stage, c.wearing_state, c.product_component, c.topic_id)
            if key != last_key and key in seen and key not in reported:
                findings.append({'code': 'topic_return_review', 'message':
                    f'{garment} 在 {c.wearing_state or "未标穿法"} 的 {c.editorial_stage} '
                    f'再次回到 {c.topic_id}；核对是否有独立新信息、必要结果，或应合并同主题。'
                    '标签不能证明语义重复，合法对比与不同测试结果可保留。'})
                reported.add(key)
            seen.add(key)
            last_key = key
    return findings
