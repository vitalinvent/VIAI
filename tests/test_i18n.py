import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vitalbench.i18n import SUPPORTED_LANGUAGES, set_language, t, test_title as get_test_title


class I18nTests(unittest.TestCase):
    def tearDown(self):
        set_language("en")

    def test_supported_languages_have_main_menu_and_upload_labels(self):
        for language in SUPPORTED_LANGUAGES:
            set_language(language)
            self.assertNotEqual(t("main_menu"), "main_menu")
            self.assertNotEqual(t("menu_submit"), "menu_submit")
            self.assertNotEqual(t("api_confirm"), "api_confirm")
            self.assertNotEqual(t("gui_run_all"), "gui_run_all")
            self.assertNotEqual(t("gui_confirm_heavy"), "gui_confirm_heavy")

    def test_ru_and_en_are_distinct(self):
        set_language("ru")
        russian = t("main_menu")
        set_language("en")
        english = t("main_menu")
        self.assertNotEqual(russian, english)

    def test_localized_test_names_exist_for_ru_and_english(self):
        set_language("ru")
        self.assertIn("однопоточная", get_test_title("cpu"))
        set_language("en")
        self.assertIn("single-core", get_test_title("cpu"))

    def test_language_aliases(self):
        self.assertEqual(set_language("pt-BR"), "pt")
        self.assertEqual(set_language("zh-CN"), "zh")

    def test_environment_override_normalizes_windows_locale_suffix(self):
        import os
        from unittest.mock import patch
        from vitalbench.i18n import _system_locale
        with patch.dict(os.environ, {"VIAI_LANG": "ru_RU.UTF-8"}, clear=False):
            self.assertEqual(_system_locale(), "ru")


if __name__ == "__main__":
    unittest.main()
