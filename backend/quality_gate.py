"""One portable command for plan, structure, and evidence readiness checks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.editorial_review import review_findings
from backend.plan_audit import audit_plan
from backend.planning import PlanError, load_plan, validate_plan


COMMON_BLOCKERS = {
    "disabled_module_present", "event_garment_mismatch", "event_topic_mismatch",
    "missing_required_result", "invalid_action_semantics", "required_topic_missing",
    "missing_garment_id", "missing_story_beat", "missing_garment_intro",
    "fragmented_garment_intro", "intro_scale_unlabeled", "intro_scale_mismatch",
    "inconsistent_product_category", "product_category_required", "garment_kind_required",
    "editorial_stage_backtrack", "invalid_sequence_exception", "inconsistent_garment_kind",
    "outfit_set_component_missing", "missing_beauty_ending",
    "ending_half_body_missing", "ending_full_body_missing", "overlapping_body_ranges",
    "interleaved_garments", "rejected_overlap", "unreviewed_clip", "stale_evidence",
    "invalid_event_claim", "missing_required_action", "invalid_ledger",
    "selected_uncertain_range",
}
EPISODE_BLOCKERS = {
    "missing_title", "missing_overview", "missing_overview_view",
    "overview_view_duration", "garment_missing_from_overview",
    "overview_order_mismatch", "missing_baseline",
}


def classify_findings(findings: list[dict], scope: str, status: str) -> list[dict]:
    blocking = COMMON_BLOCKERS | (EPISODE_BLOCKERS if scope == "episode" else set())
    result = []
    for finding in findings:
        code = finding["code"]
        severity = "blocker" if code in blocking else "warning"
        if code == "playback_pending":
            severity = "blocker"
        result.append({**finding, "severity": severity})
    return result


def run_quality_gate(plan_path: Path, *, scope: str = "episode",
                     sources: Path | None = None, ffprobe: str = "ffprobe",
                     review_path: Path | None = None,
                     reference_overview_order: list[str] | None = None,
                     reference_has_baseline: bool = False) -> dict:
    plan = load_plan(plan_path)
    validation = {"performed": sources is not None, "ok": True, "error": None}
    if sources is not None:
        try:
            validate_plan(plan, sources, ffprobe)
        except PlanError as exc:
            validation.update(ok=False, error=str(exc))
    findings = audit_plan(plan, reference_overview_order=reference_overview_order,
                          reference_has_baseline=reference_has_baseline)
    if review_path is not None:
        try:
            ledger = json.loads(review_path.read_text(encoding="utf-8"))
            if not isinstance(ledger, dict):
                raise ValueError("审片记录必须是 JSON 对象")
            findings.extend(review_findings(plan, ledger))
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
            findings.append({"code": "invalid_ledger", "message": f"无法读取审片记录：{exc}"})
    else:
        findings.append({"code": "unreviewed_clip", "message": "质量门禁必须提供审片记录；草稿预览仍可用 render 单独生成。"})
    classified = classify_findings(findings, scope, plan.status)
    blockers = [item for item in classified if item["severity"] == "blocker"]
    return {
        "ready": validation["ok"] and not blockers,
        "scope": scope,
        "plan": str(plan_path),
        "plan_status": plan.status,
        "source_validation": validation,
        "blocker_count": len(blockers),
        "warning_count": len(classified) - len(blockers),
        "findings": classified,
        "human_review_required": [
            "正常速度连续播放检查眼神、表情、走光、镜子检查与动作切口",
            "创作者按真实口播默念，确认每个主题的画面和时长",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="统一执行剪辑计划的可迁移质量门禁")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--scope", choices=["garment", "episode"], default="episode")
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--reference-overview-order", help="字符串 JSON 数组")
    parser.add_argument("--reference-has-baseline", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        order = json.loads(args.reference_overview_order) if args.reference_overview_order else None
        if order is not None and (not isinstance(order, list) or
                                  not all(isinstance(item, str) for item in order)):
            parser.error("--reference-overview-order 必须是字符串 JSON 数组")
        report = run_quality_gate(
            args.plan, scope=args.scope, sources=args.sources, ffprobe=args.ffprobe,
            review_path=args.review, reference_overview_order=order,
            reference_has_baseline=args.reference_has_baseline,
        )
    except PlanError as exc:
        parser.error(str(exc))
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
