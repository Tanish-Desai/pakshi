import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from pakshi.resources import run_stage


class ResourceTests(unittest.TestCase):
    def test_refuses_low_headroom_before_starting_service(self):
        with tempfile.TemporaryDirectory() as folder, patch('pakshi.resources.available_bytes', return_value=1024), patch('pakshi.resources.subprocess.run') as launch:
            with self.assertRaisesRegex(ValueError, 'insufficient'):
                run_stage(['/bin/true'], Path(folder)/'stage')
            launch.assert_not_called()

    def test_rejects_invalid_budget(self):
        with self.assertRaises(ValueError):
            run_stage(['/bin/true'], Path('/tmp/unused'), memory_mib=0)

    def test_memory_readiness_boundary_and_shortfall(self):
        from pakshi.resources import memory_status
        with patch('pakshi.resources.available_bytes', return_value=6 * 1024**3):
            self.assertTrue(memory_status(3072)['ready'])
        with patch('pakshi.resources.available_bytes', return_value=5 * 1024**3):
            status = memory_status(3072)
            self.assertFalse(status['ready'])
            self.assertEqual(status['shortfall_gib'], 1)
            self.assertEqual(status['required_gib'], 6)
