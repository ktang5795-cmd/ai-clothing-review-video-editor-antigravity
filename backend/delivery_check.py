"""Strict delivery check. Metadata checks do not perform visual recognition."""
import argparse,json
from pathlib import Path
from collections import defaultdict
from backend.quality_gate import run_quality_gate
from backend.planning import load_plan

def check_delivery(plan_path,sources,review_path,requirements,ffprobe='ffprobe'):
    report=run_quality_gate(plan_path,scope='episode',sources=sources,review_path=review_path,ffprobe=ffprobe)
    plan=load_plan(plan_path); totals=defaultdict(float); failures=[]
    for d in plan.decisions:
        if d.timeline_section=='garment_body':totals[d.garment_id]+=(d.end_time-d.start_time)/d.playback_rate
        if not d.review_evidence or d.review_evidence.get('status')!='playback_reviewed':failures.append('continuous_review_missing')
    for name,seconds in totals.items():
        req=requirements.get(name,{})
        minimum=req.get('minimum_seconds',80)
        if not isinstance(minimum,(int,float)) or isinstance(minimum,bool) or minimum<60:raise ValueError('minimum_seconds must be at least 60')
        if minimum<80 and not req.get('creator_exception_reason'):failures.append(f'{name}: unexplained_short_exception')
        if seconds+1e-6<minimum:failures.append(f'{name}: {seconds:.1f}s < {minimum}s')
    report['delivery_failures']=list(dict.fromkeys(failures));report['delivery_ready']=report['ready'] and not failures
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--sources',type=Path,required=True);p.add_argument('--review',type=Path,required=True);p.add_argument('--requirements',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    r=check_delivery(a.plan,a.sources,a.review,json.loads(a.requirements.read_text(encoding='utf8')))
    a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');return 0 if r['delivery_ready'] else 1
if __name__=='__main__':raise SystemExit(main())
