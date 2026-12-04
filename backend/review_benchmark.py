"""Evaluate externally supplied review observations, never generate predictions.

Media and labeled task examples stay local. Keep holdout results separate from
examples used to tune rules; missed cases and false alarms are both reported.
"""
import argparse
from pathlib import Path
from backend.artifacts import read_json,write_json
from backend.action_coverage import union_seconds


def evaluate(cases,predictions):
    known={c['case_id'] for c in cases}
    if len(known)!=len(cases):raise ValueError('case_id 重复')
    if set(predictions)-known:raise ValueError('预测包含未知案例')
    report=[]
    for case in cases:
        cid=case['case_id'];duration=case['duration_seconds']
        if cid not in predictions:
            report.append({'case_id':cid,'split':case['split'],'status':'not_tested'});continue
        pred=predictions[cid]
        if not pred.get('method'):raise ValueError('预测须标明实际检测方法')
        bad=case['bad_ranges'];flags=pred['flagged_ranges']
        for a,b in bad+flags:
            if not 0<=a<b<=duration:raise ValueError('测试区间越界')
        hit=union_seconds([(max(a,c),min(b,d)) for a,b in bad for c,d in flags])
        truth=union_seconds(bad);flagged=union_seconds(flags)
        report.append({'case_id':cid,'split':case['split'],'status':'measured','method':pred['method'],
                       'missed_bad_seconds':truth-hit,'false_alarm_seconds':flagged-hit,
                       'precision':hit/flagged if flagged else None,'recall':hit/truth if truth else None})
    return {'results':report,'note':'按明确标注区间计算；未测试不算零问题，tuning 与 holdout 不混为跨期提升。不是视频理解认证。'}


def main():
    p=argparse.ArgumentParser();p.add_argument('--cases',type=Path,required=True);p.add_argument('--predictions',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    write_json(a.out,evaluate(read_json(a.cases),read_json(a.predictions)))


if __name__=='__main__':main()
