"""Show source-time evidence gaps before a garment is considered reviewed.

This is an indexing audit, not a continuous-playback or visual-quality gate.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from backend.frame_review import probe
from backend.runtime_config import configured_tools


def _intervals(entries: list, source: str, duration: float) -> list[tuple[float, float]]:
    result = []
    for entry in entries:
        if not isinstance(entry, dict) or Path(str(entry.get('source_file', ''))).name != source:
            continue
        start, end = entry.get('start_time'), entry.get('end_time')
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool)
                   and math.isfinite(x) for x in (start, end)):
            continue
        if 0 <= start < end <= duration + .05:
            result.append((max(0., float(start)), min(duration, float(end))))
    return sorted(result)


def _merge(ranges: list[tuple[float, float]]) -> list[tuple[float, float]]:
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1e-6:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def audit(intake: dict, ledger: dict, durations: dict[str, float]) -> dict:
    assignments: dict[str, list[str]] = {}
    for garment in intake.get('garments', []):
        garment_id = garment['garment_id']
        for source in garment.get('source_hints', []):
            assignments.setdefault(source, [])
            if garment_id not in assignments[source]:
                assignments[source].append(garment_id)
    opening = intake.get('opening_source')
    if opening:
        assignments.setdefault(opening, []).append('opening')
    report = []
    for source, duration in sorted(durations.items()):
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError(f'时长无效：{source}')
        indexed = _merge(sum((_intervals(ledger.get(key, []), source, duration)
                              for key in ('events', 'rejected_ranges', 'uncertain_ranges')), []))
        gaps = []
        cursor = 0.
        for start, end in indexed:
            if start > cursor + 1e-6:
                gaps.append([round(cursor, 3), round(start, 3)])
            cursor = end
        if cursor < duration - 1e-6:
            gaps.append([round(cursor, 3), round(duration, 3)])
        seconds = sum(end - start for start, end in indexed)
        report.append({'source_file': source, 'garment_ids': assignments.get(source, []),
                       'duration_seconds': round(duration, 3),
                       'indexed_seconds': round(seconds, 3),
                       'unindexed_seconds': round(duration - seconds, 3),
                       'longest_unindexed': sorted(gaps, key=lambda x: x[1]-x[0], reverse=True)[:5],
                       'event_count': len(_intervals(ledger.get('events', []), source, duration)),
                       'rejected_count': len(_intervals(ledger.get('rejected_ranges', []), source, duration)),
                       'uncertain_count': len(_intervals(ledger.get('uncertain_ranges', []), source, duration)),
                       'status': 'source_index_only_not_playback_reviewed'})
    missing = sorted(set(assignments) - set(durations))
    extra = sorted(set(durations) - set(assignments))
    return {'status': 'progress_only_not_delivery_approval', 'sources': report,
            'missing_assigned_files': missing, 'unassigned_files': extra,
            'total_duration_seconds': round(sum(durations.values()), 3),
            'total_unindexed_seconds': round(sum(row['unindexed_seconds'] for row in report), 3)}


def main() -> None:
    parser = argparse.ArgumentParser(description='统计原片事件/弃选/待判索引空白，不能代替连续审片')
    parser.add_argument('--intake', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    intake = json.loads(args.intake.read_text(encoding='utf-8'))
    ledger = json.loads(args.ledger.read_text(encoding='utf-8'))
    root = Path(intake['source_root']).resolve(strict=True)
    tools = configured_tools()
    if not tools['ffprobe']:
        parser.error('找不到 ffprobe')
    durations = {}
    for path in root.iterdir():
        if path.is_file() and path.suffix.lower() in ('.mov', '.mp4', '.m4v'):
            _, durations[path.name] = probe(path, tools['ffprobe'])
    report = audit(intake, ledger, durations)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('status', 'missing_assigned_files',
                                                   'unassigned_files', 'total_duration_seconds',
                                                   'total_unindexed_seconds')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
