"""Tests for backend/updater.py and backend/resolve_plugin.py (no network: the release ZIP is a local file)."""

import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import resolve_plugin  # noqa: E402
import updater  # noqa: E402


def make_install(folder: Path, version: str, files: dict):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "VERSION").write_text(version + "\n", encoding="utf-8")
    for rel, text in files.items():
        p = folder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def make_zip(path: Path, version: str, files: dict, prefix="BeatAnalyzer/"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(prefix + "VERSION", version + "\n")
        for rel, text in files.items():
            z.writestr(prefix + rel, text)
    return {"version": version, "zip": path.as_uri(), "page": ""}


class VersionTests(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(updater.newer("0.0.10", "0.0.9"))
        self.assertTrue(updater.newer("v0.1", "0.0.9"))
        self.assertFalse(updater.newer("0.1.0", "0.1"))
        self.assertFalse(updater.newer("garbage", "0.0.1"))

    def test_parse_release_needs_asset(self):
        data = {"tag_name": "0.0.3", "assets": [{"name": "BeatAnalyzer.zip", "url": "https://api/asset/1"}]}
        self.assertEqual(updater.parse_release(data)["zip"], "https://api/asset/1")
        self.assertIsNone(updater.parse_release({"tag_name": "0.0.3", "assets": []}))
        self.assertIsNone(updater.parse_release({"tag_name": "0.0.3", "prerelease": True, "assets": data["assets"]}))

    def test_parse_release_ignores_old_asset_name(self):
        # BeatThis.zip (name up to 0.0.4) is no longer uploaded and no longer taken
        old = {"tag_name": "0.0.5", "assets": [{"name": "BeatThis.zip", "url": "https://api/asset/old"}]}
        self.assertIsNone(updater.parse_release(old))
        both = {"tag_name": "0.0.5", "assets": [{"name": "BeatThis.zip", "url": "https://api/asset/old"},
                                                {"name": "BeatAnalyzer.zip", "url": "https://api/asset/new"}]}
        self.assertEqual(updater.parse_release(both)["zip"], "https://api/asset/new")

    def test_transition_script_version_matches(self):
        # the updater up to 0.0.4 installs resolve/BeatThis_Markers.lua only if its version is new
        legacy_source = resolve_plugin.PLUGIN_SOURCE.with_name(resolve_plugin.LEGACY_FILE)
        self.assertEqual(resolve_plugin.script_version(legacy_source), resolve_plugin.app_version())

    def test_script_and_app_version_match(self):
        self.assertEqual(resolve_plugin.script_version(resolve_plugin.PLUGIN_SOURCE),
                         resolve_plugin.app_version())


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "BeatAnalyzer"
        old_files = {"backend/server.py": "old", "requirements.txt": "numpy\n",
                     "dist/assets/index-OLD.js": "old js", "dist/index.html": "old html"}
        make_install(self.root, "0.0.1", old_files)
        (self.root / "venv").mkdir()
        (self.root / "venv" / "keep.txt").write_text("venv", encoding="utf-8")
        self.new_files = {"backend/server.py": "new", "requirements.txt": "numpy\n",
                          "dist/assets/index-NEW.js": "new js", "dist/index.html": "new html"}
        self.plugin_dir = self.tmp / "Scripts" / "Utility"
        self._status, self._install = resolve_plugin.status, resolve_plugin.install
        resolve_plugin.status = lambda: {"state": "missing", "path": ""}

    def tearDown(self):
        resolve_plugin.status, resolve_plugin.install = self._status, self._install

    def test_update_replaces_files_backs_up_and_keeps_venv(self):
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        result = updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)
        self.assertTrue(result["updated"])
        self.assertEqual((self.root / "VERSION").read_text().strip(), "0.0.2")
        self.assertEqual((self.root / "backend/server.py").read_text(), "new")
        self.assertFalse((self.root / "dist/assets/index-OLD.js").exists())
        self.assertTrue((self.root / "dist/assets/index-NEW.js").exists())
        backup = self.root / "update-backup" / "0.0.1"
        self.assertEqual((backup / "backend/server.py").read_text(), "old")
        self.assertTrue((backup / "dist/assets/index-OLD.js").exists())
        self.assertEqual((self.root / "venv/keep.txt").read_text(), "venv")
        self.assertFalse(result["requirements"])
        self.assertFalse((self.root / "update-temp").exists())
        self.assertIn("dist/index.html", (self.root / updater.MANIFEST).read_text())

    def test_update_that_stops_in_the_middle_is_offered_again(self):
        # the version (and requirements.txt, which starts pip) must not be new while other files are still old
        self.new_files["requirements.txt"] = "numpy\nscipy\n"
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        copy = updater.shutil.copy2

        def full(src, dst, *a, **k):
            if Path(dst) == self.root / "dist/index.html":
                raise OSError("No space left on device")
            return copy(src, dst, *a, **k)
        with mock.patch.object(updater.shutil, "copy2", full), self.assertRaises(OSError):
            updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)
        calls = []
        result = updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: calls.append(r) or True)
        self.assertEqual((result["updated"], len(calls)), (True, 1))
        self.assertEqual((self.root / "dist/index.html").read_text(), "new html")
        # the backup still has every old file, also those replaced by the first try
        backup = self.root / "update-backup" / "0.0.1"
        self.assertEqual({p.relative_to(backup).as_posix(): p.read_text().strip() for p in backup.rglob("*") if p.is_file()},
                         {"backend/server.py": "old", "requirements.txt": "numpy", "dist/assets/index-OLD.js": "old js",
                          "dist/index.html": "old html", "VERSION": "0.0.1"})

    def test_a_file_cut_off_while_copying_does_not_reach_the_backup(self):
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        copy = updater.shutil.copy2

        def cut_off(src, dst, *a, **k):
            if Path(dst) == self.root / "backend/server.py":
                Path(dst).write_text("n", encoding="utf-8")
                raise OSError("No space left on device")
            return copy(src, dst, *a, **k)
        with mock.patch.object(updater.shutil, "copy2", cut_off), self.assertRaises(OSError):
            updater.update(self.root, release=release, log=lambda *a: None)
        updater.update(self.root, release=release, log=lambda *a: None)
        self.assertEqual((self.root / "backend/server.py").read_text(), "new")
        self.assertEqual((self.root / "update-backup/0.0.1/backend/server.py").read_text(), "old")

    def test_backup_of_a_finished_update_is_replaced(self):
        # 0.0.1 -> 0.0.2, back to 0.0.1 by hand, once more: the backup belongs to the last update
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        updater.update(self.root, release=release, log=lambda *a: None)
        (self.root / "VERSION").write_text("0.0.1", encoding="utf-8")
        (self.root / "backend/server.py").write_text("old, edited", encoding="utf-8")
        updater.update(self.root, release=release, log=lambda *a: None)
        backup = self.root / "update-backup" / "0.0.1"
        self.assertEqual((backup / "backend/server.py").read_text(), "old, edited")
        self.assertEqual(sorted(p.name for p in backup.rglob("*") if p.is_file()), ["VERSION", "server.py"])

    def test_window_closed_while_pip_runs_or_old_files_go(self):
        # pip takes minutes: the update must be offered again, and pip must run again
        self.new_files["requirements.txt"] = "numpy\nscipy\n"
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)

        def closed(*a, **k):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            updater.update(self.root, release=release, log=lambda *a: None, pip=closed)
        self.assertEqual(updater.read_version(self.root), "0.0.1")
        seen = []
        with mock.patch.object(updater.shutil, "move", closed), self.assertRaises(KeyboardInterrupt):
            updater.update(self.root, release=release, log=lambda *a: None,
                           pip=lambda folder: seen.append((folder / "requirements.txt").read_text().split()) or True)
        self.assertEqual((updater.read_version(self.root), seen), ("0.0.1", [["numpy", "scipy"]]))
        updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)
        self.assertFalse((self.root / "dist/assets/index-OLD.js").exists())

    def test_failed_pip_changes_nothing(self):
        self.new_files["requirements.txt"] = "numpy\nscipy\n"
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        with self.assertRaises(updater.UpdateError) as failed:
            updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: False)
        self.assertEqual(failed.exception.code, "packages")   # the web app writes the sentence in its own language
        self.assertNotIn("update.bat", str(failed.exception))   # this text stands in the window of update.bat
        self.assertEqual((updater.read_version(self.root), (self.root / "backend/server.py").read_text()), ("0.0.1", "old"))
        self.assertFalse((self.root / "update-temp").exists())
        self.assertTrue(updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)["updated"])

    def test_only_one_update_at_a_time(self):
        # clicked again (after F5) while pip ran: the second run emptied the unpacked release, the first one then
        # removed every program file and reported success
        self.new_files["requirements.txt"] = "numpy\nscipy\n"
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        seen = []

        def pip(folder):
            seen.append(updater.busy)
            with self.assertRaises(updater.UpdateError) as second:
                updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)
            seen.append(second.exception.code)
            return True
        self.assertTrue(updater.update(self.root, release=release, log=lambda *a: None, pip=pip)["updated"])
        self.assertEqual((seen, updater.busy), ([True, "busy"], False))
        self.assertEqual((updater.read_version(self.root), (self.root / "backend/server.py").read_text()), ("0.0.2", "new"))

    def test_update_bat_next_to_the_web_app(self):
        # another process holds the lock; it is free again as soon as that process is gone, however it ended
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        code = ("import sys, time, pathlib; sys.path.insert(0, sys.argv[1]); import updater\n"
                "with updater.only_one(pathlib.Path(sys.argv[2])):\n    print('locked', flush=True); time.sleep(60)")
        other = subprocess.Popen([sys.executable, "-c", code, str(Path(updater.__file__).parent), str(self.root)],
                                 stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(other.stdout.readline().strip(), "locked")
            with self.assertRaises(updater.UpdateError) as second:
                updater.update(self.root, release=release, log=lambda *a: None)
            self.assertEqual(second.exception.code, "busy")
        finally:
            other.kill()
            other.communicate()
        self.assertTrue(updater.update(self.root, release=release, log=lambda *a: None)["updated"])

    def test_an_empty_source_removes_nothing(self):
        (self.tmp / "empty").mkdir()
        with self.assertRaises(updater.UpdateError):
            updater.copy_program(self.tmp / "empty", self.root, log=lambda *a: None)
        self.assertTrue((self.root / "dist/index.html").exists())

    def test_changed_requirements_run_pip(self):
        self.new_files["requirements.txt"] = "numpy\nscipy\n"
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        calls = []
        updater.update(self.root, release=release, log=lambda *a: None,
                       pip=lambda folder: calls.append((folder / "requirements.txt").read_text().split()) or True)
        self.assertEqual(calls, [["numpy", "scipy"]])

    def test_requirements_with_other_line_endings_do_not_run_pip(self):
        (self.root / "requirements.txt").write_bytes(b"numpy\r\n")
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        calls = []
        result = updater.update(self.root, release=release, log=lambda *a: None,
                                pip=lambda r: calls.append(r) or True)
        self.assertFalse(result["requirements"])
        self.assertEqual(calls, [])

    def test_no_update_when_current(self):
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.1", self.new_files)
        result = updater.update(self.root, release=release, log=lambda *a: None)
        self.assertFalse(result["updated"])
        self.assertEqual((self.root / "backend/server.py").read_text(), "old")

    def test_git_checkout_is_refused(self):
        (self.root / ".git").mkdir()
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        with self.assertRaises(updater.UpdateError):
            updater.update(self.root, release=release, log=lambda *a: None)

    def test_zip_with_path_outside_is_refused(self):
        bad = self.tmp / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("../evil.txt", "x")
        with self.assertRaises(updater.UpdateError):
            updater.extract_release(bad, self.tmp / "out")

    def test_outdated_plugin_is_updated(self):
        installed = []
        resolve_plugin.status = lambda: {"state": "outdated", "path": "x"}
        resolve_plugin.install = lambda: installed.append(True)
        release = make_zip(self.tmp / "BeatAnalyzer.zip", "0.0.2", self.new_files)
        updater.update(self.root, release=release, log=lambda *a: None, pip=lambda r: True)
        self.assertEqual(installed, [True])


class ResolvePluginTests(unittest.TestCase):
    def test_old_script_name_is_outdated_and_removed_by_install(self):
        d = resolve_plugin.scripts_dir(self.env, "win32")
        d.mkdir(parents=True)
        (d / "BeatThis_Markers.lua").write_text('local VERSION = "0.0.4"\n', encoding="utf-8")
        st = resolve_plugin.status(env=self.env, platform="win32")
        self.assertEqual((st["state"], st["installedVersion"]), ("outdated", "0.0.4"))
        self.assertTrue(st["legacyInstalled"])
        resolve_plugin.install(env=self.env, platform="win32")
        self.assertFalse((d / "BeatThis_Markers.lua").exists())
        self.assertTrue((d / "BeatAnalyzer_Markers.lua").exists())
        self.assertEqual(resolve_plugin.status(env=self.env, platform="win32")["state"], "current")

    def test_current_script_with_old_one_next_to_it_is_outdated(self):
        resolve_plugin.install(env=self.env, platform="win32")
        d = resolve_plugin.scripts_dir(self.env, "win32")
        (d / "BeatThis_Markers.lua").write_text('local VERSION = "0.0.5"\n', encoding="utf-8")
        self.assertEqual(resolve_plugin.status(env=self.env, platform="win32")["state"], "outdated")

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.env = {"APPDATA": str(self.tmp / "AppData"), "ProgramFiles": str(self.tmp / "Programs")}

    def test_windows_paths_and_detection(self):
        d = resolve_plugin.scripts_dir(self.env, "win32")
        self.assertEqual(d, self.tmp / "AppData" / "Blackmagic Design" / "DaVinci Resolve" / "Support"
                         / "Fusion" / "Scripts" / "Utility")
        self.assertFalse(resolve_plugin.resolve_installed(self.env, "win32"))
        (self.tmp / "Programs" / "Blackmagic Design" / "DaVinci Resolve").mkdir(parents=True)
        self.assertTrue(resolve_plugin.resolve_installed(self.env, "win32"))

    def test_install_and_status(self):
        st = resolve_plugin.status(env=self.env, platform="win32")
        self.assertEqual(st["state"], "missing")
        target = resolve_plugin.install(env=self.env, platform="win32")
        self.assertEqual(target.read_text(encoding="utf-8"), resolve_plugin.expected_script("win32"))
        self.assertFalse(target.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(resolve_plugin.status(env=self.env, platform="win32")["state"], "current")
        target.write_text('local VERSION = "0.0.0"\n', encoding="utf-8")
        st = resolve_plugin.status(env=self.env, platform="win32")
        self.assertEqual((st["state"], st["installedVersion"]), ("outdated", "0.0.0"))


if __name__ == "__main__":
    unittest.main()
