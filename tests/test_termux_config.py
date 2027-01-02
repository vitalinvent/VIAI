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

    def test_termux_data_uses_home_viai_layout_and_creates_user_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            (root / "configs").mkdir(parents=True)
            (root / "configs" / "defaults.json").write_text("{}", encoding="utf-8")
            home = Path(tmp) / "android-home"
            env = {
                "PREFIX": "/data/data/com.termux/files/usr",
                "TERMUX_VERSION": "0.118.0",
                "HOME": str(home),
            }
            with patch.dict(os.environ, env, clear=True):
                config = load_config(root)
            self.assertEqual(config.data_dir, home / ".viai")
            self.assertEqual(config.db_path, home / ".viai" / "viai.sqlite3")
            self.assertEqual(config.anonymized_export_dir, home / ".viai" / "results")
            self.assertEqual(config.upload_url, "https://vitalinvent.com/viai/api/upload.php")
            self.assertIsNone(config.upload_public_key)
            self.assertTrue((home / ".viai" / "config.json").is_file())
            for folder in ("results", "logs", "cache", "temp"):
                self.assertTrue((home / ".viai" / folder).is_dir())

    def test_termux_user_config_is_loaded_and_environment_takes_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            (root / "configs").mkdir(parents=True)
            (root / "configs" / "defaults.json").write_text("{}", encoding="utf-8")
            home = Path(tmp) / "android-home"
            user_dir = home / ".viai"
            user_dir.mkdir(parents=True)
            (user_dir / "config.json").write_text(
                '{"ollama":{"url":"http://192.168.1.20:11434","model":"qwen3:0.6b"},'
                '"upload":{"public_key":"PUBLIC-KEY"}}', encoding="utf-8"
            )
            env = {"PREFIX": "/data/data/com.termux/files/usr", "HOME": str(home), "VIAI_MODEL": "qwen3:1.7b"}
            with patch.dict(os.environ, env, clear=True):
                config = load_config(root)
            self.assertEqual(config.ollama_url, "http://192.168.1.20:11434")
            self.assertEqual(config.ollama_model, "qwen3:1.7b")
            self.assertEqual(config.upload_public_key, "PUBLIC-KEY")

    def test_termux_does_not_inherit_desktop_heavy_default_llm_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            (root / "configs").mkdir(parents=True)
            (root / "configs" / "defaults.json").write_text(
                '{"ollama":{"preferred_model":"qwen3:4b"}}', encoding="utf-8"
            )
            home = Path(tmp) / "android-home"
            (home / ".viai").mkdir(parents=True)
            (home / ".viai" / "config.json").write_text(
                '{"ollama":{"model":""}}', encoding="utf-8"
            )
            env = {"PREFIX": "/data/data/com.termux/files/usr", "HOME": str(home)}
            with patch.dict(os.environ, env, clear=True):
                config = load_config(root)
            self.assertIsNone(config.ollama_model)


if __name__ == "__main__":
    unittest.main()
