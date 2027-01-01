"""The Windows batch files: an unescaped & in echo or title runs the rest of the line as a command."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class BatchFileTests(unittest.TestCase):
    def test_no_unescaped_ampersand_in_echo_or_title(self):
        bad = []
        for bat in sorted(ROOT.glob("*.bat")):
            for no, line in enumerate(bat.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                stripped = line.strip()
                if not re.match(r"(?i)(@?echo|title)\b", stripped):
                    continue
                text = re.sub(r"\^&|&&|[12]?>&[12]?|>>?\s*\S+.*$", "", stripped)   # escaped, chained, redirects
                if "&" in text:
                    bad.append(f"{bat.name}:{no}: {stripped}")
        self.assertEqual(bad, [])


    def test_no_unescaped_parenthesis_in_echo_inside_blocks(self):
        # inside an if/else block a ")" in an echo ends the block early ("(bitte kurz warten)")
        bad = []
        for bat in sorted(ROOT.glob("*.bat")):
            depth = 0
            for no, line in enumerate(bat.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                stripped = line.strip()
                is_echo = re.match(r"(?i)@?echo\b", stripped) is not None
                if is_echo and depth > 0:
                    text = re.sub(r"\^[()]", "", stripped)
                    text = re.sub(r"\s[12]?>>?\s*\S+.*$", "", text)   # redirect at the end
                    if "(" in text or ")" in text:
                        bad.append(f"{bat.name}:{no}: {stripped}")
                if not is_echo:
                    if stripped.startswith(")"):
                        depth -= 1
                    if stripped.endswith("(") and not stripped.startswith("::") and not stripped.lower().startswith("rem"):
                        depth += 1
        self.assertEqual(bad, [])

    def test_no_bare_file_name_inside_blocks(self):
        # cmd puts %~1 and %NAME% in before it reads the block: a ")" in the value ends it
        bad = []
        for bat in sorted(ROOT.glob("*.bat")):
            depth = 0
            for no, line in enumerate(bat.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith(")"):
                    depth -= 1
                if depth > 0 and re.search(r"%~\w*\d|%(?!DATE%|TIME%)[A-Za-z_]+%", re.sub(r'"[^"]*"', "", stripped)):
                    bad.append(f"{bat.name}:{no}: {stripped}")
                if stripped.endswith("(") and not re.match(r"(?i)@?echo\b|::|rem\b", stripped):
                    depth += 1
        self.assertEqual(bad, [])

    @unittest.skipUnless(os.name == "nt", "needs cmd.exe")
    def test_run_cli_with_difficult_file_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(ROOT / "run_cli.bat", tmp)
            os.mkdir(os.path.join(tmp, "backend"))
            Path(tmp, "backend", "analyze_cli.py").write_text(
                "import os, sys\nprint('GOT', os.path.basename(sys.argv[1]))\nsys.exit('broken' in sys.argv[1])\n")

            def run(name, there=True):
                song = Path(tmp, name)
                if there:
                    song.write_bytes(b"x")
                return subprocess.run(["cmd", "/c", ".\\run_cli.bat", str(song)], cwd=tmp,
                                      stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
            for name in ("Song (Remix).mp3", "Simon & Garfunkel (Live).mp3", "100% pure! (feat. X).mp3"):
                out = run(name)
                self.assertIn(f"GOT {name}", out)
                self.assertIn("Done.", out)
            self.assertNotIn("Done.", run("broken (1).mp3"))
            self.assertIn("File not found", run("missing (1).mp3", there=False))

    def test_python_of_the_venv_is_called_directly(self):
        # activate and pip.exe hold the absolute path of the folder: after moving it they use another Python or fail
        # (start.bat still calls activate, but starts venv\\Scripts\\python.exe itself)
        for name in ("install_and_run.bat", "run_cli.bat", "update.bat", "install_and_run.sh"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?im)^\s*(call|source|\.)\b.*activate|pip\.exe|^\s*pip\b", name)
        self.assertIn('set "VENV_PIP=!VENV_PY! -m pip"', (ROOT / "install_and_run.bat").read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt", "needs bash")
    def test_install_script_for_linux(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp, "Beat Analyzer")
            Path(home, "dist").mkdir(parents=True)
            Path(home, "dist", "index.html").write_text("x")
            shutil.copy(ROOT / "install_and_run.sh", home)
            log, bin_dir, venv_module = Path(tmp, "log"), Path(tmp, "bin"), Path(tmp, "venv-package")
            bin_dir.mkdir()
            python = f"""#!/bin/bash
echo "$0 $*" >> "{log}"
if [ "$1 $2" = "-m venv" ]; then
  mkdir -p venv/bin; cp "$0" venv/bin/python; cp "$0" venv/bin/python3
  [ -e "{venv_module}" ] || exit 1   # Debian without python3-venv: a folder without activate stays behind
  touch venv/bin/activate
fi
"""
            for name in ("python3", "pip"):
                Path(bin_dir, name).write_text(python)
                Path(bin_dir, name).chmod(0o755)

            def run():
                log.write_text("")
                code = subprocess.run(["bash", "install_and_run.sh"], cwd=home, capture_output=True,
                                      env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"}).returncode
                return code, log.read_text()
            code, _ = run()
            self.assertNotEqual(code, 0)
            venv_module.touch()                       # the package is installed, the script is started again
            code, calls = run()
            self.assertEqual(code, 0, calls)
            self.assertIn("venv/bin/python -m pip install -r requirements.txt", calls)
            self.assertIn("venv/bin/python backend/server.py --open-browser", calls)
            self.assertNotIn(f"{bin_dir}/pip", calls)

    def test_install_checks_beat_this_and_numpy(self):
        text = (ROOT / "install_and_run.bat").read_text(encoding="utf-8")
        self.assertIn("import numpy", text)
        self.assertIn("beat_this.inference", text)   # the module the analyzer imports

    def test_beat_this_is_pinned_on_pypi_and_needs_no_git(self):
        def read(name):
            return (ROOT / name).read_text(encoding="utf-8")
        pin = re.search(r"^beat-this==\d+\.\d+\.\d+$", read("requirements.txt"), re.M)
        self.assertIsNotNone(pin)
        self.assertIn(f'install "{pin.group()}"', read("install_and_run.bat"))
        for name in ("requirements.txt", "install_and_run.bat", "install_and_run.sh", "debug_system.bat"):
            self.assertNotRegex(read(name), r"(?i)\bgit\b", name)


if __name__ == "__main__":
    unittest.main()
