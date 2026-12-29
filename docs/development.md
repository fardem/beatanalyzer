# Development

How BeatAnalyzer is built, tested and released. Using it is described in the [README](../README.md).

## Project structure

| Path | Purpose |
|---|---|
| `install_and_run.bat` / `.sh` | first installation and start |
| `start.bat` | start without installation |
| `update.bat` | update from GitHub |
| `run_cli.bat` | analysis by drag & drop onto the file |
| `debug_system.bat` | diagnostic report |
| `backend/server.py` | HTTP server: serves `dist/`, `/api/analyze`, `/api/settings`, `/api/resolve/*`, `/api/update/*` |
| `backend/analyzer.py` | analysis with beat_this, md_beat_this or librosa; bar smoothing; marker JSON for Resolve |
| `backend/resolve_job.py` | analysis started from the Resolve window |
| `backend/mp3_offset.py` | delay with which Resolve plays an MP3 |
| `backend/analyze_cli.py` | command line |
| `backend/resolve_plugin.py` | installs the Resolve script (language, folder, Python) |
| `backend/updater.py` | update from the latest GitHub release |
| `backend/python_check.py` | supported Python versions, checked before `venv` is created |
| `backend/torch_setup.py` | installs the right PyTorch build (CUDA or CPU) |
| `backend/tests/` | tests of the backend, the batch files, the Lua script and the READMEs |
| `lang/*.json` | texts in English, German and Turkish (web app and Resolve window) |
| `resolve/BeatAnalyzer_Markers.lua` | script and window for DaVinci Resolve |
| `scripts/version.py` | version number: checks and sets it in all places, prints the release text |
| `src/` | web app (React, TypeScript) |
| `src/utils/audioFile.ts` | which dropped files are audio files |
| `src/utils/beatEvidence.ts` | band curves, folded bar, tempo histogram |
| `src/utils/beatTransforms.ts` | 1-click grid fixes as replayable steps, also for a section |
| `src/utils/cues.ts` | cue marks and the beat they sit on |
| `src/utils/fixSuggestion.ts` | suggestion: tries the fixes on the folded bar |
| `src/utils/keyboard.ts` | when a key is a shortcut and when it is typing |
| `src/utils/panelLayout.ts` | order and folding of the panels |
| `src/utils/prefs.ts` | settings the browser keeps from song to song (smoothing, volumes, metronome, speed) |
| `src/utils/savedWork.ts` | corrections and cue marks per song, kept in the browser |
| `src/utils/songStructure.ts` | song structure: level per bar, section changes on a "1" |
| `dist/` | built web app; checked in |
| `VERSION` | version number of the web app, the server and the update check |

## Build and test

Build the web app after changes in `src/` or `lang/`; `dist/` is checked in:

```bash
npm install
npm run build
```

Checks:

```bash
npm run lint
npm test
venv/bin/python -m unittest discover -s backend/tests -v
```

The tests of the Lua script run against a fake Resolve and need the package `lupa` (`venv/bin/python -m pip install lupa`);
without it they are skipped. They do not replace a test in Resolve.

The three READMEs have the same outline and the same pictures; `backend/tests/test_readme.py` checks that and every
link in them.

## Release

1. Describe the changes in `CHANGELOG.md` under `[Unreleased]`.
2. `python scripts/version.py 0.7.0` sets the number in all places and turns `[Unreleased]` into the section of this
   version. Without a number the script only checks the places.
3. `npm run build`, because the web app contains the number.
4. Run all checks, commit, push a tag with the version number (e.g. `0.7.0`).

`.github/workflows/release.yml` runs the tests again and attaches `BeatAnalyzer.zip` to the release only when all of
them pass. The text of the release page comes from `docs/releases/<version>.md` or, without that file, from the
CHANGELOG. For a release made by hand on GitHub leave the description empty, then the same text is filled in; pasted by
hand, the links of the file would not work there (`python scripts/version.py --notes` prints the right text).

## Screenshots

`docs/images/web-*.png` come from Chromium (Playwright) against the real server with beat_this:

- interface in English, window 1440 px wide, `deviceScaleFactor: 2` (`web-result.png`: 1.5);
- `VERSION` set to the coming release, `npm run build` and the server restarted before, because the header shows the
  number; PNGs saved once more with Pillow (`optimize=True`);
- song: `librosa.example('vibeace', hq=True)`, copied to `Kevin MacLeod - Vibe Ace.ogg`;
- `web-start.png`: the whole start page, beat_this chosen, server connected;
- `web-result.png`: the whole result page, only the beat table folded, cue marks at 0:03.7 and 0:11.1, playhead at 0:17;
- `web-structure-live.png`: only the panel *Song structure & live*, while playing.

The song is "Vibe Ace" by Kevin MacLeod (<https://incompetech.com>), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The pictures of DaVinci Resolve (`resolve-*.png`) are made by
hand.
