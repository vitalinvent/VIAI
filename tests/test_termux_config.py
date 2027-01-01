import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vitalbench.config import is_termux_environment, load_config
from vitalbench.app import _prepare_ollama


class TermuxConfigTests(unittest.TestCase):
    def test_detects_termux_prefix(self):
        with patch.dict(os.environ, {"PREFIX": "/data/data/com.termux/files/usr"}, clear=True):
            self.assertTrue(is_termux_environment())

    def test_detects_termux_version_variable(self):
        with patch.dict(os.environ, {"TERMUX_VERSION": "0.118.0"}, clear=True):
            self.assertTrue(is_termux_environment())

    def test_regular_linux_is_not_termux(self):
        with patch.dict(os.environ, {"PREFIX": "/usr"}, clear=True):
            self.assertFalse(is_termux_environment())

    def test_ollama_auto_install_is_disabled_on_termux(self):
        config = type("Config", (), {"ollama_url": "http://127.0.0.1:11434"})()
        with patch.dict(os.environ, {"PREFIX": "/data/data/com.termux/files/usr"}, clear=True):
            with patch("vitalbench.app.ensure_server", return_value=(None, "Ollama unavailable")) as ensure:
                self.assertIsNone(_prepare_ollama(config, {}))
                self.assertFalse(ensure.call_args.kwargs["auto_install"])

    def test_termux_data_is_saved_outside_project_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs" / "defaults.json").write_text("{}", encoding="utf-8")
            home = root / "android-home"
            env = {
                "PREFIX": "/data/data/com.termux/files/usr",
                "HOME": str(home),
                "XDG_DATA_HOME": str(home / ".local" / "share"),
            }
            with patch.dict(os.environ, env, clear=True):
                config = load_config(root)
            self.assertEqual(config.data_dir, home / ".local" / "share" / "VIAI" / "data")
            self.assertEqual(config.upload_url, "https://vitalinvent.com/viai/api/upload.php")
            self.assertIsNone(config.upload_public_key)


if __name__ == "__main__":
    unittest.main()
