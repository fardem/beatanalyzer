"""
Update BeatAnalyzer from the newest GitHub release.

The release ZIP (BeatAnalyzer.zip) is built by .github/workflows/release.yml for every version tag.
Files the update replaces or removes go to update-backup/<old version>/ first. venv/ and files
that are not part of a release stay untouched. A Git checkout is not updated (use git pull there).

Command line: python backend/updater.py [check|update]
Private repository: set BEATANALYZER_GITHUB_TOKEN to a token with read access to the repository.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import resolve_plugin  # noqa: E402

GITHUB_REPO = "fardem/beatanalyzer"
RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASE_ASSET = "BeatAnalyzer.zip"
TEMP_DIR = "update-temp"
BACKUP_DIR = "update-backup"
MANIFEST = ".beatthis-files"           # program files of the installed release, one path per line
KEEP = {"venv", TEMP_DIR, BACKUP_DIR, "install_log.txt", ".git"}


class UpdateError(Exception):
    """code: "packages" or "busy" – the web app has its own sentence for these"""
    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


def version_key(v: str) -> tuple:
    m = re.match(r"^v?(\d+(?:\.\d+)*)$", (v or "").strip())
    if not m:
        return (-1,)
    parts = [int(x) for x in m.group(1).split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def newer(a: str, b: str) -> bool:
    return version_key(a) > version_key(b)


def read_version(folder: Path) -> str:
    return resolve_plugin.app_version(folder)


def _headers(accept: str) -> dict:
    h = {"User-Agent": "BeatAnalyzer-Updater", "Accept": accept}
    token = (os.environ.get("BEATANALYZER_GITHUB_TOKEN") or os.environ.get("BEATTHIS_GITHUB_TOKEN") or "").strip()
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _get(url: str, accept: str = "application/vnd.github+json", timeout: float = 15) -> bytes:
    req = urllib.request.Request(url, headers=_headers(accept))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_release(data: dict) -> Optional[dict]:
    tag = str(data.get("tag_name") or "").strip()
    if not tag or data.get("draft") or data.get("prerelease") or version_key(tag) == (-1,):
        return None
    assets = {a.get("name"): a for a in data.get("assets", [])}
    asset = assets.get(RELEASE_ASSET)
    if not asset:
        return None
    # The API URL of the asset works for public repositories and, with a token, for private ones.
    return {"version": tag.lstrip("v"), "zip": asset.get("url") or asset.get("browser_download_url"),
            "page": data.get("html_url") or ""}


def latest_release(timeout: float = 10) -> Optional[dict]:
    try:
        return parse_release(json.loads(_get(RELEASE_API, timeout=timeout)))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdateError("No release found (or the repository is private and "
                              "BEATANALYZER_GITHUB_TOKEN is not set).") from e
        raise UpdateError(f"GitHub answers with HTTP {e.code}.") from e
    except OSError as e:
        raise UpdateError(f"GitHub not reachable: {e}") from e


def check(root: Path = PROJECT_ROOT, fetch: Callable[[], Optional[dict]] = latest_release) -> dict:
    current = read_version(root)
    try:
        release = fetch()
    except UpdateError as e:
        return {"current": current, "latest": None, "available": False, "error": str(e)}
    if not release:
        return {"current": current, "latest": None, "available": False, "error": "No release found."}
    return {"current": current, "latest": release["version"], "available": newer(release["version"], current),
            "page": release["page"], "zip": release["zip"]}


def download(url: str, dest: Path, timeout: float = 30):
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=_headers("application/octet-stream"))
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 16)


def extract_release(zip_path: Path, dest: Path) -> Path:
    """Unpack and return the folder with the file VERSION; entries outside dest are refused."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    root = dest.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            target = (dest / member).resolve()
            if target != root and root not in target.parents:
                raise UpdateError(f"Invalid path in the ZIP: {member}")
        z.extractall(dest)
    for cand in [dest, *sorted(p for p in dest.iterdir() if p.is_dir())]:
        if (cand / "VERSION").is_file() and (cand / "backend" / "server.py").is_file():
            return cand
    raise UpdateError("The ZIP contains no BeatAnalyzer (VERSION or backend/server.py missing).")


def release_files(folder: Path) -> list:
    out = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if p.is_file() and rel.parts[0] not in KEEP and rel.as_posix() != MANIFEST:
            out.append(rel.as_posix())
    return out


def read_manifest(folder: Path) -> list:
    try:
        return [x for x in (folder / MANIFEST).read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        return []


def requirements_changed(src: Path, dst: Path) -> bool:
    def text(folder: Path) -> bytes:
        # CRLF and LF count as equal: an editor on Windows must not trigger a pip install
        p = folder / "requirements.txt"
        return p.read_bytes().replace(b"\r\n", b"\n").strip() if p.is_file() else b""
    return text(src) != text(dst)


def copy_program(src: Path, dst: Path, log=print) -> dict:
    """
    Copy the files of the new release to dst. Replaced files and program files of the old release that
    the new one has no more go to update-backup/<old version>/. Without a manifest (first update)
    the old files under dist/ count as program files, because their names change with every build.
    VERSION is replaced at the very end: when this stops in the middle, the update is offered again.
    """
    if not (src / "VERSION").is_file():
        raise UpdateError("The unpacked release is incomplete, nothing was changed.")
    new = release_files(src)
    old = read_manifest(dst) or [p.relative_to(dst).as_posix() for p in (dst / "dist").rglob("*") if p.is_file()]
    backup = dst / BACKUP_DIR / (read_version(dst) or "old")
    unfinished = backup / ".unfinished"   # there only while copying: the backup of a broken-off update goes on
    if backup.exists() and not unfinished.exists():
        shutil.rmtree(backup)
    backup.mkdir(parents=True, exist_ok=True)
    unfinished.touch()
    changed_requirements = requirements_changed(src, dst)
    copied, removed = [], []

    def copy(rel: str):
        s, d = src / rel, dst / rel
        if d.is_file():
            if d.read_bytes() == s.read_bytes():
                return
            if not (backup / rel).exists():   # else d is what a broken-off update left there
                (backup / rel).parent.mkdir(parents=True, exist_ok=True)
                part = backup / f"{rel}.part"
                shutil.copy2(d, part)
                part.replace(backup / rel)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, d)
        copied.append(rel)

    last = [rel for rel in ("requirements.txt", "VERSION") if rel in new]
    for rel in new:
        if rel not in last:
            copy(rel)
    for rel in sorted(set(old) - set(new)):
        p = dst / rel
        if p.is_file():
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(backup / rel))
            removed.append(rel)
    (dst / MANIFEST).write_text("\n".join(new) + "\n", encoding="utf-8")
    for rel in last:
        copy(rel)
    unfinished.unlink()
    log(f"[Update] {len(copied)} files replaced, {len(removed)} removed. Backup: {backup}")
    return {"copied": copied, "removed": removed, "requirements": changed_requirements, "backup": str(backup)}


busy = False   # an update runs in this process


@contextmanager
def only_one(root: Path):
    """One update at a time, also with update.bat next to the web app: a second one would empty update-temp under the
    first. The system frees the lock when the process ends, whatever way it ends."""
    global busy
    path = root / BACKUP_DIR / ".lock"
    path.parent.mkdir(exist_ok=True)
    with open(path, "a") as f:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise UpdateError("An update is already running.", "busy") from None
        busy = True
        try:
            yield
        finally:
            busy = False
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def install_requirements(folder: Path, log=print) -> bool:
    log("[Update] requirements.txt changed - installing Python packages ...")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(folder / "requirements.txt")],
                       cwd=str(folder))
    return r.returncode == 0


def update(root: Path = PROJECT_ROOT, release: Optional[dict] = None, log=print,
           pip: Callable[[Path], bool] = None) -> dict:
    root = Path(root)
    if (root / ".git").exists():
        raise UpdateError("This folder is a Git checkout. Update it with 'git pull'.")
    info = check(root) if release is None else {"current": read_version(root), "latest": release["version"],
                                                 "available": newer(release["version"], read_version(root)),
                                                 "zip": release["zip"]}
    if info.get("error"):
        raise UpdateError(info["error"])
    if info["available"]:
        with only_one(root):
            if newer(info["latest"], read_version(root)):   # still: another update may just have finished
                return install_release(info, root, log, pip or (lambda folder: install_requirements(folder, log)))
    current = read_version(root)
    return {"updated": False, "version": current, "message": f"BeatAnalyzer {current} is up to date."}


def install_release(info: dict, root: Path, log, pip: Callable[[Path], bool]) -> dict:
    tmp = root / TEMP_DIR
    zip_path = tmp / RELEASE_ASSET
    log(f"[Update] Downloading BeatAnalyzer {info['latest']} ...")
    download(info["zip"], zip_path)
    src = extract_release(zip_path, tmp / "unpacked")
    if read_version(src) != info["latest"]:
        raise UpdateError(f"The ZIP contains version {read_version(src)}, expected {info['latest']}.")
    # the packages first: pip takes minutes. If it fails or the window is closed meanwhile, the old version stays as it
    # is and the update is offered again
    if requirements_changed(src, root) and not pip(src):
        shutil.rmtree(tmp, ignore_errors=True)
        raise UpdateError(f"The Python packages of BeatAnalyzer {info['latest']} could not be installed, version "
                          f"{info['current']} stays. The reason is in the lines above. Try again later, with all "
                          "windows of BeatAnalyzer closed.", "packages")
    result = copy_program(src, root, log)
    shutil.rmtree(tmp, ignore_errors=True)
    plugin = resolve_plugin.status()
    if plugin["state"] == "outdated":
        resolve_plugin.install()
        log(f"[Update] Resolve script updated: {plugin['path']}")
    msg = f"BeatAnalyzer {info['latest']} installed. Restart BeatAnalyzer (start.bat)."
    return {"updated": True, "version": info["latest"], "message": msg, **result}


def main(argv) -> int:
    cmd = argv[1] if len(argv) > 1 else "check"
    try:
        if cmd == "check":
            info = check()
            if info.get("error"):
                print(f"[Update] {info['error']}")
                return 1
            print(f"[Update] Installed: {info['current']} | Latest release: {info['latest']}"
                  + (" -> update available" if info["available"] else " -> up to date"))
            return 0
        if cmd == "update":
            print(f"[Update] {update()['message']}")
            return 0
    except UpdateError as e:
        print(f"[Update] Error: {e}")
        return 1
    print("Usage: python backend/updater.py [check|update]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
