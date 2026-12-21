"""Bounded, topic-independent animation intent and frame/lifetime validation."""
import ast
import json
import math


def frames(seconds, fps):
    if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError('duration must be finite and positive')
    return math.ceil(seconds * fps - 1e-7)


def validate(plan, segments, fps=15):
    if plan.get('format') != 'pakshi-animation-v1':
        raise ValueError('expected pakshi-animation-v1')
    entities = plan['entities']; live = set(); costs = []
    if len(plan['beats']) != len(segments):
        raise ValueError('plan must cover every speech beat exactly once')
    for key, e in entities.items():
        if not isinstance(key, str) or not key or e['type'] not in ('text', 'box', 'arrow'):
            raise ValueError('invalid entity ID or type')
        for field in ('x', 'y', 'width', 'height'):
            if not isinstance(e[field], (int, float)) or not math.isfinite(e[field]):
                raise ValueError('finite numeric bounds required')
        if e['width'] <= 0 or e['height'] <= 0 or abs(e['x'])+e['width']/2 > 6.7 or abs(e['y'])+e['height']/2 > 3.6:
            raise ValueError(f'{key}: bounds exceed safe frame')
        if e['type']=='text' and (not isinstance(e['text'],str) or not e['text'].strip()):
            raise ValueError('text content required')
        parent=e.get('inside')
        if parent and (parent not in entities or entities[parent]['type']!='box' or parent==key):
            raise ValueError('inside must reference a different box')
    for index,(beat, segment) in enumerate(zip(plan['beats'],segments)):
        if beat['id']!=segment['beat_id']:
            raise ValueError('speech beat order differs')
        cost=0
        if index==0:
            if not isinstance(beat.get('title'),str) or not beat['title'].strip() or beat.get('events'):
                raise ValueError('first beat must use established title only')
            cost=frames(.8,fps)*2+frames(2,fps)
            if len(segments)>1 and (segments[1]['start_sample']-segment['end_sample'])/24000 < 1:
                raise ValueError('title requires one-second inter-beat exit gap')
        else:
            for event in beat['events']:
                op=event['action']; ids=event.get('ids',[])
                if op in ('show','replace'):
                    key=event['target']
                    if key not in entities or key in live: raise ValueError(f'{key}: invalid entrance')
                    if op=='replace':
                        old=event['old']
                        if old not in live:raise ValueError(f'{old}: invalid replacement')
                        live.remove(old);cost+=frames(.5,fps)
                    live.add(key)
                    entrance=event.get('entrance','fade')
                    if entrance not in ('fade','draw','type'): raise ValueError('invalid entrance')
                    if entrance=='type' and entities[key]['type']!='text':raise ValueError('typing requires text')
                    seconds=max(.6,len(entities[key]['text'])*.045) if entrance=='type' else (.8 if entrance=='draw' else .5)
                    cost+=frames(seconds,fps)
                elif op=='reveal':
                    if not ids or len(set(ids))!=len(ids) or set(ids)-entities.keys() or live.intersection(ids):
                        raise ValueError('reveal requires distinct hidden entities')
                    live.update(ids)
                    cost += frames(.5,fps)
                elif op=='hold':
                    if type(event['frames']) is not int or event['frames']<1:
                        raise ValueError('positive frame count required')
                    cost += event['frames']
                elif op=='hide':
                    if not ids or len(set(ids))!=len(ids) or not set(ids)<=live:raise ValueError('hide requires distinct live IDs')
                    live.difference_update(ids);cost+=frames(.5,fps)
                elif op=='move':
                    if event['target'] not in live or event['to'] not in entities:raise ValueError('move requires live target and destination entity')
                    cost+=frames(.8,fps)
                else:raise ValueError('unknown action')
        start=math.ceil(segment['start_sample']/24000*fps-1e-7)
        end=math.ceil(segment['end_sample']/24000*fps-1e-7)
        reserve=frames(.5,fps) if index==len(segments)-1 else 0
        if cost+reserve>end-start:raise ValueError(f"{beat['id']}: visual actions exceed speech budget")
        costs.append({'beat':beat['id'],'action_frames':cost,'available_frames':end-start,'exit_frames':reserve})
    return costs


def entry_code(plan, timing_hash, segments):
    return ('from manim import Scene\nfrom pakshi.plan_runtime import play_plan\n'
            f'SPEECH_MANIFEST_SHA256 = {timing_hash!r}\n'
            f'PLAN = {plan!r}\nSEGMENTS = {segments!r}\n'
            'class MainScene(Scene):\n    def construct(self):\n        play_plan(self, PLAN, SEGMENTS)\n')


def check_entry(code, plan, timing_hash, segments):
    # The translation node cannot introduce arbitrary Python outside the shared runtime.
    if ast.dump(ast.parse(code)) != ast.dump(ast.parse(entry_code(plan,timing_hash,segments))):
        raise ValueError('code must be the documented plan entry point with exact PLAN/SEGMENTS bindings')
