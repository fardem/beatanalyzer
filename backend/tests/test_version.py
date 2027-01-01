"""One version number in all places (scripts/version.py), and a release only after the tests."""

import difflib
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("version", ROOT / "scripts" / "version.py")
version = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(version)

NOW = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for name in [*version.PLACES, "CHANGELOG.md"]:
            (self.tmp / name).parent.mkdir(exist_ok=True)
            shutil.copy(ROOT / name, self.tmp / name)

    def test_every_place_has_the_version_of_the_file_VERSION(self):
        self.assertEqual(version.check(ROOT), [])

    def test_a_wrong_number_is_named(self):
        readme = self.tmp / "README.de.md"
        readme.write_text(readme.read_text(encoding="utf-8").replace(f"**Version {NOW}**", "**Version 0.0.9**"), encoding="utf-8")
        self.assertEqual(version.check(self.tmp), [f"README.de.md: ['0.0.9'] instead of {NOW}"])

    def test_set_version(self):
        log = self.tmp / "CHANGELOG.md"
        old = "# Changelog\n\n## [Unreleased]\n\n### Added\n- New.\n\n## [0.6.5] – 2026-11-20\n"
        new = old.replace("### Added", "## [99.1.0] – 2027-01-31\n\n### Added")
        for end in ("\n", "\r\n"):   # Git on Windows can check out with \r\n
            log.write_bytes(old.replace("\n", end).encode())
            for _ in range(2):   # the second time nothing changes
                version.set_version(self.tmp, "99.1.0", "2027-01-31")
                self.assertEqual(log.read_bytes().decode(), new.replace("\n", end))
        self.assertEqual(version.check(self.tmp), [])
        for name, (_, count) in version.PLACES.items():
            old, new = ((root / name).read_bytes().decode().splitlines(True) for root in (ROOT, self.tmp))
            changed = [line for line in difflib.ndiff(old, new) if line.startswith("+ ")]
            self.assertEqual((len(old), len(changed)), (len(new), count), name)

    def test_notes(self):
        (self.tmp / "CHANGELOG.md").write_text("## [Unreleased]\n\n## [1.2.0] – 2027-01-31\n\n- Two.\n\n## [1.1.0] – 2027-01-30\n\n- One.\n",
                                              encoding="utf-8")
        self.assertEqual([version.notes(self.tmp, v) for v in ("1.2.0", "1.1.0")], ["- Two.", "- One."])
        (self.tmp / "docs" / "releases").mkdir(parents=True)
        (self.tmp / "docs" / "releases" / "1.2.0.md").write_text("See the [CHANGELOG](../../CHANGELOG.md).\n", encoding="utf-8")
        self.assertEqual(version.notes(self.tmp, "1.2.0"),
                         "See the [CHANGELOG](https://github.com/fardem/beatanalyzer/blob/1.2.0/CHANGELOG.md).")

    def test_notes_have_no_line_breaks_inside_sentences(self):
        # GitHub shows every line break of a release text
        (self.tmp / "docs" / "releases").mkdir(parents=True)
        (self.tmp / "docs" / "releases" / "1.2.0.md").write_text(
            "# Title\n\nA text over\ntwo lines.\n\n## Fixed\n- One\n  and more.\n- **Two** –\n  last.\n***Three*** is\ntext.\n\n"
            "1. First\n   step.\n2. Second.\n\n| a | b |\n|---|---|\n| c | d |\n\n```\ncode\n  stays\n```\n", encoding="utf-8")
        self.assertEqual(version.notes(self.tmp, "1.2.0"),
                         "# Title\n\nA text over two lines.\n\n## Fixed\n- One and more.\n- **Two** – last. ***Three*** is text.\n\n"
                         "1. First step.\n2. Second.\n\n| a | b |\n|---|---|\n| c | d |\n\n```\ncode\n  stays\n```")

    def test_notes_from_a_checkout_with_windows_line_endings(self):
        self.assertEqual(version.unwrap("- One\r\n  more.\r\n\r\nText"), "- One more.\n\nText")

    def test_a_release_made_by_hand_without_text_gets_the_notes(self):
        release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("gh release edit", release)

    def test_a_release_waits_for_the_tests(self):
        release, tests = ((ROOT / ".github" / "workflows" / f"{name}.yml").read_text(encoding="utf-8") for name in ("release", "tests"))
        self.assertIn("uses: ./.github/workflows/tests.yml", release)
        self.assertIn("needs: tests", release)
        self.assertIn("workflow_call:", tests)


if __name__ == "__main__":
    unittest.main()
