"""Resumable local task runner. Never invents source analysis or visual approval.

Codex supplies observed ledgers, EDLs and review records. This runner executes
their repeatable checks/rendering, preserves revisions, and lists remaining work.
"""
from __future__ import annotations
import argparse
import html
import json
import os
import subprocess
import tempfile
import re
import uuid
from dataclasses import asdict
from pathlib import Path

from backend.artifacts import digest_file,digest_json,read_json,write_json,concat_manifest
from backend.inventory import media_files
from backend.media_probe import media_info_dict,MediaProbeError
from backend.planning import load_plan,validate_plan,validate_scope
from backend.quality_gate import run_quality_gate
from backend.delivery_check import check_delivery
from backend.action_coverage import capacity_report
from backend.source_coverage import audit
from backend.render import render_plan,render_settings,RenderError
from backend.runtime_config import configured_tools
from backend.revision_queue import revision_queue,join_report
from backend.rule_context import prepare_rule_context

DIAGNOSTIC_CODES={'playback_pending','ending_half_body_missing','ending_full_body_missing'}


def local(root, name):
    p=(root/str(name)).resolve()
    if not p.is_relative_to(root.resolve()): raise ValueError('任务记录路径越出输出目录')
    return p


def _excluded_roots(sources, output, exclude_dirs=None):
    roots=[output.resolve()]
    for name in (exclude_dirs or []):
        if isinstance(name,str) and name.strip():
            roots.append((sources/name).resolve())
    return roots


def _scan_sources(sources, output, exclude_dirs=None):
    excluded=_excluded_roots(sources,output,exclude_dirs)
    return [p for p in media_files(sources) if not any(p.resolve().is_relative_to(r) for r in excluded)]


def initialize(task_path, sources, output, exclude_dirs=None):
    if task_path.exists(): raise ValueError('任务已存在；续跑使用 run，不覆盖初始化')
    sources=sources.resolve(strict=True);output=output.resolve()
    if sources==output or sources.is_relative_to(output): raise ValueError('输出不能包含或等于原片目录')
    if not task_path.resolve().is_relative_to(output): raise ValueError('任务文件须放在本期输出目录')
    excl=[x for x in (exclude_dirs or []) if isinstance(x,str) and x.strip()]
    files=_scan_sources(sources,output,excl)
    if not files: raise ValueError('未找到原片')
    data={'schema_version':1,'task_id':output.parent.name,'source_root':str(sources),'output_root':str(output),
          'source_exclude_dirs':excl,
          'source_inventory':[{'source_file':p.relative_to(sources).as_posix(),'sha256':digest_file(p)} for p in files],
          'profile':'hd','episode_scope':{},'body_order':[],'garments':[],
          'diagnostic_permission':None,'notes':'填写真实归组、顺序、源动作台账和EDL；程序不自动理解画面'}
    write_json(task_path,data)
    prepare_rule_context(output, data['task_id'])
    return data


def diagnostic_allowed(task,codes):
    if not codes: return True
    p=task.get('diagnostic_permission')
    return bool(isinstance(p,dict) and p.get('task_id')==task['task_id'] and p.get('reason') and
                isinstance(p.get('allowed_findings'),list) and
                set(p['allowed_findings'])<=DIAGNOSTIC_CODES and codes<=set(p['allowed_findings']))


def _run(ff,args):
    try:
        r=subprocess.run([str(ff),*map(str,args)],capture_output=True,timeout=600)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise RenderError(f'整期拼接/解码失败，逐款缓存和记录已保留：{exc}') from exc
    if r.returncode: raise RenderError(r.stderr.decode('utf-8',errors='replace')[-1500:])


def run_task(task_path, *, render=False, ffmpeg=None, ffprobe=None, garments=None):
    task=read_json(task_path);root=Path(task['output_root']).resolve();sources=Path(task['source_root']).resolve(strict=True)
    if root==sources or sources.is_relative_to(root): raise ValueError('输出目录包含原片')
    local(root,task_path.resolve())
    rule_context=prepare_rule_context(root,task['task_id'],
                                     application_name=task.get('rule_application','rule-application.json'))
    scope=validate_scope(task.get('episode_scope'));settings=render_settings(task.get('profile','hd'))
    tools=configured_tools(ffmpeg=ffmpeg,ffprobe=ffprobe);ff,fp=tools['ffmpeg'],tools['ffprobe']
    if not fp or (render and not ff): raise ValueError('缺少本机 ffprobe/ffmpeg；先运行 doctor')
    order=task.get('body_order',[]);gs=task.get('garments',[]);by_id={g['garment_id']:g for g in gs}
    if any(not isinstance(gid,str) or not re.fullmatch(r'[\w-]{1,80}',gid) for gid in by_id):
        raise ValueError('garment_id 须为不含路径分隔符的文字、数字、下划线或短横线')
    if not order or len(order)!=len(set(order)) or len(by_id)!=len(gs) or set(order)!=set(by_id):
        raise ValueError('先完成实际归组和一次性正文顺序确认，不能沿用其他期次')
    if garments is not None and not set(garments)<=set(order):raise ValueError('指定款式不在本期归组中')
    state_path=root/'task-state.json';state=read_json(state_path) if state_path.exists() else {'task_id':task['task_id'],'history':[]}
    previous=state.get('garments',{});state.pop('episode',None);state['garments']={};state['next_actions']=[];merged={k:[] for k in ['events','rejected_ranges','uncertain_ranges']}
    state['rule_context']={'report':'reports/rules-context.json',
        'application_record':rule_context['application_record'],
        'status':rule_context['status'],
        'application_snapshot_mismatches':rule_context['application_snapshot_mismatches']}
    state['editorial_reminders']=['实际使用规则入口及本地应用表；生成指纹不等于已读、已应用或视觉验收']
    if rule_context['application_snapshot_mismatches']:
        state['editorial_reminders'].append('应用表所用规则已变化或缺少指纹，核对受影响判断并保留旧版本，不自动覆盖观察记录')
    durations={};seen_entries={};edls=[];all_files=[];all_reviewed=True
    actual_files=_scan_sources(sources,root,task.get('source_exclude_dirs'))
    actual={p.relative_to(sources).as_posix():p for p in actual_files}
    identities={name:digest_file(p) for name,p in actual.items()}
    initial={x['source_file']:x['sha256'] for x in task['source_inventory']}
    changes={'added':sorted(set(identities)-set(initial)),'missing':sorted(set(initial)-set(identities)),
             'changed':[k for k in initial.keys()&identities.keys() if initial[k]!=identities[k]]}
    state['source_changes']=changes
    if any(changes.values()):
        state.update(status='sources_changed_requires_reanalysis',next_actions=['核对新增、缺失或变化原片，重新清点归组；保留旧任务版本后更新 source_inventory'])
        write_json(state_path,state);write_index(root,state);return state
    state['source_errors']={}
    for name,p in actual.items():
        try: durations[name]=media_info_dict(p,fp)['duration_seconds']
        except MediaProbeError as exc: state['source_errors'][name]=str(exc)
    for gid in order:
        g=by_id[gid];s={'status':'analysis_needed','ready':False};state['garments'][gid]=s
        try:
            plan_path=local(root,g['plan']);ledger_path=local(root,g['ledger'])
            if not plan_path.is_file() or not ledger_path.is_file(): raise ValueError('缺独立源动作台账或EDL')
            ledger=read_json(ledger_path);plan=load_plan(plan_path)
            if ledger.get('schema_version')!=2: raise ValueError('新任务需要V2源动作台账；旧台账须按真实观察补语义，不能自动填标签')
            if any(c.garment_id!=gid or c.timeline_section!='garment_body' for c in plan.decisions): raise ValueError('单款计划混入其他款或开场模块')
            hints=g.get('source_hints',[])
            if not hints or any(n not in actual for n in hints): raise ValueError('归组原片缺失或未填写 source_hints')
            if any(n in state['source_errors'] for n in hints): raise ValueError('本款原片损坏或不支持，见 source_errors；其他款继续处理')
            if any(c.source_file not in hints for c in plan.decisions): raise ValueError('EDL使用未归入该款的来源')
            for k in merged:
                for e in ledger.get(k,[]):
                    key=(k,e.get('id')) if k=='events' else (k,digest_json(e))
                    if key in seen_entries and seen_entries[key]!=e: raise ValueError('共享源事件编号冲突，须核对原始动作')
                    if key not in seen_entries: merged[k].append(e);seen_entries[key]=e
            coverage=audit({'garments':[g]},ledger,{n:durations[n] for n in hints})
            write_json(root/'reports'/f'{gid}-source-coverage.json',coverage)
            if coverage['total_unindexed_seconds']>.001: raise ValueError('源动作/弃选/待判存在未登记时间，继续分析')
            validate_plan(plan,sources,fp)
            write_json(root/'reports'/f'{gid}-joins.json',join_report(plan))
            gate=run_quality_gate(plan_path,scope='garment',sources=sources,ffprobe=fp,review_path=ledger_path)
            capacity=capacity_report(plan,ledger,{gid:g.get('requirements',{})})
            for finding in capacity['findings']:
                if finding['code']=='required_topic_missing': gate['findings'].append({**finding,'severity':'blocker'})
            codes={x['code'] for x in gate['findings'] if x['severity']=='blocker'}
            gate['ready']=not codes and gate['source_validation']['ok'];gate['blocker_count']=sum(x['severity']=='blocker' for x in gate['findings'])
            write_json(root/'reports'/f'{gid}-capacity.json',capacity);write_json(root/'reports'/f'{gid}-gate.json',gate)
            rules=rule_context['rule_files_sha256']
            stamp=digest_json({'plan':digest_file(plan_path),'ledger':digest_file(ledger_path),'sources':{n:identities[n] for n in hints},'settings':settings,'garment':g,'rules':rules,'runner_schema':1})
            s.update(input_sha256=stamp,gate_ready=gate['ready'],blockers=sorted(codes))
            single_draft=plan.status=='draft' and codes<={'playback_pending'}
            if not gate['source_validation']['ok'] or not (single_draft or diagnostic_allowed(task,codes)): raise ValueError('质量检查有真实缺项或缺少本期诊断授权；见 gate 报告')
            old=previous.get(gid,{})
            file=local(root,old['video']) if old.get('video') else None
            if old.get('input_sha256')!=stamp or not file or not file.is_file() or digest_file(file)!=old.get('video_sha256'):
                file=root/'garments'/f'{gid}-{stamp[:16]}.mp4'
                sidecar=file.with_suffix('.render.json')
                # Can recover a completed render after interruption before state save.
                if file.is_file() and sidecar.is_file() and read_json(sidecar).get('output_sha256')==digest_file(file) and read_json(sidecar).get('source_plan_sha256')==digest_file(plan_path):
                    pass
                elif render and (garments is None or gid in garments):
                    if file.exists():
                        # Preserve an orphan from a killed process; retry to a new
                        # owned filename, reusing only verified segment caches.
                        file=file.with_name(file.stem+'-retry-'+uuid.uuid4().hex[:8]+file.suffix)
                    render_plan(plan_path,sources,file,ff,fp,review_path=ledger_path,profile=task.get('profile','hd'),cache_dir=root/'garments'/'.render-cache')
                else:
                    s['status']='render_needed';all_reviewed=False;state['next_actions'].append(gid+'：计划检查完成，run 导出');continue
            s.update(status='output_review_needed',video=str(file.relative_to(root)),video_sha256=digest_file(file))
            review_path=local(root,g.get('output_review',f'reviews/{gid}.json'))
            review=read_json(review_path) if review_path.is_file() else {}
            if review.get('input_sha256')!=stamp or review.get('output_sha256')!=s['video_sha256'] or not review.get('observation') or review.get('method') not in {'sampled','playback_reviewed'}:
                all_reviewed=False;state['next_actions'].append(gid+'：检查实际单款输出，记录方法、疑点及绑定哈希；旧记录不能套用')
            else:
                meta=read_json(file.with_suffix('.render.json'))
                queue=revision_queue(plan,review.get('issues',[]),rendered_timeline=meta['timeline'])
                write_json(root/'reports'/f'{gid}-revision-queue.json',queue)
                if queue:
                    all_reviewed=False;s['status']='revision_needed';state['next_actions'].append(gid+'：按修订队列修改EDL后重跑，不能仅将问题标为解决')
                elif review['method']=='sampled' and not diagnostic_allowed(task,{'playback_pending'}):
                    all_reviewed=False;state['next_actions'].append(gid+'：尚未连续审片且无本期待复核预览许可')
                else:
                    s.update(status='sampled_pending_playback' if review['method']=='sampled' else 'output_playback_reviewed',
                             ready=gate['ready'] and review['method']=='playback_reviewed',review_sha256=digest_file(review_path))
            edls.extend(asdict(c) for c in plan.decisions);all_files.append(file)
        except (ValueError,OSError,KeyError,RenderError,MediaProbeError,subprocess.TimeoutExpired) as exc:
            all_reviewed=False;s['error']=str(exc);state['next_actions'].append(f'{gid}：{exc}')
        finally:
            # Persist each completed garment, including failures; do not erase old history.
            write_json(state_path,state)
    combined=root/'reports'/'episode-plan.json'
    for i,c in enumerate(edls,1):c['display_order']=i
    write_json(combined,{'task_id':task['task_id'],'status':'draft','version':3,'episode_scope':scope,'decisions':edls})
    merged['schema_version']=2
    write_json(root/'reports'/'source-ledger.json',merged)
    global_coverage=audit({'garments':gs,'episode_scope':scope,
        'scope_excluded_sources':task.get('scope_excluded_sources',[])},merged,durations)
    write_json(root/'reports'/'source-coverage.json',global_coverage)
    complete=not global_coverage['unassigned_files'] and not global_coverage['missing_assigned_files'] and not state['source_errors'] and global_coverage['total_unindexed_seconds']<.001
    if not complete: state['next_actions'].append('仍有原片未归组或源时间未登记，不能拼整期')
    if len(all_files)==len(order) and all_reviewed and complete:
        delivery=check_delivery(combined,sources,root/'reports'/'source-ledger.json',
                                {gid:by_id[gid].get('requirements',{}) for gid in order},fp)
        write_json(root/'reports'/'episode-delivery.json',delivery)
        codes={f['code'] for f in delivery['findings'] if f['severity']=='blocker'}
        hard_failures=[f for f in delivery['delivery_failures'] if f!='continuous_review_missing']
        if hard_failures or not diagnostic_allowed(task,codes): state['next_actions'].append('整期检查未通过，见 episode-delivery.json')
        elif render:
            eid=digest_json({'files':[digest_file(f) for f in all_files],'task':task,'plans':digest_file(combined)})
            episode=root/'episode'/f'{eid[:16]}-pending-review.mp4';episode.parent.mkdir(exist_ok=True)
            episode_meta=episode.with_suffix('.render.json')
            if episode.exists() and (not episode_meta.exists() or read_json(episode_meta).get('input_sha256')!=eid or
                                     not read_json(episode_meta).get('full_decode_passed') or
                                     read_json(episode_meta).get('output_sha256')!=digest_file(episode)):
                episode=episode.with_name(episode.stem+'-retry-'+uuid.uuid4().hex[:8]+episode.suffix)
                episode_meta=episode.with_suffix('.render.json')
            if not episode.exists():
                with tempfile.TemporaryDirectory(dir=episode.parent) as tmp:
                    d=Path(tmp)
                    (d/'list.txt').write_text(concat_manifest(all_files),encoding='utf-8')
                    _run(ff,['-v','error','-f','concat','-safe','0','-i',d/'list.txt','-map','0:v:0','-an','-c:v','copy','-movflags','+faststart',d/'episode.mp4'])
                    _run(ff,['-v','error','-xerror','-i',d/'episode.mp4','-an','-f','null','-'])
                    os.replace(d/'episode.mp4',episode)
                write_json(episode_meta,{'input_sha256':eid,'output_sha256':digest_file(episode),'full_decode_passed':True})
            state['episode']={'video':str(episode.relative_to(root)),'sha256':digest_file(episode),'ready':False,
                              'input_sha256':eid,
                              'status':'episode_join_review_needed','note':'仍须实际核对跨款切口与首尾；生成不等于审片'}
            erp=local(root,task.get('episode_review','reviews/episode.json'))
            er=read_json(erp) if erp.is_file() else {}
            if er.get('input_sha256')==eid and er.get('output_sha256')==state['episode']['sha256'] and er.get('observation') and er.get('method') in {'sampled','playback_reviewed'}:
                actual_tl=[];offset=0.
                for f in all_files:
                    tl=read_json(f.with_suffix('.render.json'))['timeline']
                    actual_tl.extend([{**c,'output_start':c['output_start']+offset,'output_end':c['output_end']+offset} for c in tl]);offset+=tl[-1]['output_end']
                queue=revision_queue(load_plan(combined),er.get('issues',[]),rendered_timeline=actual_tl)
                write_json(root/'reports'/'episode-revision-queue.json',queue)
                state['episode']['status']='revision_needed' if queue else 'sampled_pending_playback' if er['method']=='sampled' else 'episode_playback_reviewed'
                state['episode']['ready']=not queue and er['method']=='playback_reviewed' and delivery['delivery_ready'] and all(s['ready'] for s in state['garments'].values())
                if queue:state['next_actions'].append('整期复查有问题，按源时间修订相关单款，重新核对连接')
            else:state['next_actions'].append('整期已拼接并完整解码；检查跨款切口及首尾，记录真实审片状态')
    state['status']='pending_work' if state['next_actions'] else 'checks_complete_not_visual_approval'
    state['history'].append({'manifest_sha256':digest_file(task_path),'garments':state['garments'],'episode':state.get('episode')})
    write_json(state_path,state);write_index(root,state)
    return state


def write_index(root,state):
    rows=[]
    for gid,s in state['garments'].items():
        video=html.escape(s.get('video',''),quote=True)
        rows.append(f'<section><h2>{html.escape(gid)}：{html.escape(s["status"])}</h2>'+
                    (f'<video controls preload="metadata" width="270" src="{video}"></video>' if video else '')+
                    f'<p>{html.escape(s.get("error", ""))}</p></section>')
    if state.get('episode'):
        rows.append('<h2>整期：'+html.escape(state['episode']['status'])+'</h2><video controls preload="metadata" width="270" src="'+html.escape(state['episode']['video'],quote=True)+'"></video>')
    write=(root/'index.html').write_text
    write('<!doctype html><meta charset="utf-8"><title>本期剪辑进度</title><h1>本期剪辑进度</h1>'+
          '<p>视频可1倍速播放。页面、编码和抽帧记录不代表连续审片通过。</p>'+''.join(rows)+
          '<h2>下一步</h2><ul>'+''.join('<li>'+html.escape(x)+'</li>' for x in state['next_actions'])+'</ul>',encoding='utf-8')


def main():
    import sys
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description='本地任务初始化、自查和续跑，不自动进行视觉判断')
    p.add_argument('action',choices=['init','check','run','status']);p.add_argument('--task',type=Path,required=True)
    p.add_argument('--sources',type=Path);p.add_argument('--output',type=Path);p.add_argument('--exclude-dir',action='append',default=[]);p.add_argument('--ffmpeg');p.add_argument('--ffprobe');p.add_argument('--garment',action='append')
    a=p.parse_args()
    try:
        if a.action=='init':
            if not a.sources or not a.output:p.error('init 需要 --sources 和 --output')
            result=initialize(a.task,a.sources,a.output,exclude_dirs=a.exclude_dir)
        elif a.action=='status':result=read_json(Path(read_json(a.task)['output_root'])/'task-state.json')
        else:result=run_task(a.task,render=a.action=='run',ffmpeg=a.ffmpeg,ffprobe=a.ffprobe,garments=a.garment)
    except (ValueError,OSError,KeyError,RenderError,MediaProbeError) as e:p.error(str(e))
    summary={k:v for k,v in result.items() if k not in {'history','source_inventory'}}
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
