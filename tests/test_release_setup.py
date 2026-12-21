import os
import unittest
from unittest.mock import patch


class SetupTests(unittest.TestCase):
    def test_smoke_never_generates_or_renders(self):
        from pakshi.smoke import check
        with patch('pakshi.workflow_stages.generate', side_effect=AssertionError('model call')), \
             patch('pakshi.render.render_run', side_effect=AssertionError('render call')):
            result = check()
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['tokens'], 0)

    def test_key_reaches_only_authoring_environment(self):
        from pakshi.codex_cli import _environment
        with patch.dict(os.environ, {'CODEX_API_KEY': 'synthetic-key',
                                    'GEMINI_API_KEY': 'synthetic-other',
                                    'AWS_SECRET_ACCESS_KEY': 'synthetic-cloud'}, clear=True):
            env = _environment()
        self.assertEqual(env['CODEX_API_KEY'], 'synthetic-key')
        self.assertNotIn('GEMINI_API_KEY', env)
        self.assertNotIn('AWS_SECRET_ACCESS_KEY', env)

    def test_merged_sentence_guidance_is_in_selected_prompt(self):
        from pakshi.workflow_stages import authoring_guides
        prompt = authoring_guides(single_session=True)['prompts/single-session-code.txt']
        self.assertIn('Do not invent missing sentence/word onsets', prompt)
        self.assertIn('containing measured window', prompt)
