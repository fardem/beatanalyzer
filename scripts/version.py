"""
The version number of BeatAnalyzer in all its places.

python scripts/version.py          checks them (exit code 1 when one differs)
python scripts/version.py 0.7.0    sets them and turns [Unreleased] of the CHANGELOG into the section of this version
python scripts/version.py --notes  prints the text of the release page
"""

import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/fardem/beatanalyzer"

# file -> (pattern with the number as group 1, how often it occurs); the CHANGELOG is the tenth place
PLACES = {
    "VERSION": (r"\A(\S+)", 1),
    "package.json": (r'^  "version": "([^"]*)"', 1),
    "package-lock.json": (r'"name": "beatanalyzer",\s+"version": "([^"]*)"', 2),
    "README.md": (r"^\*\*Version ([\d.]+)\*\*", 1),
    "README.de.md": (r"^\*\*Version ([\d.]+)\*\*", 1),
    "README.tr.md": (r"^\*\*Sürüm ([\d.]+)\*\*", 1),
    "resolve/BeatAnalyzer_Markers.lua": (r'^local VERSION = "([^"]*)"', 1),
    "resolve/BeatThis_Markers.lua": (r'^local VERSION = "([^"]*)"', 1),
}


def read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")   # bytes: the line endings stay as they are


def section(root: Path, version: str):
    """The CHANGELOG section of this version (group 1: its text), None when there is none."""
    return re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", read(root / "CHANGELOG.md"), re.M | re.S)


def check(root: Path) -> list:
    """The places that do not have the number of the file VERSION."""
    version = read(root / "VERSION").strip()
    wrong = []
    for name, (pattern, count) in PLACES.items():
        found = re.findall(pattern, read(root / name), re.M)
        if found != [version] * count:
            wrong.append(f"{name}: {found} instead of {version}")
    if not section(root, version):
        wrong.append(f"CHANGELOG.md: no section [{version}]")
    return wrong


def set_version(root: Path, new: str, date: str) -> None:
    for name, (pattern, _) in PLACES.items():
        def put(m):
            start, end = m.start(1) - m.start(), m.end(1) - m.start()
            return m.group()[:start] + new + m.group()[end:]
        (root / name).write_bytes(re.sub(pattern, put, read(root / name), flags=re.M).encode("utf-8"))
    if not section(root, new):
        log = root / "CHANGELOG.md"
        text = re.sub(r"^## \[Unreleased\](\r?\n)", rf"\g<0>\1## [{new}] – {date}\1", read(log), count=1, flags=re.M)
        log.write_bytes(text.encode("utf-8"))


def unwrap(text: str) -> str:
    """Joins the lines of a paragraph or list item: GitHub shows every line break of a release text."""
    out, code = [], False
    for line in text.splitlines():
        fence = line.lstrip().startswith("```")
        starts = fence or not line.strip() or re.match(r"\s*(#+ |[-*+] |\d+\. |\||>)", line)
        if code or starts or not out or not out[-1].strip() or re.match(r"#+ |\s*```", out[-1]):
            out.append(line)
        else:
            out[-1] += " " + line.strip()
        code ^= fence
    return "\n".join(out)


def notes(root: Path, version: str) -> str:
    """docs/releases/<version>.md when there is one, else the section of the CHANGELOG."""
    path = root / "docs" / "releases" / f"{version}.md"
    if path.exists():
        return unwrap(read(path).replace("](../../", f"]({REPO}/blob/{version}/").strip())
    found = section(root, version)
    return unwrap(found.group(1).strip()) if found else ""


def main(args: list) -> int:
    if args == ["--notes"]:
        sys.stdout.reconfigure(encoding="utf-8")
        print(notes(ROOT, read(ROOT / "VERSION").strip()))
        return 0
    if args and not (len(args) == 1 and re.fullmatch(r"\d+\.\d+\.\d+", args[0])):
        print(__doc__.strip())
        return 2
    if args:
        set_version(ROOT, args[0], datetime.date.today().isoformat())
        print("Now run: npm run build   (dist/ contains the version)")
    wrong = check(ROOT)
    print("\n".join(wrong) if wrong else f"All places have version {read(ROOT / 'VERSION').strip()}.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
