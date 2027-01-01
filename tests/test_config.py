import os
import tempfile
import unittest
from pathlib import Path
from vitalbench.config import _load_local_env

class LocalEnvTests(unittest.TestCase):
    def test_reads_local_env_without_overriding_process_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env").write_text("VIAI_TEST_LOCAL=from-file\nVIAI_TEST_KEEP=file-value\n# ignored\n", encoding="utf-8")
            old = os.environ.get("VIAI_TEST_KEEP")
            os.environ["VIAI_TEST_KEEP"] = "from-process"
            try:
                _load_local_env(root)
                self.assertEqual(os.environ["VIAI_TEST_LOCAL"], "from-file")
                self.assertEqual(os.environ["VIAI_TEST_KEEP"], "from-process")
            finally:
                os.environ.pop("VIAI_TEST_LOCAL", None)
                if old is None: os.environ.pop("VIAI_TEST_KEEP", None)
                else: os.environ["VIAI_TEST_KEEP"] = old

if __name__ == "__main__":
    unittest.main()
