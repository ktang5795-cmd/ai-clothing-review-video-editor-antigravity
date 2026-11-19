"""Import manually checked reject/uncertain notes without upgrading review status."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def merge_notes(ledger: dict, notes: dict) -> tuple[dict, dict]:
    if not isinstance(ledger, dict) or not isinstance(notes, dict):
        raise ValueError('台账和笔记必须是 JSON 对象')
    source = notes.get('source_file')
    duration = notes.get('duration')
    offset = notes.get('source_start')
    ranges = notes.get('ranges')
    if (not isinstance(source, str) or not source or
            not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                    for x in (duration, offset)) or duration <= 0 or offset < 0 or
            not isinstance(ranges, list)):
        raise ValueError('笔记缺少有效素材、时间窗口或区间列表')
    result = json.loads(json.dumps(ledger, ensure_ascii=False))
    result.setdefault('rejected_ranges', [])
    result.setdefault('uncertain_ranges', [])
    if not all(isinstance(result[key], list) for key in ('rejected_ranges', 'uncertain_ranges')):
        raise ValueError('台账弃选及待判字段必须为列表')
    name = Path(source).name
    counts = {'rejected': 0, 'uncertain': 0, 'candidate_skipped': 0, 'duplicates': 0}
    for entry in ranges:
        if not isinstance(entry, dict):
            raise ValueError('笔记区间必须为对象')
        start, end = entry.get('start_time'), entry.get('end_time')
        kind, reason = entry.get('kind'), entry.get('reason')
        if (entry.get('source_file') != source or
                not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
                        for x in (start, end)) or
                start < offset - .001 or end > offset + duration + .001 or end <= start or
                kind not in ('candidate', 'rejected', 'uncertain') or
                not isinstance(reason, str) or not reason.strip()):
            raise ValueError('笔记含不合法的素材、范围、类型或原因')
        if kind == 'candidate':
            counts['candidate_skipped'] += 1
            continue
        target = result['rejected_ranges' if kind == 'rejected' else 'uncertain_ranges']
        item = {'source_file': name, 'start_time': start, 'end_time': end,
                'reason': reason.strip(), 'observation_method': 'manual_player_notes_pending_verification'}
        if any(all(old.get(k) == v for k, v in item.items() if k != 'observation_method')
               for old in target if isinstance(old, dict)):
            counts['duplicates'] += 1
        else:
            target.append(item)
            counts[kind] += 1
    # Preserve the original status. Exported notes cannot certify continuous playback.
    return result, counts


def main() -> None:
    parser = argparse.ArgumentParser(description='把本地审片笔记合并到台账副本；不自动验收')
    parser.add_argument('--notes', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() in (args.ledger.resolve(), args.notes.resolve()):
        parser.error('输出必须是新文件，不得覆盖原台账或审片笔记')
    ledger = json.loads(args.ledger.read_text(encoding='utf-8'))
    notes = json.loads(args.notes.read_text(encoding='utf-8'))
    merged, counts = merge_notes(ledger, notes)
    args.out.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == '__main__':
    main()
