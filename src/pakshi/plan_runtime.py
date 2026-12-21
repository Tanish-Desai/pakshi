"""Geometry preflight and execution for validated animation intent. No model code."""
import json
import math
import textwrap
from manim import Text, Rectangle, Arrow
from pakshi.animation_plan import validate
from pakshi.presentation import Presentation
from pakshi.speech_timeline import SpeechTimeline


def prepare(plan):
    items={}
    for key,e in plan['entities'].items():
        color=e.get('color','#FFFFFF')
        if e['type']=='text':
            words='\n'.join(textwrap.fill(p,width=e.get('wrap',40),break_long_words=False) for p in e['text'].split('\n'))
            item=Text(words,font='DejaVu Sans',font_size=26,color=color)
        elif e['type']=='box':item=Rectangle(width=e['width'],height=e['height'],color=color)
        else:item=Arrow([-e['width']/2,0,0],[e['width']/2,0,0],buff=0,color=color)
        item.move_to([e['x'],e['y'],0])
        if item.width>e['width']+1e-6 or item.height>e['height']+1e-6:
            raise ValueError(f'{key}: measured geometry exceeds allocated bounds; reflow or enlarge area')
        items[key]=item
    return items


def preflight(plan,segments,fps=15):
    # Typing uses the actual wrapped string, not the unwrapped source length.
    from copy import deepcopy
    measured=deepcopy(plan);items=prepare(plan)
    for key,item in items.items():
        if measured['entities'][key]['type']=='text':measured['entities'][key]['text']=item.text
    costs=validate(measured,segments,fps)
    positions={k:(e['x'],e['y']) for k,e in plan['entities'].items()};live=set()
    def bounds(k):
        e=plan['entities'][k];x,y=positions[k]
        return x-e['width']/2,x+e['width']/2,y-e['height']/2,y+e['height']/2
    def layout():
        for key in live:
            a=bounds(key);parent=plan['entities'][key].get('inside')
            if parent:
                if parent not in live:raise ValueError(f'{key}: parent is not visible')
                b=bounds(parent)
                if not (b[0]+.08<=a[0] and a[1]<=b[1]-.08 and b[2]+.08<=a[2] and a[3]<=b[3]-.08):raise ValueError(f'{key}: outside parent')
            for other in live-{key}:
                if plan['entities'][key]['type']=='box' or plan['entities'][other]['type']=='box':continue
                b=bounds(other)
                if min(a[1],b[1])-max(a[0],b[0])>.01 and min(a[3],b[3])-max(a[2],b[2])>.01:raise ValueError(f'overlap: {key}, {other}')
    for beat in plan['beats'][1:]:
        for event in beat['events']:
            op=event['action'];key=event.get('target')
            if op=='replace':live.remove(event['old'])
            if op in ('show','replace'):live.add(key)
            elif op=='reveal':live.update(event['ids'])
            elif op=='hide':live.difference_update(event['ids'])
            elif op=='move':
                # Reject swept bounding rectangles crossing other occupied regions.
                old=positions[key];new=positions[event['to']]
                e=plan['entities'][key]
                for other in live-{key}:
                    if plan['entities'][other]['type']=='box':continue
                    b=bounds(other)
                    if min(max(old[0],new[0])+e['width']/2,b[1])>max(min(old[0],new[0])-e['width']/2,b[0]) and min(max(old[1],new[1])+e['height']/2,b[3])>max(min(old[1],new[1])-e['height']/2,b[2]):raise ValueError(f'move crosses {other}')
                positions[key]=new
            layout()
    return items,costs


def play_plan(scene,plan,segments):
    items,_=preflight(plan,segments,scene.camera.frame_rate)
    p=Presentation(scene);timeline=SpeechTimeline(scene,segments)
    for i,beat in enumerate(plan['beats']):
        timeline.begin(beat['id'])
        if i==0:
            p.title_scene(beat['title'],speech_timeline=timeline);continue
        for event in beat['events']:
            if 'cue' in event:
                cue = event['cue']
                actual = round(scene.time * scene.camera.frame_rate)
                print('PAKSHI_CUE ' + json.dumps(dict(cue, actual=actual)), flush=True)
                if abs(actual-cue['start']) > 1:
                    raise ValueError(f"cue started at frame {actual}, expected {cue['start']}")
            op=event['action'];key=event.get('target')
            if op=='replace':p.dismiss(event['old'])
            if op in ('show','replace'):p.present(items[key],key,entrance=event.get('entrance','fade'))
            elif op=='reveal':p.reveal({k:items[k] for k in event['ids']})
            elif op=='hold':p.read_hold((event['frames']-1e-7)/scene.camera.frame_rate)
            elif op=='hide':p.dismiss(*event['ids'])
            elif op=='move':p.action(items[key].animate.move_to(items[event['to']].get_center()),seconds=.8)
        if i==len(plan['beats'])-1 and p.visible:
            fps=scene.camera.frame_rate
            end=math.ceil(segments[i]['end_sample']/24000*fps-1e-7)
            hold=end-math.ceil(.5*fps)-round(scene.time*fps)
            if hold<0:raise ValueError('final fade cannot fit')
            if hold:p.read_hold((hold-1e-7)/fps)
            p.dismiss(*list(p.visible))
        timeline.end()
    p.finish()


if __name__ == '__main__':
    import sys
    from pathlib import Path
    try:
        plan = json.loads(Path(sys.argv[1]).read_text())
        segments = json.loads(Path(sys.argv[2]).read_text())['segments']
        if len(sys.argv) == 4:
            from pakshi.direction import compile_direction
            plan, _ = compile_direction(plan, segments)
        _, costs = preflight(plan, segments)
        if len(sys.argv) == 4:
            Path(sys.argv[3]).write_text(json.dumps(dict(plan=plan, windows=costs), indent=2))
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        print('PLAN_INVALID: ' + str(error), flush=True)
        raise SystemExit(2)
    print(json.dumps({'status':'passed','windows':costs}))
