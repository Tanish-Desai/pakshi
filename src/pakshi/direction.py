"""Compile semantic snapshots to the existing checked animation runtime."""
import json
import math
from functools import lru_cache

from pakshi.animation_plan import frames, validate


def apply_changes(original, digest, response):
    patch = json.loads(response)
    if patch.get('base') == digest and patch.get('beats'):
        data = json.loads(original)
        for key, states in patch['beats'].items():
            if key not in data or states == data[key]:
                raise ValueError(f'unknown or unchanged beat {key}')
            data[key] = states
        return json.dumps(data, ensure_ascii=False)
    if patch.get('base') != digest or not patch.get('changes'):
        raise ValueError('missing changes or stale base hash')
    for change in patch['changes']:
        old, new = change['old'], change['new']
        if not old or original.count(old) != 1 or old == new:
            raise ValueError('each old string must match one unique, changed target')
        original = original.replace(old, new, 1)
    return original


@lru_cache(maxsize=512)
def measure(text):
    from manim import Text
    item = Text(text, font='DejaVu Sans', font_size=26)
    return float(item.width), float(item.height)


def layout(state, errors):
    items = {}
    if not state or set(state) - {'heading','caption','values','marks','spans','nodes','links'}:
        raise ValueError('provide a state with only supported fields')

    def add(key, kind, x, y, w, h, **extra):
        items[key] = dict(type=kind, x=x, y=y, width=w, height=h, **extra)

    def label(key, text, x, y, w, h, **extra):
        if not isinstance(text, str) or not text.strip() or len(text) > 400:
            raise ValueError(f'{key} requires 1–400 characters')
        lines = []
        for word in text.split():
            if lines and measure(lines[-1] + ' ' + word)[0] <= w:
                lines[-1] += ' ' + word
            else:
                lines.append(word)
        text = '\n'.join(lines)
        size = measure(text)
        if size[0] > w or size[1] > h:
            errors.append(dict(entity=key, measured=size, allowed=[w,h],
                               remedy='shorten label or split state'))
        add(key, 'text', x,y,w,h,text=text,wrap=401,**extra)

    if 'heading' in state:
        label('heading', state['heading'],0,2.85,13,1,color='#67E8F9')
    diagram = 'values' in state or 'nodes' in state
    if 'caption' in state:
        label('caption',state['caption'],0,-2.5 if diagram else 0,13,1.85 if diagram else 4)
    if {'marks','spans'} & state.keys() and 'values' not in state or 'links' in state and 'nodes' not in state:
        raise ValueError('marks and spans require values and links require nodes')
    if 'values' in state:
        values, marks = state['values'], state.get('marks',{})
        if 'nodes' in state or not isinstance(values,list) or not 1 <= len(values) <= 10:
            raise ValueError('use one collection of 1–10 values without nodes')
        if set(marks) - {str(i) for i in range(len(values))}:
            raise ValueError('marker index outside collection')
        step = min(1.65,13/len(values))
        for i,value in enumerate(values):
            k = str(i)
            x = (i-(len(values)-1)/2)*step
            add('cell'+k,'box',x,0,step-.06,1)
            label('value'+k,str(value),x,0,step-.25,.78,inside='cell'+k)
            label('index'+k,k,x,.93,step-.1,.58,color='#CBD5E1')
            if k in marks:
                # With no caption below the row, a third line can fit at full size.
                height = .84 if 'caption' in state else 1.48
                label('mark'+k,marks[k],x,-.58-height/2,step-.06,height,color='#FBBF24')
        occupied = set(marks)
        for left, right, text in state.get('spans', []):
            if type(left) is not int or type(right) is not int or not 0 <= left <= right < len(values):
                raise ValueError('span needs inclusive indices inside the collection')
            slots = {str(i) for i in range(left, right+1)}
            if slots & occupied:
                raise ValueError('span overlaps another span or mark')
            occupied.update(slots)
            name = f'span{left}-{right}'
            x = (left+right-len(values)+1)*step/2
            width = (right-left+1)*step-.14
            add(name,'box',x,-.72,width,.045,color='#FBBF24')
            label(name+'label',text,x,-1.2,width,.72,color='#FBBF24')
    if 'nodes' in state:
        nodes, links = state['nodes'], state.get('links',{})
        ids = [n['id'] for n in nodes]
        if not 1 <= len(ids) <= 3 or len(set(ids)) != len(ids) or set(links)-set(ids[:-1]):
            raise ValueError('use 1–3 distinct nodes and link only to the next node')
        step = 5 if len(ids)==3 else 8
        w = 3.2 if len(ids)==3 else 4.8
        for i,node in enumerate(nodes):
            k = node['id']
            if not isinstance(k,str) or not k or set(node)-{'id','label','group'}:
                raise ValueError('node needs string id, label and optional group')
            x = (i-(len(ids)-1)/2)*step
            add('box:'+k,'box',x,0,w,2.6)
            label('node:'+k,node['label'],x,-.35,w-.22,1.58,inside='box:'+k)
            if 'group' in node:
                label('group:'+k,node['group'],x,.8,w-.22,.68,inside='box:'+k,color='#67E8F9')
            if k in links:
                add('arrow:'+k,'arrow',x+step/2,0,step-w-.15,.6)
                label('link:'+k,links[k],x+step/2,1.82,step-.15,.86,color='#FBBF24')
    return items


def cue_windows(states, segment, fps, start, stop):
    """Absolute frame boundaries. Unnumbered archived plans use their original split."""
    cues = [s.get('cue') if isinstance(s, dict) else None for s in states]
    if not any(isinstance(s, dict) and 'cue' in s for s in states):
        return [start + i*(stop-start)//len(states) for i in range(len(states)+1)]
    lines = segment.get('sentences') or [{'start_sample': 0}]
    if (any(type(c) is not int or not 1 <= c <= len(lines) for c in cues)
            or cues[0] != 1 or cues != sorted(cues)):
        raise ValueError(f"{segment['beat_id']}: expected ordered integer cue on every state, "
                         f"starting at 1 through at most {len(lines)}, got {cues}")
    def frame(offset):
        return math.ceil((segment['start_sample']+offset)*fps/24000-1e-7)
    boundaries = []
    for cue in dict.fromkeys(cues):
        line = lines[cue-1]
        first = frame(line['start_sample'])
        count = cues.count(cue)
        # Multiple steps belong to this spoken sentence, even when later lines hold.
        end = min(stop, frame(line['end_sample'])) if 'end_sample' in line else stop
        boundaries.extend(first + j*(end-first)//count for j in range(count))
    return boundaries + [stop]


def compile_direction(data, segments, fps=15):
    ids = [s['beat_id'] for s in segments]
    if not isinstance(data,dict) or set(data)!=set(ids) or len(ids)<2:
        raise ValueError(f'expected title and exactly these beat IDs: {ids}')
    entities, beats, errors, live = {}, [], [], {}
    for i,(key,s) in enumerate(zip(ids,segments)):
        events = []
        beat = dict(id=key,events=events)
        beats.append(beat)
        if not i:
            beat['title'] = data[key]
            continue
        states = data[key]
        if not isinstance(states,list) or not states:
            errors.append(dict(beat=key, remedy='provide a nonempty list of states'))
            continue
        start,end = [math.ceil(s[t]*fps/24000-1e-7) for t in ('start_sample','end_sample')]
        fade = frames(.5,fps)
        windows = cue_windows(states, s, fps, start, end-(fade if i==len(ids)-1 else 0))
        for j,state in enumerate(states):
            issues = []
            try:
                state = state.copy()
                cue = state.pop('cue', None)
                parts = layout(state,issues)
            except (TypeError,KeyError,AttributeError,ValueError) as exc:
                issues.append(dict(remedy=str(exc), skipped='remaining layout for state'))
            if issues:
                errors.extend(dict(beat=key,state=j,**issue) for issue in issues)
                continue
            for k, part in parts.items():
                if 'inside' in part:
                    parent = part['inside']
                    old = live.get(parent)
                    part['inside'] = old if old and entities[old] == parts[parent] else f'{i}.{j}.{parent}'
            gone = [v for k,v in live.items() if entities[v]!=parts.get(k)]
            live = {k:v for k,v in live.items() if v not in gone}
            added = []
            for k,part in parts.items():
                if k not in live:
                    name = f'{i}.{j}.{k}'
                    live[k] = name
                    entities[name] = part
                    added.append(name)
            budget = windows[j+1] - windows[j]
            cost = fade*(bool(gone)+bool(added))
            if cost >= budget:
                errors.append(dict(beat=key,state=j,cue=cue,required_frames=cost+1,available_frames=budget,
                                   hide=gone,reveal=added,remedy='combine states or split beat'))
            first_event = len(events)
            if gone:
                events.append(dict(action='hide',ids=gone))
            if added:
                events.append(dict(action='reveal',ids=added))
            if budget>cost:
                events.append(dict(action='hold',frames=budget-cost))
            if cue is not None and cost < budget:
                events[first_event]['cue'] = dict(beat=key, sentence=cue, state=j,
                    start=windows[j], settled=windows[j]+cost, stop=windows[j+1])
    if errors:
        raise ValueError(json.dumps(errors))
    plan = dict(format='pakshi-animation-v1',entities=entities,beats=beats)
    return plan, validate(plan,segments,fps)
