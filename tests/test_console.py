import sys
from pathlib import Path
import unittest
from contextlib import redirect_stdout
from io import StringIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.console import fmt_metric, print_results_matrix
from vitalbench.models import TestResult
from vitalbench.registry import TEST_BY_ID


class ConsoleMetricTests(unittest.TestCase):
    def test_specialist_vision_result_is_visible_without_index_metric(self):
        result = TestResult("vision_resnet50", "PASS", {"images_per_sec": 12.5, "model": "ResNet50"})
        self.assertIn("12.5 img/s", fmt_metric(result, TEST_BY_ID["vision_resnet50"]))

    def test_lora_result_is_visible_without_viaiscore_metric(self):
        result = TestResult("lora", "PASS", {"samples_per_sec": 88.0, "loss_reduction": 0.4})
        rendered = fmt_metric(result, TEST_BY_ID["lora"])
        self.assertIn("88.0 samples/s", rendered)
        self.assertIn("loss reduction=40.0%", rendered)

    def test_matrix_marks_unscored_completed_test_as_not_calibrated(self):
        output = StringIO()
        result = TestResult("vision_resnet50", "PASS", {"images_per_sec": 12.5, "model": "ResNet50"})
        with redirect_stdout(output):
            print_results_matrix({"vision_resnet50": result})
        self.assertIn("N/C", output.getvalue())
        self.assertIn("12.5 img/s", output.getvalue())

    def test_matrix_uses_dash_for_not_run_test(self):
        output = StringIO()
        with redirect_stdout(output):
            print_results_matrix({})
        self.assertIn("—", output.getvalue())

    def test_energy_and_thermal_results_show_real_units(self):
        energy = TestResult("energy", "PASS", {"energy_j": 12.0, "average_watts": 3.0, "sensor": "Intel RAPL"})
        thermal = TestResult("thermal", "PASS", {"max_temperature_c": 76.0, "max_delta_c": 8.5})
        self.assertIn("12.00 J", fmt_metric(energy, TEST_BY_ID["energy"]))
        self.assertIn("3.00 W avg", fmt_metric(energy, TEST_BY_ID["energy"]))
        self.assertIn("76.0 °C", fmt_metric(thermal, TEST_BY_ID["thermal"]))


if __name__ == "__main__":
    unittest.main()
