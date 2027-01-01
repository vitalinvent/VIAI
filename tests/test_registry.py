import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.registry import TESTS, PROFILES
from vitalbench.app import parse_context_sizes


class RegistryTests(unittest.TestCase):
    def test_unique_ids(self):
        ids = [test.id for test in TESTS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_profiles_reference_known_tests(self):
        ids = {test.id for test in TESTS}
        for profile, test_ids in PROFILES.items():
            with self.subTest(profile=profile):
                self.assertTrue(set(test_ids).issubset(ids))

    def test_quick_contains_required_fast_basics(self):
        self.assertTrue({"cpu", "cpu_multi", "ai_cpu_gemm", "ai_cpu_int8", "memory", "storage", "gpu", "ai_cpu", "ai_gpu"}.issubset(set(PROFILES["quick"])))

    def test_expanded_suites_cover_all_research_domains(self):
        self.assertTrue({"embeddings_v2", "rag_semantic", "rag_pipeline", "vision_pretrained", "onnx_accel", "npu", "multi_gpu_concurrent", "long_context"}.issubset(set(PROFILES["standard"])))
        self.assertEqual(len(PROFILES["standard"]), 26)
        self.assertEqual(set(PROFILES["finetune"]), {"lora", "qlora"})

    def test_llm_context_parser_accepts_k_suffix_and_defaults(self):
        self.assertEqual(parse_context_sizes("1k,4k,16k"), (1024, 4096, 16384))
        self.assertEqual(parse_context_sizes(""), (1024, 4096, 8192))

    def test_llm_context_parser_rejects_excessive_sizes(self):
        with self.assertRaises(ValueError):
            parse_context_sizes("512k")

    def test_expanded_test_catalogue_is_substantial(self):
        self.assertGreaterEqual(len(TESTS), 25)


if __name__ == "__main__":
    unittest.main()
