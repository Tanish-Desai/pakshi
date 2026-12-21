"""Plan contract tests: no model calls or renders."""
from copy import deepcopy
import unittest
from pakshi.animation_plan import validate, entry_code, check_entry


def fixture():
    segments=[{'id':'intro.voice','duration_seconds':5,'beat_id':'intro','start_sample':0,'end_sample':120000},
              {'id':'explain.voice','duration_seconds':20,'beat_id':'explain','start_sample':144000,'end_sample':624000}]
    plan={'format':'pakshi-animation-v1','entities':{
        'old':{'type':'text','text':'Old state','x':-2,'y':0,'width':3,'height':1},
        'new':{'type':'text','text':'New state','x':-2,'y':0,'width':3,'height':1}},
        'beats':[{'id':'intro','title':'An example','events':[]},
                 {'id':'explain','events':[{'action':'show','target':'old'},
                    {'action':'replace','old':'old','target':'new'}]}]}
    return plan,segments


class PlanTests(unittest.TestCase):
    def test_replace_retires_old_and_fits(self):
        p,s=fixture();self.assertEqual(len(validate(p,s)),2)
    def test_duplicate_removal_rejected(self):
        p,s=fixture();p['beats'][1]['events'].append({'action':'hide','ids':['old']})
        with self.assertRaisesRegex(ValueError,'live'):validate(p,s)
    def test_duration_rejected(self):
        p,s=fixture();s[1]['end_sample']=s[1]['start_sample']+2400
        with self.assertRaisesRegex(ValueError,'budget'):validate(p,s)
    def test_unknown_action_and_target(self):
        for event in ({'action':'invented'},{'action':'show','target':'missing'}):
            p,s=fixture();p['beats'][1]['events']=[event]
            with self.assertRaises(ValueError):validate(p,s)
    def test_wrapper_cannot_bypass_runtime(self):
        p,s=fixture();c=entry_code(p,'hash',s);check_entry(c,p,'hash',s)
        with self.assertRaises(ValueError):check_entry(c+'\nprint("bypass")',p,'hash',s)
    def test_geometry_and_replacement(self):
        from pakshi.plan_runtime import preflight
        p,s=fixture();preflight(p,s)
        p['beats'][1]['events'][1]={'action':'show','target':'new'}
        with self.assertRaisesRegex(ValueError,'overlap'):preflight(p,s)
    def test_measured_text_overflow(self):
        from pakshi.plan_runtime import preflight
        p,s=fixture();p['entities']['old']['text']='A very long sentence '*10
        with self.assertRaisesRegex(ValueError,'geometry'):preflight(p,s)
    def test_containment(self):
        from pakshi.plan_runtime import preflight
        p,s=fixture();p['entities']['old']['inside']='container'
        p['entities']['container']={'type':'box','x':3,'y':0,'width':3,'height':2}
        p['beats'][1]['events'].insert(0,{'action':'show','target':'container'})
        with self.assertRaisesRegex(ValueError,'parent'):preflight(p,s)


class StructuredGraphTests(unittest.TestCase):
    def test_real_graph_plan_gate_and_revision(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from pakshi.workflow import initialize,execute,check_bindings
        from test_graph_workflow import FakeServices
        class Structured(FakeServices):
            def generate(self,state,stage,attempt):
                if stage=='animation_plan':
                    self.calls.append(stage)
                    return {'status':'completed','artifact':json.dumps(fixture()[0]),'issues':[]}
                return super().generate(state,stage,attempt)
            def heavy(self,state,stage,attempt):
                if stage=='speech':
                    self.calls.append(stage);p=attempt/'timing.json'
                    p.write_text(json.dumps({'segments':fixture()[1]}));return p
                return super().heavy(state,stage,attempt)
            def check_plan(self,state,plan,segments):
                validate(plan,segments)
        with TemporaryDirectory() as tmp:
            root=Path(tmp);note=root/'note.md';note.write_text('Example.');run=root/'run'
            initialize(note,run,semantic=False);services=Structured()
            result=execute(run,'start',services=services)
            def resume(result,action='approve',**extra):
                d={'action':action,'reviewer':'test human','comments':'layout revision',
                   'hashes':{k:v['sha256'] for k,v in result['state']['artifacts'].items()},**extra}
                return execute(run,'resume',d,services)
            result=resume(result)
            self.assertEqual(result['next'],['review_code'])
            self.assertEqual(services.calls,['storyboard','speech','animation_plan','code'])
            self.assertIn('storyboard',result['state']['reviews'])
            self.assertIn('animation_plan',result['state']['artifacts']);check_bindings(result['state'])
            result=resume(result,'request_changes',target='code')
            self.assertEqual(result['next'],['review_code'])
            self.assertEqual(services.calls.count('speech'),1)
            self.assertEqual(services.calls[-2:],['animation_plan','code'])

    def test_invalid_plan_repair_is_bounded(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from pakshi.workflow import initialize,execute
        from test_graph_workflow import FakeServices
        class BadPlan(FakeServices):
            def generate(self,state,stage,attempt):
                self.calls.append(stage)
                return {'status':'completed','artifact':'{}' if stage=='animation_plan' else 'synthetic','issues':[]}
            def heavy(self,state,stage,attempt):
                self.calls.append(stage);p=attempt/'timing.json'
                p.write_text(json.dumps({'segments':fixture()[1]}));return p
        with TemporaryDirectory() as tmp:
            root=Path(tmp);note=root/'note.md';note.write_text('Example');run=root/'run'
            initialize(note,run,semantic=False);services=BadPlan();r=execute(run,'start',services=services)
            d={'action':'approve','reviewer':'test human','comments':'',
               'hashes':{k:v['sha256'] for k,v in r['state']['artifacts'].items()}}
            r=execute(run,'resume',d,services)
            self.assertEqual(r['state']['attempts']['animation_plan'],10)
            self.assertEqual(services.calls.count('animation_plan'),10)
            r=execute(run,'resume',{'action':'retry','reviewer':'test human','comments':'retry after limit'},services)
            self.assertEqual(services.calls.count('animation_plan'),10)
            self.assertEqual(r['next'],['resolve_blocker'])
            self.assertNotIn('code',services.calls)


class TranslationTests(unittest.TestCase):
    def test_compact_translation_context_and_actual_entry_validation(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from pakshi.workflow import initialize,reference
        from pakshi.workflow_stages import Services
        with TemporaryDirectory() as tmp:
            root=Path(tmp);note=root/'note.md';note.write_text('A source note')
            state=initialize(note,root/'run',semantic=False);plan,segments=fixture()
            p=root/'plan.json';p.write_text(json.dumps(plan))
            t=root/'timing.json';t.write_text(json.dumps({'segments':segments}))
            state['artifacts']['animation_plan']=reference(p,'animation_plan')
            state['artifacts']['timing']=reference(t,'speech')
            attempt=root/'code-001';attempt.mkdir();requests=[]
            def generate(request,folder):
                requests.append(request)
                return {'status':'completed','artifact':json.loads(request.context)['entry_point'],
                        'metadata':{'thread_id':'session','working_directory':str(root)}}
            with patch('pakshi.workflow_stages.generate',side_effect=generate):
                result=Services().generate(state,'code',attempt)
            context=json.loads(requests[0].context)
            self.assertNotIn('source',context);self.assertNotIn('guides',context)
            check_entry(result['artifact'],plan,state['artifacts']['timing']['sha256'],segments)

    def test_shared_runtime_final_frame_without_render(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from pakshi.plan_runtime import play_plan
        plan,segments=fixture()
        scene=SimpleNamespace(time=0,camera=SimpleNamespace(frame_rate=15))
        scene.wait=lambda seconds:setattr(scene,'time',scene.time+seconds)
        class Presentation:
            def __init__(self,scene):self.visible={}
            def title_scene(self,title,speech_timeline):
                scene.wait(3.6);speech_timeline.end();scene.wait(1)
            def present(self,item,key,entrance):scene.wait(8/15);self.visible[key]=item
            def dismiss(self,*keys):
                for key in keys:del self.visible[key]
                scene.wait(8/15)
            def read_hold(self,seconds):scene.wait(__import__('math').ceil(seconds*15)/15)
            def finish(self):assert not self.visible
        with patch('pakshi.plan_runtime.Presentation',Presentation):
            play_plan(scene,plan,segments)
        self.assertAlmostEqual(scene.time,26)
