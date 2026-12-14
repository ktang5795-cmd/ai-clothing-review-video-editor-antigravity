"""Editable local EDL files and validation before any FFmpeg work."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict
from pathlib import Path

from backend.contracts import EditDecision, EditDecisionList, OpeningOverviewPlan
from backend.inventory import media_files
from backend.media_probe import MediaProbeError, media_info_dict, probe_media


class PlanError(ValueError):
    """A plan problem that can be shown to the editor."""


SECTION_ORDER = {"title": 0, "opening_overview": 1, "baseline": 2,
                 "garment_body": 3, "ending": 4}


def validate_scope(scope: dict | None) -> dict:
    if scope is None:
        return {}
    if not isinstance(scope, dict) or set(scope) - {'title', 'opening_overview', 'baseline', 'reason'}:
        raise PlanError('episode_scope 只能包含开场、总览、基线开关和 reason')
    if any(type(v) is not bool for k, v in scope.items() if k != 'reason'):
        raise PlanError('episode_scope 的模块开关必须是布尔值')
    if any(v is False for k, v in scope.items() if k != 'reason') and (not isinstance(scope.get('reason'), str) or not scope['reason'].strip()):
        raise PlanError('关闭本期模块须记录当期明确指示 reason')
    return scope


def resolve_source(root: Path, relative_name: str) -> Path:
    if not relative_name or not isinstance(relative_name, str):
        raise PlanError("片段缺少 source_file")
    root = root.resolve()
    candidate = Path(relative_name)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise PlanError(f"source_file 必须是素材目录内的相对路径：{relative_name}")
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise PlanError(f"找不到素材目录内的文件：{relative_name}")
    return resolved


def load_plan(path: Path) -> EditDecisionList:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        decisions = [EditDecision(**item) for item in payload["decisions"]]
        overview = payload.get("opening_overview")
        return EditDecisionList(
            task_id=payload["task_id"], status=payload["status"],
            decisions=decisions,
            opening_overview=OpeningOverviewPlan(**overview) if overview else None,
            version=payload.get("version", 1),
            episode_scope=payload.get("episode_scope"),
        )
    except (OSError, UnicodeError, ValueError, TypeError, KeyError) as exc:
        raise PlanError(f"无法读取剪辑计划 {path}：{exc}") from exc


def ordered_decisions(plan: EditDecisionList) -> list[EditDecision]:
    overview_order = (plan.opening_overview.garment_order
                      if plan.opening_overview and plan.opening_overview.enabled else [])
    index = {garment: position for position, garment in enumerate(overview_order)}
    return [item for _, item in sorted(enumerate(plan.decisions), key=lambda pair: (
        SECTION_ORDER.get(pair[1].timeline_section, 99),
        index.get(pair[1].garment_id, 9999) if pair[1].timeline_section == "opening_overview" else
        (pair[1].display_order if pair[1].display_order is not None else pair[0]),
        pair[1].display_order if pair[1].display_order is not None else pair[0],
    ))]


def validate_plan(plan: EditDecisionList, source_root: Path, ffprobe: str | Path) -> None:
    validate_scope(plan.episode_scope)
    if not isinstance(plan.task_id, str) or not plan.task_id.strip() or \
            not isinstance(plan.status, str) or plan.status not in {"draft", "approved", "rendered"}:
        raise PlanError("task_id 或 status 无效")
    if not plan.decisions:
        raise PlanError("剪辑计划没有片段；先填写 decisions")
    durations: dict[Path, float] = {}
    dimensions: dict[Path, tuple] = {}
    seen: set[tuple[str, float, float, str]] = set()
    for number, item in enumerate(plan.decisions, 1):
        for name in ('topic_id', 'start_state', 'end_state'):
            value = getattr(item, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise PlanError(f'第 {number} 段 {name} 必须是非空字符串')
        if item.action_phase not in {None, 'operation', 'result', 'demonstration', 'beauty'}:
            raise PlanError(f'第 {number} 段 action_phase 无效')
        if item.timeline_section not in SECTION_ORDER:
            raise PlanError(f"第 {number} 段 timeline_section 无效")
        if not isinstance(item.source_id, str) or not item.source_id.strip():
            raise PlanError(f"第 {number} 段缺少 source_id")
        if not isinstance(item.reason, str) or not item.reason.strip():
            raise PlanError(f"第 {number} 段缺少选择原因")
        if not all(isinstance(value, (int, float)) and math.isfinite(value)
                   for value in (item.start_time, item.end_time, item.confidence, item.playback_rate)):
            raise PlanError(f"第 {number} 段时间码或置信度无效")
        if item.start_time < 0 or item.end_time <= item.start_time:
            raise PlanError(f"第 {number} 段时间范围无效")
        if not 0 <= item.confidence <= 1:
            raise PlanError(f"第 {number} 段置信度必须在 0–1 之间")
        if not 0.25 <= item.playback_rate <= 8:
            raise PlanError(f"第 {number} 段播放速度须在 0.25–8 倍之间")
        if item.transition is not None and (not isinstance(item.transition, dict) or
                                            item.transition.get("type", "cut") != "cut"):
            raise PlanError(f"第 {number} 段暂只支持硬切转场")
        if item.garment_kind not in {None, "single_item", "outfit_set", "multi_color"}:
            raise PlanError(f"第 {number} 段 garment_kind 无效")
        if item.product_category not in {None, "top", "trousers", "skirt", "dress", "outfit_set"}:
            raise PlanError(f"第 {number} 段 product_category 无效")
        if item.product_component not in {None, "upper", "lower", "both"}:
            raise PlanError(f"第 {number} 段 product_component 无效")
        if item.shot_scale not in {None, "full_body", "half_body", "detail", "mixed_continuous"}:
            raise PlanError(f"第 {number} 段 shot_scale 无效")
        if item.editorial_stage not in {None, "intro", "appearance_material", "fit_function",
                                      "side_back", "beauty_ending"}:
            raise PlanError(f"第 {number} 段 editorial_stage 无效")
        if item.sequence_exception not in {None, "mobility_after_side_back"}:
            raise PlanError(f"第 {number} 段 sequence_exception 无效")
        if item.wearing_state is not None and (not isinstance(item.wearing_state, str) or
                                               not item.wearing_state.strip()):
            raise PlanError(f"第 {number} 段 wearing_state 必须是非空字符串")
        source = resolve_source(source_root, item.source_file)
        if source not in durations:
            try:
                info = probe_media(source, ffprobe)
                durations[source] = info.duration_seconds
                dimensions[source] = (info.width, info.height)
            except MediaProbeError as exc:
                raise PlanError(f"素材无法读取：{item.source_file}：{exc}") from exc
        if item.end_time > durations[source] + 0.02:
            raise PlanError(f"第 {number} 段结束时间超过素材时长 {durations[source]:.2f}s")
        if item.crop is not None:
            box = item.crop
            if (not isinstance(box, dict) or set(box) != {'x', 'y', 'width', 'height'}
                    or any(type(v) is not int or v < 0 or v % 2 for v in box.values())
                    or box.get('width', 0) < 2 or box.get('height', 0) < 2):
                raise PlanError(f'第 {number} 段 crop 须为偶数非负源像素坐标及正宽高')
            w, h = dimensions[source]
            if w is None or h is None or box['x']+box['width'] > w or box['y']+box['height'] > h:
                raise PlanError(f'第 {number} 段 crop 越出源画面')
        key = (str(source), item.start_time, item.end_time, item.timeline_section)
        if key in seen:
            raise PlanError(f"第 {number} 段与已有片段完全重复")
        seen.add(key)

    overview = [item for item in plan.decisions if item.timeline_section == "opening_overview"]
    metadata = plan.opening_overview
    if metadata and not metadata.enabled and overview:
        raise PlanError("总览已关闭，但计划仍含总览片段")
    if metadata and metadata.enabled and metadata.order_source == "user":
        if not metadata.garment_order or len(metadata.garment_order) != len(set(metadata.garment_order)):
            raise PlanError("人工总览顺序为空或有重复衣服")
        actual = [item.garment_id for item in overview]
        if None in actual or set(actual) != set(metadata.garment_order):
            raise PlanError("总览镜头的 garment_id 与人工指定顺序不一致")


def create_draft(source_root: Path, task_id: str, ffprobe: str | Path) -> dict:
    catalog = []
    errors = []
    for source in media_files(source_root):
        relative = source.relative_to(source_root).as_posix()
        try:
            catalog.append({"source_id": f"source-{len(catalog) + 1:03d}",
                            "source_file": relative, **media_info_dict(source, ffprobe)})
        except MediaProbeError as exc:
            errors.append({"source_file": relative, "error": str(exc)})
    if not catalog:
        raise PlanError("素材目录没有可读取的视频")
    draft = EditDecisionList(task_id=task_id, status="draft", decisions=[],
                             opening_overview=OpeningOverviewPlan(), version=4)
    return {**asdict(draft), "source_catalog": catalog, "source_errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description="创建或校验可人工修改的剪辑计划")
    parser.add_argument("action", choices=["init", "validate"])
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--task-id", default="new-edit")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    try:
        if args.action == "init":
            if args.plan.exists():
                raise PlanError(f"计划文件已存在，不会覆盖：{args.plan}")
            draft = create_draft(args.sources, args.task_id, args.ffprobe)
            args.plan.parent.mkdir(parents=True, exist_ok=True)
            args.plan.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"已创建计划：{args.plan}；可读素材 {len(draft['source_catalog'])} 段")
        else:
            plan = load_plan(args.plan)
            validate_plan(plan, args.sources, args.ffprobe)
            print(f"计划有效：{len(plan.decisions)} 段")
    except (PlanError, MediaProbeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
