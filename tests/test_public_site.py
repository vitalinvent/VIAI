import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicSiteTests(unittest.TestCase):
    def test_public_landing_results_profile_and_compare_pages_exist(self):
        public = ROOT / "server" / "public" / "viai"
        for name in ("index.php", "results.php", "system.php", "compare.php", "_public.php"):
            self.assertTrue((public / name).is_file(), name)

    def test_upload_defaults_to_automatic_publication_after_validation(self):
        upload = (ROOT / "server" / "public" / "viai" / "api" / "upload.php").read_text(encoding="utf-8")
        self.assertIn("($config['auto_approve_uploads'] ?? true) === true", upload)
        self.assertIn("$moderationState = $autoApprove ? 'APPROVED' : 'PENDING';", upload)
        self.assertIn("$isPublic = $autoApprove ? 1 : 0;", upload)
        self.assertIn("'STRUCTURE_VALIDATED'", upload)
        self.assertIn("$groupCandidate = is_string($score['group'] ?? null) ? trim($score['group']) : '';", upload)

    def test_profile_exposes_scoring_inputs_before_full_test_details(self):
        profile = (ROOT / "server" / "public" / "viai" / "system.php").read_text(encoding="utf-8")
        self.assertIn("How this VIAISCORE was built", profile)
        self.assertIn("Reference baseline", profile)
        self.assertIn("Normalized ratio", profile)
        self.assertIn("Measurement:", profile)
        self.assertIn("metric-description", profile)
        self.assertIn("How this VIAISCORE was built", profile)

    def test_compare_is_capped_at_four_and_has_hardware_rows_first(self):
        compare = (ROOT / "server" / "public" / "viai" / "compare.php").read_text(encoding="utf-8")
        self.assertIn("array_slice($ids, 0, 4)", compare)
        self.assertIn("Hardware characteristics first", compare)
        self.assertIn("Metric / characteristic", compare)
        self.assertIn("Score calculation inputs", compare)
        self.assertIn("Reference baseline", compare)


    def test_future_safe_hardware_properties_are_shown_in_profiles_and_comparisons(self):
        profile = (ROOT / "server" / "public" / "viai" / "system.php").read_text(encoding="utf-8")
        compare = (ROOT / "server" / "public" / "viai" / "compare.php").read_text(encoding="utf-8")
        self.assertIn("$hardwareLabels[$key] ?? ucwords", profile)
        self.assertIn("$knownHardwareKeys = array_fill_keys", compare)
        self.assertIn("$hardwareFields[] = [$hardwareKey, $hardwareLabel", compare)

    def test_numbered_jpeg_placeholders_are_available(self):
        images = ROOT / "server" / "public" / "viai" / "assets" / "images"
        for index in range(1, 11):
            self.assertTrue((images / f"viai_{index:03}.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
