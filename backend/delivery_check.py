"""Strict delivery checks built on top of the preview quality gate.

Metadata proves bookkeeping coverage only. It does not recognize gaze, hair
adjustments, clothing states, or whether a labeled shot is visually correct.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from backend.planning import load_plan
from backend.quality_gate import run_quality_gate


def check_delivery(plan_path, sources, review_path, requirements, ffprobe="ffprobe"):
    if not isinstance(requirements, dict):
        raise ValueError("requirements must be an object keyed by garment_id")

    report = run_quality_gate(
        plan_path, scope="episode", sources=sources,
        review_path=review_path, ffprobe=ffprobe,
    )
    plan = load_plan(plan_path)
    totals = defaultdict(float)
    states = defaultdict(set)
    failures = []
    duration_advisories = []

    for decision in plan.decisions:
        if decision.timeline_section == "garment_body":
            totals[decision.garment_id] += (
                decision.end_time - decision.start_time
            ) / decision.playback_rate
            if decision.wearing_state:
                states[decision.garment_id].add(decision.wearing_state)
        if (not decision.review_evidence or
                decision.review_evidence.get("status") != "playback_reviewed"):
            failures.append("continuous_review_missing")

    for garment in requirements:
        if garment not in totals:
            failures.append(f"{garment}: garment_missing_from_plan")

    for garment, seconds in totals.items():
        requirement = requirements.get(garment, {})
        if not isinstance(requirement, dict):
            raise ValueError(f"{garment}: requirement must be an object")
        target = requirement.get("target_seconds")
        legacy_minimum = requirement.get("minimum_seconds")
        if target is not None:
            if (not isinstance(target, list) or len(target) != 2
                    or not all(isinstance(value, (int, float))
                               and not isinstance(value, bool) and value > 0
                               for value in target)
                    or target[0] > target[1]):
                raise ValueError(
                    f"{garment}: target_seconds must be [positive_min, positive_max]"
                )
            if seconds < target[0] or seconds > target[1]:
                duration_advisories.append(
                    f"{garment}: {seconds:.1f}s outside advisory "
                    f"{target[0]}–{target[1]}s"
                )
        elif legacy_minimum is not None:
            if (not isinstance(legacy_minimum, (int, float))
                    or isinstance(legacy_minimum, bool) or legacy_minimum <= 0):
                raise ValueError("minimum_seconds must be positive")
            if seconds + 1e-6 < legacy_minimum:
                duration_advisories.append(
                    f"{garment}: {seconds:.1f}s below legacy advisory "
                    f"{legacy_minimum}s"
                )

        required_states = requirement.get("required_wearing_states", [])
        if (not isinstance(required_states, list) or
                not all(isinstance(state, str) and state for state in required_states)):
            raise ValueError(
                f"{garment}: required_wearing_states must be a list of strings"
            )
        for state in required_states:
            if state not in states[garment]:
                failures.append(f"{garment}: wearing_state_missing: {state}")

    report["delivery_failures"] = list(dict.fromkeys(failures))
    report["duration_advisories"] = list(dict.fromkeys(duration_advisories))
    report["delivery_ready"] = report["ready"] and not failures
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="对整期交付执行严格检查")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--requirements", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()

    requirements = json.loads(args.requirements.read_text(encoding="utf-8"))
    report = check_delivery(
        args.plan, args.sources, args.review, requirements, args.ffprobe,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    return 0 if report["delivery_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
