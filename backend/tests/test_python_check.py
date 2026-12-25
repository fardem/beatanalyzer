"""The supported Python versions: one range, checked before venv is created (backend/python_check.py)."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import python_check as pc  # noqa: E402


class PythonCheckTests(unittest.TestCase):
    def test_check(self):
        for version in ((3, 10, 0), (3, 13, 18)):
            self.assertEqual(pc.check(version), (0, ""))
        code, text = pc.check((3, 9, 7))
        self.assertEqual(code, 1)
        self.assertIn("[ERROR] BeatAnalyzer needs Python 3.10 to 3.13, this is Python 3.9.7.", text)
        code, text = pc.check((3, 14, 0))
        self.assertEqual(code, 2)
        self.assertIn("[WARNING] BeatAnalyzer is tested with Python 3.10 to 3.13, this is Python 3.14.0.", text)

    def test_every_place_names_the_same_range(self):
        old, new = ("%d.%d" % v for v in (pc.OLDEST, pc.NEWEST))
        for name in ("requirements.txt", "install_and_run.bat", "install_and_run.sh", "README.md", "README.de.md",
                     "README.tr.md", "lang/en.json", "lang/de.json", "lang/tr.json"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(text, rf"\b{re.escape(old)} (to|bis|–) {re.escape(new)}\b", name)
            self.assertNotRegex(text, r"Python 3\.\d+ (or newer|oder neuer|veya üstü)", name)
        bat = (ROOT / "install_and_run.bat").read_text(encoding="utf-8")
        self.assertIn("(3.13 3.12 3.11 3.10)", bat)           # py launcher: the newest tested one first
        ci = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
        self.assertLessEqual({old, new}, set(re.findall(r'python: "([\d.]+)"', ci)))


if __name__ == "__main__":
    unittest.main()
