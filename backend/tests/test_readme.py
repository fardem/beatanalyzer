"""The three READMEs: same outline and pictures, no dead links, nothing that no longer exists."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def parts(name):
    """(headings, images, links) of a README without its code blocks; headings are (level, text)"""
    text = re.sub(r"^ *```.*?^ *```", "", (ROOT / name).read_text(encoding="utf-8"), flags=re.M | re.S)
    headings = [(len(marks), title) for marks, title in re.findall(r"^(#+) (.+)$", text, re.M)]
    images = [a or b for a, b in re.findall(r'!\[[^\]]*\]\(([^)]+)\)|<img src="([^"]+)"', text)]
    links = re.findall(r"(?<!!)\[[^\]]*\]\(([^)]+)\)", text)
    return headings, images, links


def anchor(text):
    """The anchor GitHub gives a heading"""
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


class ReadmeTests(unittest.TestCase):
    NAMES = ("README.md", "README.de.md", "README.tr.md")

    def test_same_outline_and_pictures_in_every_language(self):
        outline = {n: ([level for level, _ in parts(n)[0]], parts(n)[1]) for n in self.NAMES}
        self.assertEqual(outline["README.de.md"], outline["README.md"])
        self.assertEqual(outline["README.tr.md"], outline["README.md"])

    def test_every_link_leads_somewhere(self):
        for name in self.NAMES:
            headings, images, links = parts(name)
            anchors = {anchor(text) for _, text in headings}
            for target in images + [t for t in links if "://" not in t]:
                with self.subTest(name, target=target):
                    self.assertTrue(target[1:] in anchors if target.startswith("#") else (ROOT / target).exists())

    def test_nothing_that_no_longer_exists(self):
        for name in self.NAMES:
            self.assertNotRegex((ROOT / name).read_text(encoding="utf-8"), r"(?i)\| *git *\||git (installieren|kurun)|install git", name)


if __name__ == "__main__":
    unittest.main()
