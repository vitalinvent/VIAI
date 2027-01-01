import sys
from pathlib import Path
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.backends.ollama_setup import choose_default_model
from vitalbench.app import _prepare_ollama

GIB = 1024 ** 3


class OllamaSetupTests(unittest.TestCase):
    def test_selects_4b_with_sufficient_headroom(self):
        self.assertEqual(choose_default_model(32 * GIB, 8 * GIB, 12 * GIB), "qwen3:4b")

    def test_selects_1_7b_with_moderate_headroom(self):
        self.assertEqual(choose_default_model(16 * GIB, 0, 5 * GIB), "qwen3:1.7b")

    def test_selects_0_6b_with_low_headroom(self):
        self.assertEqual(choose_default_model(8 * GIB, 0, 2 * GIB), "qwen3:0.6b")

    def test_uses_available_memory_instead_of_total_ram_alone(self):
        self.assertEqual(choose_default_model(64 * GIB, 0, 3 * GIB), "qwen3:0.6b")

    def test_model_preparation_falls_back_automatically_after_pull_failure(self):
        client = object()
        config = SimpleNamespace(ollama_url="http://127.0.0.1:11434", ollama_model=None,
                                 embedding_model="qwen3-embedding:0.6b")
        hardware = {"ram_bytes": 32 * GIB, "ram_available_bytes": 12 * GIB,
                    "gpu_vram_bytes": 0, "gpu_memory_shared": False}
        with patch("vitalbench.app.ensure_server", return_value=(client, "available")), \
             patch("vitalbench.app.ensure_model", side_effect=[(False, "4B pull failed"), (True, "1.7B ready")]) as pull, \
             redirect_stdout(StringIO()):
            selected = _prepare_ollama(config, hardware)
        self.assertEqual(selected, "qwen3:1.7b")
        self.assertEqual([call.args[1] for call in pull.call_args_list], ["qwen3:4b", "qwen3:1.7b"])

    def test_canonical_qwen4b_is_preferred_when_memory_allows(self):
        client = object()
        config = SimpleNamespace(ollama_url="http://127.0.0.1:11434", ollama_model=None,
                                 embedding_model="qwen3-embedding:0.6b")
        hardware = {"ram_bytes": 32 * GIB, "ram_available_bytes": 12 * GIB,
                    "gpu_vram_bytes": 0, "gpu_memory_shared": False}
        with patch("vitalbench.app.ensure_server", return_value=(client, "available")), \
             patch("vitalbench.app.ensure_model", return_value=(True, "4B ready")) as pull, \
             redirect_stdout(StringIO()):
            selected = _prepare_ollama(config, hardware)
        self.assertEqual(selected, "qwen3:4b")
        pull.assert_called_once_with(client, "qwen3:4b")


if __name__ == "__main__":
    unittest.main()
