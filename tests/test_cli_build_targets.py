from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CliBuildTargetTests(unittest.TestCase):
    def test_windows_cli_is_a_console_build_of_the_dedicated_launcher(self):
        script = (ROOT / "build_console_windows.bat").read_text(encoding="utf-8")
        self.assertIn("--console", script)
        self.assertIn("main_cli.py", script)
        self.assertIn("VIAI-CLI.exe", script)
        self.assertNotIn("--noconsole", script)

    def test_windows_release_contains_separate_gui_and_cli_binaries(self):
        script = (ROOT / "build_windows_release.bat").read_text(encoding="utf-8")
        self.assertIn("VIAI.exe", script)
        self.assertIn("VIAI-CLI.exe", script)
        self.assertIn("build_windows.bat", script)
        self.assertIn("build_console_windows.bat", script)

    def test_linux_build_produces_console_and_gui_separately(self):
        script = (ROOT / "build_portable_linux.sh").read_text(encoding="utf-8")
        self.assertIn("--console", script)
        self.assertIn("--noconsole", script)
        self.assertIn("main_cli.py", script)
        self.assertIn("main.py", script)

    def test_dedicated_cli_entrypoint_invokes_console_main_without_gui(self):
        script = (ROOT / "main_cli.py").read_text(encoding="utf-8")
        self.assertIn("from vitalbench.app import console_main", script)
        self.assertNotIn("launch_gui", script)


if __name__ == "__main__":
    unittest.main()
