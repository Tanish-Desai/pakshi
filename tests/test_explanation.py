import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pakshi.direction import compile_direction, apply_changes
from pakshi.workflow import initialize, validate_decision
from pakshi.workflow_stages import Services, decision_samples, visual_context

SEGMENTS = [
    dict(beat_id='title', start_sample=0, end_sample=120000),
    dict(beat_id='work', start_sample=144001, end_sample=480001, sentences=[
        dict(text='Inspect.', start_sample=0, end_sample=78000),
        dict(text='Choose and exchange.', start_sample=96000, end_sample=240000),
        dict(text='Result.', start_sample=258000, end_sample=336000)],
        evidence='line 1', visual_cue='choose before exchange')]


def direction(*cues):
    return {'title':'Demo','work':[dict(heading=str(i), cue=c, values=[1,2])
                                   for i,c in enumerate(cues)]}


class ExplanationTests(TestCase):
    def test_cairo_hold_does_not_drop_one_frame(self):
        from types import SimpleNamespace
        from pakshi.presentation import Presentation
        waits = []
        scene = SimpleNamespace(camera=SimpleNamespace(frame_rate=15), time=0,
                                get_mobject_family_members=lambda: [], wait=waits.append)
        with patch.object(Presentation, '_log'):
            Presentation(scene).read_hold((123-1e-7)/15)
        self.assertEqual(int(waits[0]/(1/15)),123)

    def test_group_evidence(self):
        from pakshi.plan_runtime import preflight
        for values in ([3,7,11,15,19,23,27,31,35], [1,2,7,9,8,3]):
            data = direction(1)
            state = data['work'][0]
            state.update(values=values,spans=[[2,5,'group']],marks={'1':'i'})
            plan,_ = compile_direction(data,SEGMENTS)
            preflight(plan,SEGMENTS)
            state['marks']['3']='j'
            with self.assertRaisesRegex(ValueError,'span overlaps'):
                compile_direction(data,SEGMENTS)
    def test_order_rounding_and_held_result(self):
        data = direction(1,2,2)
        plan, costs = compile_direction(data, SEGMENTS)
        events = plan['beats'][1]['events']
        rows = [e['cue'] for e in events if 'cue' in e]
        self.assertEqual([r['start'] for r in rows], [91,151,196])
        self.assertLess(rows[-1]['settled'], 252)
        self.assertGreater(rows[-1]['start'], rows[1]['settled'])
        self.assertEqual(costs[-1]['exit_frames'],8)
        self.assertEqual(rows[-1]['stop'],293)
        self.assertEqual(len([k for k in plan['entities'] if k.endswith('cell0')]),1)
        self.assertEqual(data,direction(1,2,2))
        self.assertIn('1.0.value0',events[0]['ids'])

    def test_cues_and_missing_fields(self):
        for cues in ((0,), (1,3,2), (1,4), (2,), (True,), (1,None)):
            with self.subTest(cues=cues), self.assertRaisesRegex(ValueError,'cue'):
                compile_direction(direction(*cues), SEGMENTS)
        data=direction(1,2)
        del data['work'][1]['cue']
        with self.assertRaisesRegex(ValueError,'cue'):
            compile_direction(data,SEGMENTS)
        with self.assertRaisesRegex(ValueError,'required_frames'):
            compile_direction(direction(*([1]*10)),SEGMENTS)

    def test_hold_and_bad_playback(self):
        plan,_=compile_direction(direction(1),SEGMENTS)
        cue=plan['beats'][-1]['events'][0]['cue']
        def inspect(actual):
            log = 'PAKSHI_CUE '+json.dumps(dict(cue,actual=actual))
            log += '\nPAKSHI_PRESENT '+json.dumps(dict(event='read_start',time=99/15))
            return decision_samples(log,SEGMENTS)
        self.assertEqual(inspect(91)[0]['frames'],[90,95,99])
        self.assertEqual(inspect(91)[0]['spoken'],'Inspect.')
        with self.assertRaisesRegex(ValueError,'mistimed'):
            inspect(80)

    def test_targeted_revision(self):
        old=direction(1)
        patch_data={'base':'abc','beats':{'work':direction(1,2)['work']}}
        result=apply_changes(json.dumps(old),'abc',json.dumps(patch_data))
        self.assertEqual(json.loads(result),direction(1,2))
        with self.assertRaises(ValueError):
            apply_changes(result,'abc',json.dumps(patch_data))

    def test_review_must_record_explanation(self):
        payload=dict(kind='review',gate='result',sentence_cues=True,choices=['approve'],artifacts={})
        checks=dict.fromkeys(['visual','listening','continuous_playback','user_acceptance'],'passed')
        decision=dict(action='approve',checks=checks,hashes={},reviewer='fixture',comments='test')
        with self.assertRaises(ValueError):
            validate_decision(decision,payload)
        checks['explanation']='pending'
        validate_decision(decision,payload)

    def test_author_inputs(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            note=root/'note.md'
            note.write_text('example\nqualification')
            state=initialize(note,root/'run')
            with patch('pakshi.workflow_stages.generate',return_value={
                    'status':'completed','artifact':'example','metadata':{}}) as call:
                Services().generate(state,'storyboard',root/'run')
                request=call.call_args.args[0]
                ctx=json.loads(request.context)
                self.assertEqual(ctx['source'],'1 example\n2 qualification')
                self.assertEqual(request.model,'gpt-6.1-sol')
                self.assertEqual(request.reasoning_effort,'medium')
                self.assertNotIn('guides',ctx)
                self.assertNotIn('presentation.md',request.instructions)
        story='# Title\n### Beat work\n'+''.join(
            f'- **{label}:** evidence\n' for label in ['Before','Visual evidence','Sequence','After'])
        ctx=visual_context(story, SEGMENTS[1:], 'rules')
        self.assertEqual(ctx['beats']['work']['sentences'][1],[2,'Choose and exchange.',4,10])
        self.assertNotIn('storyboard',ctx)
