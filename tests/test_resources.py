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
