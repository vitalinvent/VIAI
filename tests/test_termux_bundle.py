from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TermuxBundleTests(unittest.TestCase):
    def test_installer_and_launcher_are_posix_sh(self):
        for rel in ("termux/install.sh", "termux/run.sh", "termux/verify.sh", "termux/package_source.sh", "install.sh", "viai", "run.sh"):
            content = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("[[", content, rel)
            self.assertNotIn("source ", content, rel)
            self.assertNotIn("set -o pipefail", content, rel)

    def test_installer_targets_termux_aarch64_and_no_glibc_binaries(self):
        content = (ROOT / "termux/install.sh").read_text(encoding="utf-8")
        self.assertIn("aarch64|arm64", content)
        self.assertIn("com.termux/files/usr", content)
        self.assertIn("python -m venv", content)
        self.assertNotIn("pkg install -y torch", content.lower())

    def test_termux_menu_has_required_core_actions(self):
        content = (ROOT / "vitalbench/termux_cli.py").read_text(encoding="utf-8")
        for required in ("Quick Benchmark", "Full Benchmark", "CPU Tests", "RAM Tests", "Storage Tests", "AI / LLM Tests", "View Last Results", "Upload Results", "System Information", "Settings"):
            self.assertIn(required, content)

    def test_obsolete_score_nickname_is_absent_from_source_and_docs(self):
        obsolete = "par" + "rot"
        for path in ROOT.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix.lower() in {".jpg", ".png", ".ico"}:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            self.assertNotIn(obsolete, content.lower(), str(path.relative_to(ROOT)))

    def test_source_package_excludes_host_binary_artifacts(self):
        content = (ROOT / "termux/package_source.sh").read_text(encoding="utf-8")
        self.assertIn("*.so", content)
        self.assertIn("*.dll", content)
        self.assertIn(".env", content)
        self.assertIn("*.sqlite*", content)


if __name__ == "__main__":
    unittest.main()
