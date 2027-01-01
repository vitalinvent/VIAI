import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench import app
from vitalbench.gui import AUTOMATIC_TEST_IDS, HEAVY_TEST_IDS
from vitalbench.registry import TESTS, PROFILES
from vitalbench.i18n import SUPPORTED_LANGUAGES, set_language, t


class GuiLauncherTests(unittest.TestCase):
    def tearDown(self):
        set_language("en")

    def test_auto_and_confirmed_heavy_sets_cover_all_catalogue_tests(self):
        all_ids = {spec.id for spec in TESTS}
        self.assertEqual(len(AUTOMATIC_TEST_IDS), 26)
        self.assertEqual(len(all_ids), 33)
        self.assertEqual(set(AUTOMATIC_TEST_IDS) | set(HEAVY_TEST_IDS), all_ids)
        self.assertTrue(set(AUTOMATIC_TEST_IDS).issubset(set(PROFILES["standard"])))

    def test_gui_labels_exist_for_all_supported_languages(self):
        for language in SUPPORTED_LANGUAGES:
            with self.subTest(language=language):
                set_language(language)
                self.assertNotEqual(t("gui_run_all"), "gui_run_all")
                self.assertNotEqual(t("gui_confirm_heavy"), "gui_confirm_heavy")

    def test_default_launcher_opens_gui(self):
        with patch("vitalbench.gui.launch_gui", return_value=17) as launcher:
            self.assertEqual(app.main([]), 17)
            launcher.assert_called_once_with(app.ROOT)

    def test_interactive_flag_selects_console(self):
        with patch.object(app, "console_main", return_value=23) as console:
            self.assertEqual(app.main(["-i"]), 23)
            console.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
