"""Offline speech configuration and guarded failure tests; no speech or downloads."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pakshi import speech_environment as env
from pakshi.workflow_stages import Services


class SpeechEnvironmentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cache = self.root / 'cache'
        snapshot = self.cache / 'hub/models--hexgrad--Kokoro-82M/snapshots' / env.MODEL_REVISION
        for name in env.FILES:
            p = snapshot / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('fixture')
        self.config = self.root / 'environment.json'
        self.config.write_text(json.dumps({'cuda_python': sys.executable, 'hf_home': str(self.cache)}))
        patcher = patch.object(env, 'CONFIG', self.config)
        patcher.start(); self.addCleanup(patcher.stop)

    def test_missing_run_cache_recovers_from_local_configuration(self):
        settings = {'cuda_python': sys.executable}
        self.assertEqual(env.resolve(settings)['hf_home'], str(self.cache))
        self.assertNotIn('hf_home', settings)

    def test_explicit_missing_cache_never_silently_falls_back(self):
        with self.assertRaisesRegex(ValueError, 'offline prerequisites missing'):
            env.resolve({'hf_home': str(self.root / 'absent')})
        (self.cache / 'hub/models--hexgrad--Kokoro-82M/snapshots' / env.MODEL_REVISION / env.FILES[-1]).unlink()
        with self.assertRaisesRegex(ValueError, 'offline prerequisites missing'):
            env.resolve({})

    def test_default_project_cache_discovery_and_missing_interpreter(self):
        self.config.unlink()
        with patch.object(env, 'ROOT', self.root), patch.dict('os.environ', {}, clear=True):
            target = self.root / 'runs/.kokoro-cache'
            target.parent.mkdir(); self.cache.rename(target)
            self.assertEqual(env.resolve({'cuda_python': sys.executable})['hf_home'], str(target))
            with self.assertRaisesRegex(ValueError, 'CUDA Python'):
                env.resolve({})

    def test_preflight_failure_stops_before_synthesis_and_preserves_limits(self):
        state = {'run_dir': str(self.root), 'settings': {'cuda_python': sys.executable}}
        with patch('pakshi.resources.run_stage', return_value=1) as guard:
            with self.assertRaisesRegex(ValueError, 'prerequisites failed'):
                Services().heavy(state, 'speech', self.root)
        self.assertEqual(guard.call_count, 1)
        command = guard.call_args.args[0]
        self.assertIn('pakshi.speech_environment', command)
        self.assertIn('HF_HOME=' + str(self.cache), command)
        self.assertIn('HF_HUB_OFFLINE=1', command)
        self.assertEqual(guard.call_args.kwargs, {'memory_mib': 4096, 'reserve_mib': 3072})
        self.assertFalse((self.root / 'speech').exists())

    def test_missing_cache_stops_before_any_guarded_process(self):
        self.config.write_text(json.dumps({'cuda_python': sys.executable, 'hf_home': str(self.root / 'missing')}))
        with patch('pakshi.resources.run_stage') as guard:
            with self.assertRaisesRegex(ValueError, 'offline prerequisites missing'):
                Services().heavy({'run_dir': str(self.root), 'settings': {}}, 'speech', self.root)
        guard.assert_not_called()
