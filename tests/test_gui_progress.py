from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.gui import ViaiDesktopApp


def test_ollama_pull_progress_is_transient():
    line = "qwen3:4b: pulling 3e4cb1417446  28.0% (667 / 2381 MiB)"
    assert ViaiDesktopApp._is_download_progress(line)


def test_hugging_face_tqdm_progress_is_transient():
    line = "model-00001-of-00004.safetensors:  28%|████      | 667M/2.3G [00:30<01:20, 20.1MiB/s]"
    assert ViaiDesktopApp._is_download_progress(line)


def test_hugging_face_file_batch_progress_is_transient():
    line = "Fetching 4 files:  75%|███████▌  | 3/4 [00:12<00:03,  3.2s/it]"
    assert ViaiDesktopApp._is_download_progress(line)


def test_regular_benchmark_log_is_not_treated_as_download_progress():
    assert not ViaiDesktopApp._is_download_progress("AI GPU: PASS 120 tokens/s")
