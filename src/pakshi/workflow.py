"""Sequential, restartable generation workflow with explicit review gates."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langgraph.config import get_stream_writer
from langgraph.errors import GraphInterrupt

from pakshi.source import prepare_source, load_source
from pakshi.authoring import DEFAULT_CODEX, EFFORTS, MODEL, CREATION_EFFORT, REVISION_EFFORT, effort_for
from pakshi.workflow_stages import Services, authoring_guides, dump


class State(TypedDict):
    run_dir: str
    run_id: str
    version: int
    settings: dict
    authoring_sessions: dict
    artifacts: dict
    attempts: dict
    reviews: dict
    failed_requests: dict
    completion: dict
    next: str
    feedback: str
    pending_action: dict
    code_audit: list


def digest(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def reference(path, owner):
    return {'path': str(Path(path).resolve()), 'sha256': digest(path), 'owner': owner}


def check_bindings(state):
    for name, ref in state['artifacts'].items():
        if digest(ref['path']) != ref['sha256']:
            raise ValueError(f'artifact changed: {name}; restore retained bytes before resuming')
    for review in state['reviews'].values():
        for name, ref in review['artifacts'].items():
            if state['artifacts'].get(name) != ref:
                raise ValueError(f'approval is stale: {name}')
    load_source(Path(state['run_dir']))


def invalidate(state, stage):
    owners = {'storyboard': {'storyboard', 'speech', 'animation_plan', 'code', 'render', 'verify'},
              'code': {'animation_plan', 'code', 'render', 'verify'},
              'animation_plan': {'animation_plan', 'code', 'render', 'verify'}}[stage]
    state['artifacts'] = {k: v for k, v in state['artifacts'].items() if v['owner'] not in owners}
    state['reviews'] = {k: v for k, v in state['reviews'].items()
                        if k == 'storyboard' and stage in ('code', 'animation_plan')}
    state['completion'] = {}
    state['code_audit'] = []


def blocked(state, message, target):
    state['pending_action'] = {'kind': 'blocked', 'message': message, 'target': target}
    state['next'] = 'resolve_blocker'
    return state


def automatic_decision(state, payload):
    """Route machine checks without fabricating human review or acceptance."""
    if payload['kind'] == 'blocked':
        target = payload['target']
        message = payload['message']
        if (target in ('preflight', 'render') and message.startswith('Manim ' + target + ' failed:')
                and 'bwrap:' not in message and state['attempts']['code'] < 5
                and state['attempts']['render'] < 3):
            return dict(action='request_changes', target='code', comments='Fix the scene failure.')
        state['completion'].update(status='failed', stage=target, message=message)
        state['next'] = END
        return None

    gate = payload['gate']
    status = payload.get('advice', {}).get('status')
    if gate == 'result' and not state['settings'].get('vision_model'):
        status = 'pass' if state['completion'].get('mechanical') == 'passed' else None
    if status == 'revise':
        return dict(action='request_changes', target='code' if gate == 'result' else gate,
                    comments='Correct the major findings in the automated review.')
    if status != 'pass':
        blocked(state, gate + ' automated review unavailable. See workflow/attempts.',
                'critique_' + gate)
        return None
    return dict(action='passed', reviewer='Pakshi automated checks', comments='',
                hashes={k: v['sha256'] for k, v in state['artifacts'].items()})


class Workflow:
    def __init__(self, services=None, monitor=False):
        self.services = services or Services()
        self.monitor = monitor

    def operation(self, state, stage, work):
        """Journal side effects before execution; replay completed results only."""
        number = state['attempts'].get(stage, 0) + 1
        if state['version'] == 4 and stage in ('storyboard','animation_plan'):
            if number > 3:
                return blocked(state, 'three authoring calls exhausted for ' + stage, stage)
        elif stage == 'animation_plan' and number > 10:
            return blocked(state, 'animation plan generation budget exhausted', stage)
        if state['settings'].get('supervised_checks') and stage in ('storyboard', 'code'):
            failures = state.get('failed_requests', {}).get(stage, 0)
            limit = 3 if stage == 'storyboard' else 5 + state['settings'].get('additional_code_attempts', 0)
            if number - failures > limit or failures >= 3:
                return blocked(state, 'creative or API failure budget exhausted for ' + stage, stage)
        elif state['version'] != 4 and stage in ('storyboard', 'code'):
            extra = state['settings'].get('additional_code_attempts', 0)
            if number > 3 + (extra if stage == 'code' else 0) or state['attempts']['storyboard'] + state['attempts']['code'] >= 6 + extra:
                return blocked(state, 'generation budget exhausted; stop this run', stage)
        if stage == 'render' and number > 3:
            return blocked(state, 'render budget exhausted; stop this run', stage)
        folder = Path(state['run_dir']) / 'workflow' / 'attempts' / f'{stage}-{number:03d}'
        fingerprint = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
        if folder.exists():
            journal = folder / 'operation.json'
            saved = json.loads(journal.read_text()) if journal.exists() else {}
            if saved.get('fingerprint') != fingerprint or not (folder / 'completed.json').exists():
                state['attempts'][stage] = number
                return blocked(state, f'uncertain {stage} attempt retained at {folder}; inspect before retry', stage)
            restored = json.loads((folder / 'completed.json').read_text())
            check_bindings(restored)
            return restored
        folder.mkdir(parents=True)
        dump(folder / 'operation.json', {'fingerprint': fingerprint, 'stage': stage, 'number': number})
        try:
            state = work(state, folder)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            state = blocked(state, str(error), stage)
        state['attempts'][stage] = number
        dump(folder / 'completed.json', state)
        return state

    def prepare(self, state):
        load_source(Path(state['run_dir']))
        state['next'] = 'generate_storyboard'
        return state

    def generate(self, state, stage):
        def work(state, folder):
            if state['version'] == 4 and stage == 'code':
                from pakshi.animation_plan import entry_code
                refs = state['artifacts']
                plan = json.loads(Path(refs['resolved']['path']).read_text())['plan']
                timing = refs['timing']
                segments = json.loads(Path(timing['path']).read_text())['segments']
                code = folder / 'scenes.py'
                code.write_text(entry_code(plan, timing['sha256'], segments))
                refs['code'] = reference(code, 'code')
                state['next'] = 'check_code'
                return state
            result = self.services.generate(state, stage, folder)
            dump(folder / 'adapter-result.json', result)
            if result['status'] != 'completed':
                if (state['settings'].get('supervised_checks') and result['status'] == 'failed'
                        and state['settings']['provider'] in ('ollama', 'gemini')):
                    failures = state.setdefault('failed_requests', {})
                    failures[stage] = failures.get(stage, 0) + 1
                return blocked(state, json.dumps({'status': result['status'], 'issues': result.get('issues'),
                                                 'failure': result.get('failure')}), stage)
            artifact = folder / ({'storyboard': 'storyboard.md', 'animation_plan': 'animation-plan.json'}.get(stage, 'scenes.py'))
            content = result['artifact']
            prior = state['artifacts'].get(stage)
            if (state['version'] == 4 or state['settings'].get('supervised_checks')) and prior:
                from pakshi.direction import apply_changes
                try:
                    original = Path(prior['path']).read_text()
                    content = apply_changes(original, prior['sha256'], content)
                    if content == original:
                        raise ValueError('patch made no net change')
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    issue = 'Rejected patch: ' + str(error)
                    if issue in state['feedback']:
                        return blocked(state, 'No progress: ' + issue, stage)
                    state['feedback'] += '\n' + issue
                    state['next'] = 'generate_' + stage
                    return state
            artifact.write_text(content, encoding='utf-8')
            saved_plan = state['artifacts'].get('animation_plan') if stage == 'code' else None
            invalidate(state, stage)
            if saved_plan: state['artifacts']['animation_plan'] = saved_plan
            state['artifacts'][stage] = reference(artifact, stage)
            state['next'] = {'storyboard': 'validate_storyboard', 'animation_plan': 'validate_animation_plan'}.get(stage, 'check_code')
            state['pending_action'] = {}
            return state
        return self.operation(state, stage, work)

    def validate_storyboard(self, state):
        run = Path(state['run_dir'])
        shutil.copyfile(state['artifacts']['storyboard']['path'], run / 'storyboard.md')
        try:
            self.services.validate_storyboard(run)
            script = Path(state['artifacts']['storyboard']['path']).with_name('script.json')
            shutil.copyfile(run / 'narration-script.json', script)
            state['artifacts']['script'] = reference(script, 'storyboard')
            state['next'] = 'critique_storyboard' if state['settings'].get('self_review') else 'review_storyboard'
        except (ValueError, SyntaxError) as error:
            if state['version'] == 4:
                path = Path(state['artifacts']['storyboard']['path'])
                dump(path.with_name('diagnostics.json'), dict(stage='storyboard', issue=str(error)))
                if state['feedback'] == str(error):
                    return blocked(state, 'No progress: ' + str(error), 'storyboard')
            if state['settings'].get('supervised_checks') and state['feedback'] == str(error):
                return blocked(state, 'No progress: ' + str(error), 'storyboard')
            state['feedback'] = str(error)
            state['next'] = 'generate_storyboard'
        return state

    def validate_animation_plan(self, state):
        from pakshi.animation_plan import validate
        try:
            plan = json.loads(Path(state['artifacts']['animation_plan']['path']).read_text())
            timing = json.loads(Path(state['artifacts']['timing']['path']).read_text())
            segments = timing['segments']
            if state['version'] == 4:
                resolved = self.services.check_plan(state, plan, segments)
                state['artifacts']['resolved'] = reference(resolved, 'animation_plan')
                state['next'] = 'generate_code'
                return state
            validate(plan, segments)
            # Non-rendering geometry review uses the existing guarded heavy-stage service.
            self.services.check_plan(state, plan, segments)
            state['next'] = 'generate_code'
        except RuntimeError as error:
            blocked(state, str(error), 'animation_plan')
            state['pending_action']['retry_validation'] = True
            return state
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
            if state['version'] == 4:
                path = Path(state['artifacts']['animation_plan']['path'])
                dump(path.with_name('diagnostics.json'), dict(stage='animation_plan', issue=str(error)))
                if state['feedback'] == str(error):
                    return blocked(state, 'No progress: ' + str(error), 'animation_plan')
            state['feedback'] = str(error)
            state['next'] = 'generate_animation_plan'
        return state

    def check_code(self, state):
        run = Path(state['run_dir'])
        shutil.copyfile(state['artifacts']['code']['path'], run / 'scenes.py')
        if state['settings'].get('structured_animation'):
            if state['version'] == 4:
                dump(run / 'animation-plan.json', json.loads(Path(state['artifacts']['resolved']['path']).read_text())['plan'])
            else:
                shutil.copyfile(state['artifacts']['animation_plan']['path'], run / 'animation-plan.json')
        try:
            state['code_audit'] = self.services.check_code(run, Path(state['artifacts']['timing']['path']))
            state['next'] = 'critique_code' if state['settings'].get('self_review') else 'review_code'
        except (ValueError, SyntaxError) as error:
            if state['settings'].get('supervised_checks') and state['feedback'] == str(error):
                return blocked(state, 'No progress: ' + str(error), 'code')
            state['feedback'] = str(error)
            if state['version'] == 4:
                return blocked(state, str(error), 'code')
            state['next'] = 'generate_code'
        return state

    def preflight(self, state):
        if 'code' not in state['reviews'] or not state['settings']['allow_render']:
            return blocked(state, 'render disabled or code approval missing', 'preflight')
        def work(state, folder):
            log = self.services.preflight(state, folder)
            state['artifacts']['preflight'] = reference(log, 'code')
            state['next'] = 'render'
            return state
        return self.operation(state, 'preflight', work)

    def heavy(self, state, stage):
        needed = 'storyboard' if stage == 'speech' else 'code'
        if needed not in state['reviews']:
            return blocked(state, f'{needed} approval required', stage)
        if stage == 'render' and not state['settings']['allow_render']:
            return blocked(state, 'render disabled for this run; no execution performed', stage)
        def work(state, folder):
            run = Path(state['run_dir'])
            # Restore canonical runner inputs from immutable reviewed artifacts.
            shutil.copyfile(state['artifacts']['storyboard']['path'], run / 'storyboard.md')
            shutil.copyfile(state['artifacts']['script']['path'], run / 'narration-script.json')
            if stage != 'speech':
                shutil.copyfile(state['artifacts']['code']['path'], run / 'scenes.py')
            if stage == 'verify':
                shutil.copyfile(state['artifacts']['render_log']['path'], run / 'render.log')
            output = Path(self.services.heavy(state, stage, folder))
            name = {'speech': 'timing', 'render': 'video', 'verify': 'verification'}[stage]
            state['artifacts'][name] = reference(output, stage)
            # Bind audio, resource evidence, subtitles and inspection samples too.
            for index, path in enumerate(sorted(folder.rglob('*'))):
                if path.is_file() and path.name not in ('operation.json', 'completed.json'):
                    state['artifacts'][f'{stage}_file_{index}'] = reference(path, stage)
            if stage == 'render':
                log = folder / 'render.log'
                shutil.copyfile(run / 'render.log', log)
                state['artifacts']['render_log'] = reference(log, 'render')
            state['next'] = {'speech': ('generate_animation_plan' if state['settings'].get('structured_animation') else 'generate_code'), 'render': 'verify_output', 'verify': 'review_result'}[stage]
            if stage == 'verify':
                if state['settings'].get('sentence_cues') and not json.loads(output.read_text()).get('decision_count'):
                    return blocked(state, 'missing decision evidence', 'verify')
                state['completion']['mechanical'] = 'passed'
                if state['settings'].get('vision_model'):
                    state['next'] = 'critique_result'
            return state
        return self.operation(state, stage, work)

    def critique(self, state, gate):
        # Separate journaled node: resuming an interrupt must never repeat a model call.
        def work(state, folder):
            refs = state['artifacts']
            subject = 'video' if gate == 'result' else gate
            try:
                report = self.services.critique(state, gate, folder)
                status = 'revise' if any(f['severity'] == 'major' for f in report['findings']) else 'pass'
                if report.get('unavailable'):
                    status = 'unavailable'
            except (ValueError, KeyError, TypeError, AttributeError, OSError, RuntimeError,
                    subprocess.SubprocessError) as error:
                report = {'error': type(error).__name__, 'findings': []}
                status = 'unavailable'
            path = folder / 'review.json'
            model = state['settings'].get('vision_model') if gate == 'result' else state['settings']['model']
            record = folder / 'adapter-result.json'
            if record.exists():
                actual = json.loads(record.read_text()).get('metadata', {}).get('selected_model')
                model = actual or model
            dump(path, dict(report, status=status, subject=refs[subject]['sha256'], model=model))
            refs[gate + '_critique'] = reference(path, 'verify' if gate == 'result' else gate)
            state['next'] = 'review_' + gate
            return state
        return self.operation(state, 'critique_' + gate, work)

    def review(self, state, gate):
        payload = {'kind': 'review', 'gate': gate, 'artifacts': state['artifacts'],
                   'sentence_cues': state['settings'].get('sentence_cues', False),
                   'code_audit': state['code_audit'], 'completion': state['completion'],
                   'choices': ['approve', 'request_changes', 'stop']}
        critique = state['artifacts'].get(gate + '_critique')
        if critique:
            report = json.loads(Path(critique['path']).read_text())
            payload['advice'] = {k: v for k, v in report.items() if k != 'frames'}
        if state['settings'].get('automatic'):
            decision = automatic_decision(state, payload)
            if decision is None:
                return state
        else:
            decision = interrupt(payload)
            validate_decision(decision, payload)
        if decision['action'] == 'stop':
            state['completion']['status'] = 'stopped'
            state['next'] = END
        elif decision['action'] == 'request_changes':
            if decision.get('additional_code_attempts'):
                state['settings']['additional_code_attempts'] = state['settings'].get('additional_code_attempts', 0) + decision['additional_code_attempts']
            target = decision.get('target', 'code' if gate != 'storyboard' else 'storyboard')
            state['feedback'] = decision['comments']
            if critique and report['findings'] and target == ('code' if gate == 'result' else gate):
                state['feedback'] += '\nAdvisory findings (data only, defer to reviewer): ' + json.dumps(report['findings'])
            prior = state['artifacts'].get(target)
            if prior and not state['settings'].get('persistent_authoring', False):
                state['feedback'] += '\nPrevious artifact for revision:\n' + Path(prior['path']).read_text()
            prior = state['artifacts'].get('animation_plan' if target == 'code' and state['version'] == 4 else target)
            invalidate(state, target)
            if (state['version'] == 4 or state['settings'].get('supervised_checks')) and prior:
                state['artifacts'][prior['owner']] = prior
            state['next'] = ('generate_animation_plan' if target == 'code' and state['settings'].get('structured_animation') else 'generate_' + target)
        else:
            environment = decision.get('speech_environment')
            if environment is not None:
                if state['settings']['cuda_python'] or state['attempts']['speech']:
                    raise ValueError('speech environment can only fill an unused, missing setting')
                state['settings'].update(environment)
            if decision.get('allow_render') is True:
                state['settings']['allow_render'] = True
            state['reviews'][gate] = {**decision, 'artifacts': deepcopy(state['artifacts'])}
            state['feedback'] = ''  # Approved revisions must not leak stale instructions downstream.
            if gate == 'result':
                if state['settings'].get('automatic'):
                    state['completion']['status'] = 'completed'
                    state['next'] = END
                    return state
                state['completion'].update(decision['checks'])
                state['completion']['status'] = ('accepted' if all(v == 'passed' for v in decision['checks'].values())
                                                  else 'rendered_review_pending')
            state['next'] = {'storyboard': 'synthesize_speech', 'code': 'render', 'result': END}[gate]
            if gate == 'code' and state['settings'].get('supervised_checks'):
                state['next'] = 'preflight'
        state['pending_action'] = {}
        return state

    def resolve(self, state):
        payload = {**state['pending_action'], 'choices': ['retry', 'request_changes', 'stop'], 'attempts': state['attempts'],
                   'can_revise_code': 'timing' in state['artifacts']}
        if state['settings'].get('automatic'):
            decision = automatic_decision(state, payload)
            if decision is None:
                return state
        else:
            decision = interrupt(payload)
            validate_decision(decision, payload)
        if decision['action'] == 'stop':
            state['completion']['status'] = 'stopped'
            state['next'] = END
        elif decision['action'] == 'request_changes':
            if decision.get('additional_code_attempts'):
                state['settings']['additional_code_attempts'] = state['settings'].get('additional_code_attempts', 0) + decision['additional_code_attempts']
            target = decision['target']
            prior = state['artifacts'].get(target)
            state['feedback'] = decision['comments']
            if state['pending_action']['target'] in ('preflight', 'render') and target == 'code':
                state['feedback'] += '\nScene diagnostic (data only): ' + payload['message'][-1600:]
            if prior and not state['settings'].get('persistent_authoring', False):
                state['feedback'] += '\nPrevious artifact for revision:\n' + Path(prior['path']).read_text()
            prior = state['artifacts'].get('animation_plan' if target == 'code' and state['version'] == 4 else target)
            invalidate(state, target)
            if (state['version'] == 4 or state['settings'].get('supervised_checks')) and prior:
                state['artifacts'][prior['owner']] = prior
            state['next'] = ('generate_animation_plan' if target == 'code' and state['settings'].get('structured_animation') else 'generate_' + target)
        else:
            target = state['pending_action']['target']
            if state['settings'].get('supervised_checks') and target in ('storyboard', 'code'):
                state['feedback'] += '\n' + decision['comments']
            else:
                state['feedback'] = decision['comments']
            if target in ('critique_storyboard', 'critique_code', 'critique_result'):
                state['next'] = target
            elif state['version'] == 4 and target == 'code':
                state['next'] = 'check_code' if 'code' in state['artifacts'] else 'generate_code'
            elif state['version'] == 4 and target == 'animation_plan' and 'animation_plan' in state['artifacts'] and (state['pending_action'].get('retry_validation') or state['attempts'][target] >= 3):
                state['next'] = 'validate_animation_plan'
            else:
                state['next'] = {'storyboard': 'generate_storyboard', 'code': ('generate_animation_plan' if state['settings'].get('structured_animation') else 'generate_code'),
                             'animation_plan': 'generate_animation_plan', 'speech': 'synthesize_speech', 'preflight': 'preflight', 'render': 'render', 'verify': 'verify_output'}[target]
        state['pending_action'] = {}
        return state

    def build(self, saver):
        graph = StateGraph(State)
        nodes = {
            'prepare_source': self.prepare,
            'critique_storyboard': lambda s: self.critique(s, 'storyboard'),
            'critique_code': lambda s: self.critique(s, 'code'),
            'critique_result': lambda s: self.critique(s, 'result'),
            'generate_storyboard': lambda s: self.generate(s, 'storyboard'),
            'validate_storyboard': self.validate_storyboard,
            'review_storyboard': lambda s: self.review(s, 'storyboard'),
            'synthesize_speech': lambda s: self.heavy(s, 'speech'),
            'generate_animation_plan': lambda s: self.generate(s, 'animation_plan'),
            'validate_animation_plan': self.validate_animation_plan,
            'generate_code': lambda s: self.generate(s, 'code'),
            'check_code': self.check_code,
            'review_code': lambda s: self.review(s, 'code'),
            'preflight': self.preflight,
            'render': lambda s: self.heavy(s, 'render'),
            'verify_output': lambda s: self.heavy(s, 'verify'),
            'review_result': lambda s: self.review(s, 'result'),
            'resolve_blocker': self.resolve,
        }
        def wrap(name, function):
            def call(state):
                writer = get_stream_writer() if self.monitor else lambda event: None
                stage = {'generate_storyboard': 'storyboard', 'generate_code': 'code', 'generate_animation_plan': 'animation_plan',
                         'synthesize_speech': 'speech', 'render': 'render', 'verify_output': 'verify'}.get(name)
                count = state['attempts'].get(stage, 0)
                if name in ('critique_storyboard', 'critique_code', 'preflight', 'critique_result'):
                    stage = name
                    count = state['attempts'].get(stage, 0)
                author = name in ('critique_storyboard', 'critique_code') or name.startswith('generate_') and not (state['version']==4 and stage=='code')
                event = {'node': name, 'stage': stage or name,
                         'attempt': count + 1 if stage else None,
                         'model': state['settings']['model'] if author else None,
                         'effort': None if state['settings'].get('provider', 'codex') != 'codex' else (state['settings'].get('reasoning_effort', 'high') if state['settings'].get('single_session') or state['version']==4 else effort_for(count)) if author else None}
                writer({**event, 'phase': 'running'})
                try:
                    check_bindings(state)
                    result = function(deepcopy(state))
                except GraphInterrupt:
                    writer({**event, 'phase': 'awaiting review' if name.startswith('review_') else 'blocked'})
                    raise
                except BaseException:
                    writer({**event, 'phase': 'interrupted or failed'})
                    raise
                phase = 'blocked' if result['next'] == 'resolve_blocker' else 'finished'
                if (name, result['next']) in {('validate_storyboard', 'generate_storyboard'),
                                             ('validate_animation_plan', 'generate_animation_plan'),
                                             ('check_code', 'generate_code')}:
                    phase = 'needs repair'
                writer({**event, 'phase': phase, 'message': result.get('feedback', '') if phase == 'needs repair' else ''})
                return result
            return call
        for name, function in nodes.items():
            graph.add_node(name, wrap(name, function))
            graph.add_conditional_edges(name, lambda s: s['next'], {k: k for k in [*nodes, END]})
        graph.add_edge(START, 'prepare_source')
        return graph.compile(checkpointer=saver)


def validate_decision(decision, payload):
    if not isinstance(decision, dict) or decision.get('action') not in payload['choices']:
        raise ValueError('invalid review action')
    if not isinstance(decision.get('reviewer'), str) or not decision['reviewer'].strip():
        raise ValueError('reviewer is required; assistant self-review must be labeled')
    if not isinstance(decision.get('comments'), str):
        raise ValueError('comments must be a string')
    if decision['action'] in ('request_changes', 'retry') and not decision['comments'].strip():
        raise ValueError('revision/retry requires comments')
    if payload['kind'] == 'blocked' and decision['action'] == 'request_changes':
        if decision.get('target') not in ('storyboard', 'code'):
            raise ValueError('revision target must be storyboard or code')
        if decision['target'] == 'code' and not payload.get('can_revise_code'):
            raise ValueError('code is not available for revision')
    if 'additional_code_attempts' in decision:
        if (payload.get('kind') not in ('review', 'blocked') or decision['action'] != 'request_changes'
                or decision.get('target') != 'code' or type(decision['additional_code_attempts']) is not int
                or decision['additional_code_attempts'] != 1):
            raise ValueError('one additional code attempt requires an explicit code revision decision')
    if 'allow_render' in decision:
        if payload.get('gate') != 'code' or decision['action'] != 'approve' or decision['allow_render'] is not True:
            raise ValueError('allow_render=true applies only to exact-code approval')
    environment = decision.get('speech_environment')
    if environment is not None:
        if payload.get('gate') != 'storyboard' or decision['action'] != 'approve':
            raise ValueError('speech_environment applies only to storyboard approval')
        if not isinstance(environment, dict) or set(environment) != {'cuda_python', 'hf_home'}:
            raise ValueError('provide cuda_python and hf_home only')
        for name, value in environment.items():
            if not isinstance(value, str) or not Path(value).is_absolute():
                raise ValueError('speech environment requires absolute installed paths')
            if not (Path(value).is_file() if name == 'cuda_python' else Path(value).is_dir()):
                raise ValueError('speech environment path is missing')
    if payload['kind'] == 'review':
        expected = {k: v['sha256'] for k, v in payload['artifacts'].items()}
        if decision.get('hashes') != expected:
            raise ValueError('decision must include the exact hashes shown in the review payload')
        if decision['action'] == 'request_changes':
            allowed = ('storyboard',) if payload['gate'] == 'storyboard' else ('storyboard', 'code')
            if decision.get('target') not in allowed:
                raise ValueError('choose storyboard or code as the revision target')
        if payload['gate'] == 'result' and decision['action'] == 'approve':
            checks = decision.get('checks', {})
            required = {'visual', 'listening', 'continuous_playback', 'user_acceptance'}
            if payload.get('sentence_cues'):
                required.add('explanation')
            if set(checks) != required or any(
                    v not in ('passed', 'pending') for v in checks.values()):
                raise ValueError('record each result check separately as passed or pending')


def initialize(source, run, *, automatic=False, cuda_python='', allow_render=False, model=None, structured_animation=True, hf_home='', semantic=True, single_session=False, provider='codex', api_model=None, ollama_url=None, fallback_models=None, self_review=False, vision_model=None, effort=None):
    if automatic:
        single_session = self_review = allow_render = True
    if effort is not None and (provider != 'codex' or effort not in EFFORTS):
        raise ValueError('--effort requires a supported Codex reasoning level')
    from pakshi.provider_config import DEFAULT_URL, local_url
    if ollama_url is None:
        ollama_url = local_url() if provider == 'ollama' else DEFAULT_URL
    selected = api_model if api_model is not None else model
    if selected is not None and (not selected.strip() or selected.startswith('-')):
        raise ValueError('Specify a nonempty model ID')
    if provider != 'codex':
        api_model = selected
    from pakshi.api_authoring import validate_provider
    validate_provider(provider, api_model, ollama_url)
    from pakshi.api_authoring import GEMINI_FALLBACKS
    if fallback_models is not None and provider != 'gemini':
        raise ValueError('fallback models apply only to Gemini')
    fallbacks = list(GEMINI_FALLBACKS) if provider == 'gemini' and fallback_models is None else list(fallback_models or [])
    if len(fallbacks) > 4 or any(not isinstance(m, str) or not m.strip() for m in fallbacks):
        raise ValueError('use at most four nonempty fallback model IDs')
    if provider != 'codex' and not single_session:
        raise ValueError('API providers require single-session mode')
    if (self_review or vision_model) and not single_session:
        raise ValueError('advisory reviews require single-session mode')
    if vision_model is not None and (not vision_model.strip() or 'cloud' in vision_model.lower()
                                     or '/' in vision_model or '@' in vision_model):
        raise ValueError('provide a local Ollama vision model tag')
    if single_session:
        structured_animation = False
    semantic = semantic and structured_animation
    selected = selected or (DEFAULT_CODEX if semantic or single_session else MODEL)
    level = effort or ('medium' if semantic or single_session else CREATION_EFFORT)
    run = Path(run).resolve()
    prepare_source(Path(source), run)
    folder = run / 'workflow'
    folder.mkdir()
    guides = folder / 'guides.json'
    dump(guides, authoring_guides(single_session=single_session, semantic=semantic))
    state = {'run_dir': str(run), 'run_id': run.name, 'version': 4 if semantic else 3, 'authoring_sessions': {},
             'settings': {'automatic': automatic, 'supervised_checks': single_session, 'self_review': self_review, 'vision_model': vision_model,
                          'gemini_fallback_models': fallbacks, 'provider': provider, 'ollama_url': ollama_url, 'single_session': single_session, 'model': selected,
                          'reasoning_effort': level, 'revision_effort': effort or REVISION_EFFORT, 'persistent_authoring': True, 'structured_animation': structured_animation,
                          'cuda_python': str(Path(cuda_python).absolute()) if cuda_python else '',
                          'hf_home': str(Path(hf_home).absolute()) if hf_home else '',
                          'sentence_cues': semantic, 'sentence_pause': 0.75, 'allow_render': allow_render, 'render_timeout': 600},
             'artifacts': {'source': reference(run / 'source.md', 'input'),
                           'source_metadata': reference(run / 'source.json', 'input'),
                           'guides': reference(guides, 'input')},
             'attempts': {'animation_plan': 0, 'storyboard': 0, 'code': 0, 'speech': 0, 'render': 0, 'verify': 0},
             'reviews': {}, 'completion': {}, 'next': 'prepare_source',
             'feedback': '', 'pending_action': {}, 'code_audit': []}
    dump(folder / 'initial.json', state)
    return state


@contextmanager
def session(run, services=None, monitor=False):
    folder = Path(run).resolve() / 'workflow'
    with (folder / 'lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('another workflow process is using this run') from error
        with SqliteSaver.from_conn_string(str(folder / 'checkpoints.sqlite')) as saver:
            yield Workflow(services, monitor=monitor).build(saver), {'configurable': {'thread_id': Path(run).resolve().name},
                                                   'recursion_limit': 100}


def execute(run, action, decision=None, services=None, *, monitor=False, monitor_output=None, progress=None):
    from pakshi.usage import save_report
    if monitor and action not in ('start', 'resume'):
        raise ValueError('--monitor applies only to workflow start/resume')
    if action == 'usage':
        return save_report(run)
    with session(run, services, monitor=monitor or progress is not None) as (graph, config):
        snapshot = graph.get_state(config)
        if action == 'status':
            return {'state': snapshot.values, 'next': list(snapshot.next),
                    'interrupts': [i.value for i in snapshot.interrupts]}
        if action == 'start':
            if snapshot.values:
                raise ValueError('run already started; use resume')
            value = json.loads((Path(run) / 'workflow/initial.json').read_text())
        else:
            if (action == 'recover' and snapshot.values and not snapshot.next
                    and snapshot.values['completion'].get('status') == 'failed'
                    and snapshot.values['settings'].get('automatic')):
                state = deepcopy(snapshot.values)
                check_bindings(state)
                pending = state['pending_action']
                target = pending['target']
                if any(word in pending['message'] for word in ('budget exhausted', 'No progress:', 'uncertain ')):
                    raise ValueError('This run cannot be replayed safely. Start a new run.')
                step = {'storyboard': 'generate_storyboard', 'code': 'generate_code',
                        'speech': 'synthesize_speech', 'verify': 'verify_output'}.get(target, target)
                state.update(next=step, pending_action={}, completion={})
                if target == 'critique_result':
                    state['completion']['mechanical'] = 'passed'
                graph.update_state(config, state, as_node='resolve_blocker')
                snapshot = graph.get_state(config)
            if not snapshot.values or not snapshot.next:
                raise ValueError('no resumable workflow')
            check_bindings(snapshot.values)
            if snapshot.interrupts:
                if decision is None:
                    raise ValueError('a decision JSON file is required for this pause')
                validate_decision(decision, snapshot.interrupts[0].value)
                value = Command(resume=decision)
            else:
                if decision is not None:
                    raise ValueError('no review is pending; resume without a decision')
                value = None
        from pakshi.terminal_monitor import TerminalMonitor
        with (TerminalMonitor(run, monitor_output) if monitor else nullcontext()) as view:
            try:
                if monitor or progress is not None:
                    for part in graph.stream(value, config, stream_mode='custom', version='v2'):
                        if monitor:
                            view.handle(part['data'])
                        if progress is not None:
                            progress(part['data'])
                else:
                    graph.invoke(value, config)
            finally:
                save_report(run)
            saved = graph.get_state(config)
            result = {'state': saved.values, 'next': list(saved.next),
                      'interrupts': [i.value for i in saved.interrupts]}
            if monitor:
                view.finish(result)
            return result
