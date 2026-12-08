"""Non-blocking quality checks for a voiceover-ready clothing review EDL.

These checks surface omissions for human review. They do not pretend to judge
whether a pose looks good or whether a physical action is cut at its boundary.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from backend.contracts import EditDecisionList
from backend.planning import load_plan, ordered_decisions, validate_scope
from backend.pacing_audit import pacing_findings


def audit_plan(plan: EditDecisionList, *, reference_overview_order: list[str] | None = None,
               reference_has_baseline: bool = False,
               long_clip_review_seconds: float = 20.0,
               overview_clip_review_seconds: float = 1.2) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []

    def note(code: str, message: str) -> None:
        findings.append({"code": code, "message": message})

    ordered = ordered_decisions(plan)
    scope = validate_scope(plan.episode_scope)
    for section in ('title', 'opening_overview', 'baseline'):
        if scope.get(section) is False and any(x.timeline_section == section for x in ordered):
            note('disabled_module_present', f'本期明确关闭 {section}，但计划仍包含该模块。')
    title = [item for item in ordered if item.timeline_section == "title"]
    overview = [item for item in ordered if item.timeline_section == "opening_overview"]
    baseline = [item for item in ordered if item.timeline_section == "baseline"]
    body = [item for item in ordered if item.timeline_section == "garment_body"]
    if not title and scope.get('title', True):
        note("missing_title", "缺少主题引入镜头；请对照参考成片开头。")
    if not overview and scope.get('opening_overview', True):
        note("missing_overview", "缺少独立的穿搭总览。")
    overview_groups: dict[str, list] = defaultdict(list)
    for item in overview:
        if item.garment_id:
            overview_groups[item.garment_id].append(item)
        duration = (item.end_time - item.start_time) / item.playback_rate
        if duration > overview_clip_review_seconds + 0.001:
            note("slow_overview_clip", f"{item.garment_id or item.source_file} 总览片段持续 {duration:.2f}s；对照参考成片检查是否拖慢快切节奏。")
        if duration < 0.5:
            note("flash_overview_clip", f"{item.garment_id or item.source_file} 总览片段仅 {duration:.2f}s；检查能否看清裤型。")
    for garment, items in overview_groups.items():
        scales = Counter(item.shot_scale for item in items)
        for scale, label in (("half_body", "半身"), ("full_body", "全身")):
            if scales[scale] != 1:
                note("missing_overview_view",
                     f"{garment} 总览应恰好有一段{label}约 0.6s；当前标记 {scales[scale]} 段。")
            else:
                selected = next(item for item in items if item.shot_scale == scale)
                seconds = (selected.end_time - selected.start_time) / selected.playback_rate
                if abs(seconds - 0.6) > 0.001:
                    note("overview_view_duration",
                         f"{garment} 的{label}总览为 {seconds:.2f}s；创作者要求每段 0.6s（30fps 为 18 帧）。")
    if scope.get('baseline', reference_has_baseline) and not baseline:
        note("missing_baseline", "参考成片有身材/腿型基线，但本计划没有；应补原素材或明确跳过，不能用其他镜头冒充。")
    if reference_overview_order is not None and scope.get('opening_overview', True):
        actual = [item.garment_id for item in overview]
        if actual != reference_overview_order:
            note("overview_order_mismatch", f"总览顺序与参考成片不一致：{actual}")

    groups: dict[str, list] = defaultdict(list)
    for item in body:
        if not item.garment_id:
            note("missing_garment_id", f"正文片段 {item.source_file} {item.start_time:g}s 缺少衣服标识。")
        else:
            groups[item.garment_id].append(item)
        if not item.visual_role or not item.suggested_voiceover_cue:
            note("missing_story_beat", f"正文片段 {item.source_file} {item.start_time:g}s 缺少画面职责或对应口播提示。")
        effective_seconds = (item.end_time - item.start_time) / item.playback_rate
        if effective_seconds > long_clip_review_seconds:
            note("long_clip_review", f"{item.garment_id or item.source_file} 的 {item.start_time:g}–{item.end_time:g}s 输出约 {effective_seconds:.1f}s，需逐秒检查静止、重复动作和切点。")

    stage_rank = {"intro": 0, "appearance_material": 1, "fit_function": 2,
                  "side_back": 3, "beauty_ending": 4}
    for garment, items in groups.items():
        categories = {item.product_category for item in items if item.product_category}
        if len(categories) > 1:
            note("inconsistent_product_category", f"{garment} 的售卖品类不一致：{sorted(categories)}")
        if plan.version >= 3 and not categories:
            note("product_category_required", f"{garment} 未标记售卖品类，无法按品类检查正文开头。")
        category = next(iter(categories)) if len(categories) == 1 else None
        expected_scale = ("half_body" if category == "top" else
                          "full_body" if category in {"trousers", "skirt", "dress", "outfit_set"} else None)
        intro = [item for item in items if item.editorial_stage == "intro"]
        if not intro:
            note("missing_garment_intro", f"{garment} 缺少正文开头的整体精华镜头。")
        elif len(intro) > 1:
            note("fragmented_garment_intro",
                 f"{garment} 的正文开头由 {len(intro)} 段组成；开头应只用一个连续精华片段，避免近远近切换。")
        elif intro[0].shot_scale is None:
            note("intro_scale_unlabeled", f"{garment} 的单段开头未标记 shot_scale，无法确认开头景别。")
        elif expected_scale and intro[0].shot_scale != expected_scale:
            note("intro_scale_mismatch",
                 f"{garment} 的正文开头标记为 {intro[0].shot_scale}，品类 {category} 应为 {expected_scale}。")

        ranked = [(item, stage_rank[item.editorial_stage]) for item in items
                  if item.editorial_stage in stage_rank]
        for index, (item, rank) in enumerate(ranked):
            previous_item, previous_rank = ranked[index - 1] if index else (None, None)
            mobility_exception = (
                item.sequence_exception == "mobility_after_side_back"
                and category == "trousers"
                and previous_item is not None
                and previous_item.editorial_stage == "side_back"
                and item.editorial_stage == "fit_function"
            )
            if item.sequence_exception is not None and not mobility_exception:
                note("invalid_sequence_exception",
                     f"{garment} 在 {item.source_file} {item.start_time:g}s 的顺序例外不适用；"
                     "仅裤子侧背之后的活动测试可显式使用 mobility_after_side_back。")
            if previous_rank is not None and rank < previous_rank:
                if not mobility_exception:
                    note("editorial_stage_backtrack",
                         f"{garment} 从 {previous_item.editorial_stage} 返回 {item.editorial_stage}；检查讲解主题是否倒退或摆拍后又讲解。")

        kinds = {item.garment_kind for item in items if item.garment_kind}
        if len(kinds) > 1:
            note("inconsistent_garment_kind", f"{garment} 的 garment_kind 不一致：{sorted(kinds)}")
        if plan.version >= 3 and not kinds:
            note("garment_kind_required", f"{garment} 未标记 garment_kind，无法执行容量提示、套装覆盖或过色规则。")
        if kinds == {"outfit_set"}:
            duration = sum((item.end_time - item.start_time) / item.playback_rate
                           for item in items)
            if duration < 90:
                note("outfit_set_too_short",
                     f"{garment} 正文约 {duration:.1f}s，低于套装90–120s容量参考；继续核对上下装信息是否完整，不能据此自动判废或塞镜头。")
            elif duration > 120:
                note("outfit_set_over_target",
                     f"{garment} 正文约 {duration:.1f}s，超过套装90–120s容量参考；有效独立内容可保留供创作者做减法，仅检查废片和同义重复。")
            explanation = [item for item in items
                           if item.editorial_stage in {"appearance_material", "fit_function"}]
            components = {item.product_component for item in explanation
                          if item.product_component in {"upper", "lower", "both"}}
            covered = {"upper", "lower"} if "both" in components else components
            missing = {"upper", "lower"} - covered
            if missing:
                labels = {"upper": "上装", "lower": "下装"}
                note("outfit_set_component_missing",
                     f"{garment} 缺少可配口播的{'、'.join(labels[x] for x in sorted(missing))}讲解画面。")
        elif kinds == {"single_item"}:
            duration = sum((item.end_time - item.start_time) / item.playback_rate
                           for item in items)
            if duration < 60:
                note("single_item_too_short",
                     f"{garment} 正文约 {duration:.1f}s，容量偏短；继续检查是否漏掉独立有效内容，但不以固定秒数判定不合格。")
            elif duration < 80:
                note("single_item_below_target",
                     f"{garment} 正文约 {duration:.1f}s，低于80–120s容量参考；核对信息覆盖和实际口播，不要求为秒数补片。")
            elif duration > 120:
                note("single_item_over_target",
                     f"{garment} 正文约 {duration:.1f}s，超过80–120s容量参考；独立有效内容可进入充分长版供创作者删减。")

        endings = [item for item in items if item.editorial_stage == "beauty_ending"]
        if not endings:
            note("missing_beauty_ending", f"{garment} 缺少讲解后的精美摆拍收尾。")
        else:
            ending_scales = {item.shot_scale for item in endings}
            if "half_body" not in ending_scales:
                note("ending_half_body_missing", f"{garment} 的精美收尾缺少半身展示。")
            if "full_body" not in ending_scales:
                note("ending_full_body_missing", f"{garment} 的精美收尾缺少全身展示；开头或总览不能抵扣。")

        by_source: dict[str, list] = defaultdict(list)
        for item in items:
            by_source[item.source_file].append(item)
        for source_file, source_items in by_source.items():
            source_items.sort(key=lambda item: (item.start_time, item.end_time))
            for previous, current in zip(source_items, source_items[1:]):
                overlap = min(previous.end_time, current.end_time) - max(previous.start_time, current.start_time)
                if overlap > 0.001:
                    note("overlapping_body_ranges",
                         f"{garment} 在 {source_file} 的 {previous.start_time:g}–{previous.end_time:g}s 与 "
                         f"{current.start_time:g}–{current.end_time:g}s 重叠 {overlap:.2f}s；检查是否重复动作。")
    for garment in groups:
        if garment not in overview_groups and scope.get('opening_overview', True):
            note("garment_missing_from_overview", f"{garment} 有正文，但总览没有对应镜头。")

    sequence = [item.garment_id for item in body]
    seen: set[str | None] = set()
    previous = None
    for garment in sequence:
        if garment != previous:
            if garment in seen:
                note("interleaved_garments", f"正文中的 {garment} 被其他衣服打断。")
                break
            seen.add(garment)
            previous = garment
    if len(groups) >= 3 and len(set(len(items) for items in groups.values())) == 1:
        count = len(next(iter(groups.values())))
        if count >= 3:
            note("uniform_clip_template", f"每件衣服恰好都选了 {count} 段；请确认不是按固定段数机械剪辑。")
    roles = Counter(item.visual_role for item in body)
    if roles.get("全身总结", 0) >= max(3, len(groups) // 2):
        note("generic_summary_fillers", "多件衣服用泛泛的全身站姿结尾；逐条核对是否对应尺码、裤长或真实优缺点。")
    findings.extend(pacing_findings(ordered))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="对静音剪辑计划做非阻断质量复盘")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--reference-overview-order", help="JSON 数组，按参考成片总览顺序填写 garment_id")
    parser.add_argument("--reference-has-baseline", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    order = json.loads(args.reference_overview_order) if args.reference_overview_order else None
    if order is not None and (not isinstance(order, list) or not all(isinstance(x, str) for x in order)):
        parser.error("--reference-overview-order 必须是字符串 JSON 数组")
    findings = audit_plan(load_plan(args.plan), reference_overview_order=order,
                          reference_has_baseline=args.reference_has_baseline)
    payload = {"plan": str(args.plan), "finding_count": len(findings), "findings": findings}
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
