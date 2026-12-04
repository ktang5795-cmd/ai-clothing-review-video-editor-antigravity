"""Map observed output problems back to source intervals and affected joins."""
from backend.artifacts import digest_json
from backend.planning import ordered_decisions
import math


def timeline(plan, durations=None):
    result=[];cursor=0.
    for i,c in enumerate(ordered_decisions(plan)):
        duration=durations[i] if durations else (c.end_time-c.start_time)/c.playback_rate
        result.append({'clip_id':digest_json([c.source_file,c.start_time,c.end_time,c.playback_rate,c.garment_id]),
                       'decision_index':i,'output_start':cursor,'output_end':cursor+duration,
                       'source_file':c.source_file,'source_start':c.start_time,'source_end':c.end_time,
                       'playback_rate':c.playback_rate,'garment_id':c.garment_id})
        cursor+=duration
    return result


def join_report(plan):
    clips=ordered_decisions(plan);tl=timeline(plan);rows=[]
    for i,(before,after) in enumerate(zip(clips,clips[1:])):
        rows.append({'join_index':i,'planned_output_seconds':tl[i+1]['output_start'],
                     'before':{'garment_id':before.garment_id,'topic_id':before.topic_id,'end_state':before.end_state,
                               'source':[before.source_file,before.start_time,before.end_time],'scale':before.shot_scale},
                     'after':{'garment_id':after.garment_id,'topic_id':after.topic_id,'start_state':after.start_state,
                              'source':[after.source_file,after.start_time,after.end_time],'scale':after.shot_scale},
                     'purpose':'cross_garment' if before.garment_id!=after.garment_id else 'same_topic' if before.topic_id==after.topic_id else 'topic_change',
                     'priority':'high' if after.editorial_stage=='beauty_ending' or before.garment_id!=after.garment_id else 'normal',
                     'state_continuity':'needs_context_check' if before.end_state and after.start_state and before.end_state!=after.start_state else 'not_visually_verified',
                     'status':'review_needed'})
    return rows


def revision_queue(plan, issues, *, rendered_timeline=None):
    tl=rendered_timeline or timeline(plan);queue=[]
    if not isinstance(issues,list) or any(not isinstance(i,dict) for i in issues):
        raise ValueError('issues 必须是问题对象列表；未复查不能填空列表冒充通过')
    for issue in issues:
        a,b=issue.get('output_range',[None,None])
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (a,b)) or not 0 <= a < b or \
                not tl or b>tl[-1]['output_end']+.001 or not issue.get('reason'):
            raise ValueError('复查问题须有有效输出时间和具体原因')
        links=[];affected=set()
        for i,c in enumerate(tl):
            left=max(a,c['output_start']);right=min(b,c['output_end'])
            if right<=left: continue
            links.append({'clip_id':c['clip_id'],'source_file':c['source_file'],
                'source_range':[min(c['source_end'],c['source_start']+(left-c['output_start'])*c['playback_rate']),
                                min(c['source_end'],c['source_start']+(right-c['output_start'])*c['playback_rate'])]})
            affected.update(j for j in [i-1,i] if 0<=j<len(tl)-1)
        queue.append({**issue,'issue_id':issue.get('issue_id') or digest_json(issue)[:16],
                      'source_links':links,'affected_joins':sorted(affected),
                      'mapping':'rendered_timeline' if rendered_timeline else 'planned_time_estimate',
                      'status':'open','resolution':None})
    return queue
