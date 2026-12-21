import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pakshi.direction import compile_direction, apply_changes
from pakshi.plan_runtime import preflight
from pakshi.workflow import initialize, execute, check_bindings
from test_graph_workflow import FakeServices

ROOT = Path(__file__).resolve().parents[1] / 'examples/direction'
SEG = [dict(beat_id='intro',start_sample=0,end_sample=120000),
       dict(beat_id='demo',start_sample=144000,end_sample=624000)]


class DirectionTests(unittest.TestCase):
    def test_cases(self):
        for name in ('binary','multi','quick'):
            data = json.loads((ROOT / (name+'.json')).read_text())
            plan, windows = compile_direction(data,SEG)
            self.assertEqual(compile_direction(data,SEG), (plan,windows))
            self.assertEqual(preflight(plan,SEG)[1],windows)
            self.assertEqual(windows[-1]['action_frames']+windows[-1]['exit_frames'],300)
            if name=='binary':
                self.assertEqual(sum('.value' in k for k in plan['entities']),9)

    def test_diagnostics(self):
        data = {'intro':'Title','demo':[{'heading':'W'*60,'caption':'M'*60},{'values':[1],'marks':{'1':'x'}}]}
        with self.assertRaises(ValueError) as exc:
            compile_direction(data,SEG)
        issues = json.loads(str(exc.exception))
        self.assertEqual(len(issues),3)
        self.assertGreater(issues[0]['measured'][0],issues[0]['allowed'][0])

    def test_long_marker_uses_available_space(self):
        state = dict(values=[9,3,7,1,8,2],marks={'0':'low/j; not checked'})
        data = {'intro':'Quick sort','demo':[state]}
        plan, _ = compile_direction(data,SEG)
        preflight(plan, SEG)
        state['caption'] = 'A caption takes the extra space.'
        with self.assertRaisesRegex(ValueError,'mark0'):
            compile_direction(data, SEG)

    def test_stale(self):
        with self.assertRaises(ValueError):
            apply_changes('abc','new','{"base":"old","changes":[{"old":"a","new":"b"}]}')

    def test_graph(self):
        class Demo(FakeServices):
            def generate(self,state,stage,attempt):
                if stage=='storyboard':
                    return super().generate(state,stage,attempt)
                self.calls.append(stage)
                ref=state['artifacts'].get(stage)
                data=(ROOT/'binary.json').read_text()
                if ref:
                    data=json.dumps(dict(base=ref['sha256'],changes=[dict(old='too small',new='smaller')]))
                return dict(status='completed',artifact=data)
            def heavy(self,state,stage,attempt):
                p=super().heavy(state,stage,attempt)
                p.write_text(json.dumps(dict(segments=SEG)))
                return p
            def check_plan(self,state,plan,segments):
                p=Path(state['artifacts']['animation_plan']['path']).with_name('resolved.json')
                p.write_text(json.dumps(dict(plan=compile_direction(plan,segments)[0])))
                return p
        with TemporaryDirectory() as tmp:
            service=Demo()
            run=Path(tmp)/'run'
            initialize(ROOT/'binary.json',run)
            result=execute(run,'start',services=service)
            for action in ['approve','request_changes']:
                refs=result['state']['artifacts']
                decision=dict(action=action,reviewer='fixture',comments='revise',target='code',
                              hashes={k:v['sha256'] for k,v in refs.items()})
                result=execute(run,'resume',decision,service)
                self.assertEqual(result['next'],['review_code'])
                check_bindings(result['state'])
            self.assertEqual(service.calls,['storyboard','speech','animation_plan','animation_plan'])
            self.assertIn('smaller',(run/'scenes.py').read_text())
