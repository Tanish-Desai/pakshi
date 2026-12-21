import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pakshi.api_authoring import generate_api, parse, payload
from pakshi.codex_cli import Request
from pakshi.workflow import initialize
from pakshi.workflow_stages import Services

VALUE = {'status': 'completed', 'artifact': 'candidate', 'issues': []}


def response(provider, value=VALUE):
    if provider == 'ollama':
        return {'done': True, 'done_reason': 'stop', 'message': {'role': 'assistant', 'content': json.dumps(value)},
                'prompt_eval_count': 20, 'eval_count': 5}
    return {'candidates': [{'finishReason': 'STOP', 'content': {'role': 'model', 'parts': [
            {'text': json.dumps(value), 'thoughtSignature': 'preserve-signature'}]}}],
            'usageMetadata': {'promptTokenCount': 20, 'candidatesTokenCount': 5, 'thoughtsTokenCount': 2}}


class APITests(unittest.TestCase):
    def test_validation_before_source_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)/'run'
            for options in ({'provider':'gemini'}, {'provider':'ollama'},
                            {'provider':'ollama','api_model':'local','ollama_url':'http://key:secret@host'}):
                with self.assertRaises(ValueError):
                    initialize('/nonexistent', r, single_session=True, **options)
                self.assertFalse(r.exists())

    def test_workflow_handoffs_reuse_history_for_both_providers(self):
        for provider in ('ollama', 'gemini'):
            with self.subTest(provider=provider), tempfile.TemporaryDirectory() as d:
                root=Path(d); note=root/'note'; note.write_text('source')
                state=initialize(note, root/'run', single_session=True, provider=provider, api_model='explicit-model')
                timing=root/'timing'; timing.write_text('{}')
                state['artifacts']['timing']={'path':str(timing), 'sha256':'timing'}
                bodies=[]
                def http(command, **kwargs):
                    bodies.append(json.loads(kwargs['input']))
                    self.assertNotIn('synthetic-key', kwargs['input'])
                    limit = 600 if len(bodies)==1 else 1800
                    self.assertGreater(kwargs['timeout'], limit-10)
                    self.assertLessEqual(kwargs['timeout'], limit)
                    return subprocess.CompletedProcess(command,0,json.dumps(response(provider)),'')
                with patch.dict(os.environ, {'GEMINI_API_KEY':'synthetic-key'}), \
                     patch('pakshi.api_authoring.subprocess.run', side_effect=http):
                    for index, stage in enumerate(('storyboard','code','code')):
                        attempt=root/f'turn-{index}';attempt.mkdir()
                        result=Services().generate(state,stage,attempt)
                        self.assertEqual(result['status'],'completed')
                        state['attempts'][stage]+=1
                conversations=list((root/'run/workflow/conversations').glob('*.json'))
                self.assertEqual(len(conversations),1)
                self.assertEqual(len(json.loads(conversations[0].read_text())['messages']),6)
                history_key='messages' if provider=='ollama' else 'contents'
                self.assertEqual([len(b[history_key]) for b in bodies],[1,3,5])
                if provider=='gemini':
                    self.assertIn('thoughtSignature',bodies[1]['contents'][1]['parts'][0])
                for attempt in root.glob('turn-*'):
                    self.assertNotIn('synthetic-key', ''.join(p.read_text() for p in attempt.rglob('*.json')))

    def test_failures_never_retry_or_replace_conversation(self):
        for fault in ('http','timeout','malformed','truncated'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d:
                root=Path(d); req=Request('one','storyboard','task','data','local',persist_session=True,
                                         session_directory=d)
                raw=response('ollama')
                if fault=='truncated':raw['done_reason']='length'
                fake=subprocess.CompletedProcess([],1 if fault=='http' else 0,
                        'bad JSON' if fault=='malformed' else json.dumps(raw),'secret server body')
                with patch('pakshi.api_authoring.subprocess.run', return_value=fake,
                           side_effect=subprocess.TimeoutExpired('http',1) if fault=='timeout' else None) as call:
                    out=generate_api(req,root/'attempt',provider='ollama',base='http://localhost:11434',history_dir=root/'history')
                self.assertEqual(out['status'],'failed');call.assert_called_once()
                history=next((root/'history').glob('*.json'))
                self.assertEqual(json.loads(history.read_text())['messages'],[])
                self.assertNotIn('secret server body', (root/'attempt/result.json').read_text())

    def test_missing_history_auth_and_tampering_stop_before_http(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); sid='11111111-1111-4111-8111-111111111111'
            req=Request('one','storyboard','task','data','local',persist_session=True,session_id=sid,session_directory=d)
            with patch('pakshi.api_authoring.subprocess.run') as http:
                out=generate_api(req,root/'missing',provider='ollama',base='http://localhost:11434',history_dir=root/'history')
                self.assertEqual(out['status'],'failed');http.assert_not_called()
            req=Request('one','storyboard','task','data','model',persist_session=True,session_directory=d)
            with patch.dict(os.environ,{},clear=True),patch('pakshi.api_authoring.subprocess.run') as http:
                out=generate_api(req,root/'auth',provider='gemini',base='http://localhost:11434',history_dir=root/'history')
                self.assertEqual(out['status'],'failed');http.assert_not_called()
            sid=out['metadata']['thread_id']
            from dataclasses import replace
            with patch('pakshi.api_authoring.subprocess.run') as http:
                out=generate_api(replace(req,session_id=sid),root/'tampered',provider='gemini',base='http://localhost:11434',
                                 history_dir=root/'history',expected_hash='wrong')
                self.assertEqual(out['status'],'failed');http.assert_not_called()
                self.assertEqual(out['metadata']['history_sha256'], 'wrong')

    def test_gemini_fallback_order_sticky_model_and_visible_history(self):
        from dataclasses import replace
        for status in (404, 429, 500, 503):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as d:
                root=Path(d); req=Request('turn','storyboard','task','data','primary',
                                          persist_session=True,session_directory=d)
                calls=[]
                def http(command, **kwargs):
                    calls.append((command[3],json.loads(kwargs['input'])))
                    if len(calls)==1:
                        return subprocess.CompletedProcess(command,1,'',json.dumps({'http_status':status}))
                    return subprocess.CompletedProcess(command,0,json.dumps(response('gemini')),'')
                with patch.dict(os.environ,{'GEMINI_API_KEY':'synthetic-key'}), \
                     patch('pakshi.api_authoring.subprocess.run',side_effect=http):
                    first=generate_api(req,root/'one',provider='gemini',base='http://localhost',
                                       history_dir=root/'history',fallback_models=['secondary','third'])
                    self.assertEqual(first['status'],'completed')
                    self.assertEqual(first['metadata']['selected_model'],'secondary')
                    second=generate_api(replace(req,session_id=first['metadata']['thread_id']),root/'two',
                          provider='gemini',base='http://localhost',history_dir=root/'history',
                          expected_hash=first['metadata']['history_sha256'],fallback_models=['secondary','third'])
                self.assertEqual(second['status'],'completed')
                self.assertIn('/primary:',calls[0][0]);self.assertIn('/secondary:',calls[1][0])
                self.assertIn('/secondary:',calls[2][0])
                self.assertEqual(len(calls[2][1]['contents']),3)
                self.assertEqual(first['metadata']['calls'][0]['http_status'],status)
                from pakshi.api_authoring import replay
                parts=response('gemini')['candidates'][0]['content']
                self.assertIn('thoughtSignature', replay([parts],['secondary'],'secondary')[0]['parts'][0])
                self.assertNotIn('thoughtSignature', replay([parts],['secondary'],'third')[0]['parts'][0])

    def test_gemini_no_fallback_for_auth_invalid_output_or_timeout(self):
        for fault in (400,401,403,'network','json','blocked','timeout'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d:
                root=Path(d); req=Request('one','storyboard','task','data','primary',persist_session=True,session_directory=d)
                raw=response('gemini')
                if fault=='blocked': raw['candidates'][0]['finishReason']='SAFETY'
                work=subprocess.CompletedProcess([],0 if fault in ('json','blocked') else 1,
                     'bad json' if fault=='json' else json.dumps(raw),
                     json.dumps({'http_status':fault}) if isinstance(fault,int) else '')
                with patch.dict(os.environ,{'GEMINI_API_KEY':'synthetic-key'}), \
                     patch('pakshi.api_authoring.subprocess.run',return_value=work,
                           side_effect=subprocess.TimeoutExpired('http',1) if fault=='timeout' else None) as http:
                    out=generate_api(req,root/'attempt',provider='gemini',base='http://localhost',
                                     history_dir=root/'history',fallback_models=['secondary'])
                self.assertEqual(out['status'],'failed');http.assert_called_once()

    def test_keys_before_models_and_prefer_successful_slot(self):
        from dataclasses import replace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);req=Request('one','storyboard','task','data','primary',persist_session=True,session_directory=d)
            calls=[]
            def http(command, **kw):
                calls.append((command[3],kw['env']['GEMINI_API_KEY']))
                if len(calls)==1:
                    return subprocess.CompletedProcess(command,1,'',json.dumps({'http_status':429}))
                return subprocess.CompletedProcess(command,0,json.dumps(response('gemini')),'')
            with patch.dict(os.environ,{'GEMINI_API_KEYS':'["synthetic-a","synthetic-b"]'},clear=True), \
                 patch('pakshi.api_authoring.subprocess.run',side_effect=http):
                first=generate_api(req,root/'one',provider='gemini',base='http://localhost',history_dir=root/'history',fallback_models=['secondary'])
                second=generate_api(replace(req,session_id=first['metadata']['thread_id']),root/'two',provider='gemini',base='http://localhost',history_dir=root/'history',fallback_models=['secondary'])
            self.assertEqual(first['status'],'completed');self.assertEqual(second['status'],'completed')
            self.assertEqual([key for _,key in calls],['synthetic-a','synthetic-b','synthetic-b'])
            self.assertTrue(all('/primary:' in url for url,_ in calls))
            self.assertEqual(first['metadata']['selected_key_slot'],1)
            for file in root.rglob('*.json'):
                self.assertNotIn('synthetic-a',file.read_text());self.assertNotIn('synthetic-b',file.read_text())

    def test_key_exhaustion_precedes_model_change(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);req=Request('one','storyboard','task','data','primary',persist_session=True,session_directory=d)
            calls=[]
            def http(command, **kw):
                calls.append((command[3],kw['env']['GEMINI_API_KEY']))
                if len(calls)<6:
                    return subprocess.CompletedProcess(command,1,'',json.dumps({'http_status':404}))
                return subprocess.CompletedProcess(command,0,json.dumps(response('gemini')),'')
            with patch.dict(os.environ,{'GEMINI_API_KEYS':'["a","b","c","d","e"]'},clear=True), \
                 patch('pakshi.api_authoring.subprocess.run',side_effect=http):
                result=generate_api(req,root/'one',provider='gemini',base='http://localhost',history_dir=root/'history',fallback_models=['secondary'])
            self.assertEqual(result['status'],'completed')
            self.assertEqual([key for _,key in calls],['a','b','c','d','e','a'])
            self.assertIn('/primary:',calls[4][0]);self.assertIn('/secondary:',calls[5][0])

    def test_key_pool_validation_and_ollama_auth_rotation(self):
        from pakshi.api_authoring import api_keys
        for value in ('[]','not-json','[""]','[1]','["a","b","c","d","e","f"]'):
            with patch.dict(os.environ,{'GEMINI_API_KEYS':value},clear=True):
                with self.assertRaises(ValueError):api_keys('gemini')
        for provider, name in (('gemini','GEMINI_API_KEYS'), ('ollama','OLLAMA_API_KEYS')):
            with patch.dict(os.environ,{name:'["a","b","c","d","e"]'},clear=True):
                self.assertEqual(api_keys(provider),['a','b','c','d','e'])
        with patch.dict(os.environ,{'GEMINI_API_KEYS':'["a","a","b"]'},clear=True):
            self.assertEqual(api_keys('gemini'),['a','b'])
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'OLLAMA_API_KEYS':'["a","b"]'},clear=True):
            root=Path(d);req=Request('one','storyboard','task','data','local',persist_session=True,session_directory=d)
            replies=[subprocess.CompletedProcess([],1,'',json.dumps({'http_status':401})),
                     subprocess.CompletedProcess([],0,json.dumps(response('ollama')),'')]
            with patch('pakshi.api_authoring.subprocess.run',side_effect=replies) as http:
                result=generate_api(req,root/'one',provider='ollama',base='https://example.test',history_dir=root/'history')
            self.assertEqual(result['status'],'completed')
            self.assertEqual([c.kwargs['env']['OLLAMA_API_KEY'] for c in http.call_args_list],['a','b'])
            with patch('pakshi.api_authoring.subprocess.run') as http:
                result=generate_api(req,root/'insecure',provider='ollama',base='http://example.test',history_dir=root/'history')
                self.assertEqual(result['status'],'failed');http.assert_not_called()

    def test_http_worker_with_local_fixture_server(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        import sys
        import pakshi.api_authoring as api
        received = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path == '/status':
                    self.send_response(429)
                    self.send_header('Retry-After','7')
                    self.end_headers()
                    self.wfile.write(json.dumps({'error':{'message':'secret error body','details':[
                        {'@type':'type.googleapis.com/google.rpc.RetryInfo','retryDelay':'12s'}]}}).encode())
                    return
                received.append((self.headers.get('x-goog-api-key'),
                                 json.loads(self.rfile.read(int(self.headers['Content-Length']))), self.headers.get('Authorization')))
                self.send_response(200); self.end_headers()
                self.wfile.write(json.dumps({'ok':True}).encode())
            def log_message(self, *args): pass
        server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            for provider in ('ollama','gemini'):
                env = {**os.environ, 'GEMINI_API_KEY':'synthetic-key', 'OLLAMA_API_KEY':'synthetic-ollama'}
                proc = subprocess.run([sys.executable,str(Path(api.__file__).resolve()),'--http',
                         f'http://127.0.0.1:{server.server_port}/api/chat',provider],
                         input='{"test":true}',capture_output=True,text=True,env=env,timeout=10)
                self.assertEqual(proc.returncode,0,proc.stderr)
                self.assertEqual(json.loads(proc.stdout),{'ok':True})
            error = subprocess.run([sys.executable,str(Path(api.__file__).resolve()),'--http',
                       f'http://127.0.0.1:{server.server_port}/status','gemini'],
                       input='{}',capture_output=True,text=True,env=env,timeout=10)
            self.assertEqual(json.loads(error.stderr), {'http_status':429,'retry_after':12})
            self.assertNotIn('secret error body', error.stdout+error.stderr)
            self.assertEqual(received[0][2],'Bearer synthetic-ollama')
            self.assertIsNone(received[0][0])
            self.assertEqual(received[1][0],'synthetic-key')
        finally:
            server.shutdown();server.server_close();thread.join()

    def test_tool_calls_blocked_and_unknown_usage_not_zero(self):
        raw=response('gemini');raw['candidates'][0]['content']['parts'].append({'functionCall':{}})
        with self.assertRaises(ValueError):parse('gemini',raw)
        raw=response('ollama');del raw['prompt_eval_count']
        self.assertIsNone(parse('ollama',raw)[2]['input_tokens'])
        self.assertNotIn('tools',payload('gemini','model',[]))
