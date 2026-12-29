# BeatAnalyzer

**Version 0.7.1** · [Changelog](CHANGELOG.md) · [Licence](LICENSE) · **English** · [Deutsch](README.de.md) · [Türkçe](README.tr.md)

BeatAnalyzer finds the **beats, downbeats, tempo and time signature** of a song and puts them into **DaVinci Resolve**
as **coloured markers on your audio clip** and as a **subtitle track** under the song. The analysis runs on your PC. You
start it from a window inside Resolve or use the web app in your browser.

![BeatAnalyzer in DaVinci Resolve: markers on the clip, subtitles with bar and beat](docs/images/resolve-result.png)

## What BeatAnalyzer does

- **Bars, not just beats:** every beat knows its bar and its place in it. The first beat of a bar, the "1", is called
  the downbeat.
- **Markers and subtitles in Resolve:** one colour per beat of the bar, with bar, beat, time, tempo and confidence –
  also on trimmed clips.
- **Analysis from the Resolve window:** select a clip, press *Analyse*, done.
- **Smoothing:** an even bar grid, also through intros and breaks. You choose how strict it is.
- **Check before you cut:** waveform with beat grid, metronome on the detected beats, loop, tempo curve.
- **Fix the grid in one click:** BeatAnalyzer suggests the fix and shows a preview, for the whole song or a section.
- **Song structure and cue marks:** section changes and your own marks go to Resolve as markers in their own colour.
- **Formats:** MP3, WAV, FLAC, AAC/M4A, OGG and Opus. Export for Resolve and Audacity, as MIDI, CSV and JSON.
- **Two models:** beat_this (MIT, also for commercial work) or md_beat_this (non-commercial only).
- **Local and in three languages:** no upload, no account. English, German and Turkish.

## Contents

[Requirements](#requirements) · [Installation](#installation) · [DaVinci Resolve](#davinci-resolve) · [Web
app](#web-app) · [Export](#export) · [Update](#update) · [Command line](#command-line) ·
[Troubleshooting](#troubleshooting) · [Languages](#languages) · [Models and licences](#models-and-licences) ·
[Credits](#credits)

## Requirements

| What | Version | Note |
|---|---|---|
| Windows | 10 or 11 | Linux and macOS work too |
| Python | 3.10 to 3.13 | From [python.org](https://www.python.org/downloads/); take 3.13, not the newest version. Tick *Add python.exe to PATH* at the bottom of its installer. The installation of BeatAnalyzer checks the version |
| DaVinci Resolve **Studio** | 21 | Only for the window in Resolve. The free version does not allow scripts with a window; the web app runs without Resolve |
| NVIDIA graphics card | optional | Much faster than the processor. The driver must support CUDA 12.6 or newer, for RTX 50 cards 12.8 |
| Disk space | about 8 GB with an NVIDIA card, 4 GB without | Mostly PyTorch in the folder `venv\`. The installation needs up to 7 GB more on drive C:; half of it stays there in pip's cache |

Tested with Windows, Python 3.13, a GeForce RTX 5080 and DaVinci Resolve Studio 21. All package versions are in
[docs/tested-environment.md](docs/tested-environment.md).

## Installation

### Windows

1. Download [BeatAnalyzer.zip](https://github.com/fardem/beatanalyzer/releases/latest/download/BeatAnalyzer.zip).
2. Right-click the ZIP → *Extract All*, best into a folder without spaces, e.g. `C:\BeatAnalyzer`.
3. Double-click `install_and_run.bat`. If Windows warns because the file comes from the internet: *More info* → *Run
   anyway*.
4. Wait until the browser opens <http://localhost:8000>. The first run takes several minutes: PyTorch is a
   download of up to 3.5 GB with an NVIDIA card, 0.6 GB without.
5. Restart DaVinci Resolve. The script is then under **Workspace → Scripts → BeatAnalyzer_Markers**.

**From then on** start BeatAnalyzer with `start.bat`. If it is already running, a second start only opens the web app.
The black window is the server of the web app; closing it ends the web app.

PyTorch, beat_this and the other Python packages go into the folder `venv\`; the Python of your PC stays as it is. The
log of the installation is in `install_log.txt`.

**Uninstall:** delete the BeatAnalyzer folder and the Resolve script
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\BeatAnalyzer_Markers.lua`. Outside of them
there are the model (81 MB, see [Models and licences](#models-and-licences)) and the downloads that pip keeps in
`%LOCALAPPDATA%\pip\cache`.

### Linux / macOS

```bash
./install_and_run.sh
```

Extract the same ZIP and run the script in a terminal in that folder; use it for every later start too. The model is
only loaded by the first analysis, so that one needs the internet. On Linux pip always takes the PyTorch build for NVIDIA
cards: about 7 GB on the disk, also without such a card.

## DaVinci Resolve

### Installing the script

The installation sets up the script when Resolve is on the PC; an update keeps it current. If you install Resolve later,
run `install_and_run.bat` again. Or analyse a song and click *Export → DaVinci Resolve → Install in Resolve*. Then
restart Resolve once.

### The window

Open it with **Workspace → Scripts → BeatAnalyzer_Markers**. The web app does not have to run for this.

<img src="docs/images/resolve-window.png" alt="BeatAnalyzer window in Resolve" width="560">

1. Select an audio clip in the Media Pool. The top of the window shows the song and the open Timeline.
2. Choose the model: *beat_this* is the standard, also for commercial work.
3. Press **Analyse**. Markers and subtitles follow by themselves.
4. *Next clip* goes back to the selection, *OK* closes the window; it remembers its settings.

You can cancel until the markers are set; until then nothing changes in your project.

**Load JSON** instead of *Analyse the selected clip* takes a marker JSON from the web app, with your corrections, cue
marks and sections. *Apply markers* puts them on the clip.

**md_beat_this** is for non-commercial use only. You confirm that with a tick every time; while it is missing, "← tick
the box" is shown next to it.

<img src="docs/images/resolve-window-md.png" alt="md_beat_this with licence note" width="560">

**Smoothing** (0% = off, default 90%): beat_this decides every "1" on its own, so intros and breaks get bars of 2 or 3
beats. Smoothing goes on counting full bars and only restarts where the model clearly hears a new "1". The beats
themselves never change. There is no smoothing for md_beat_this.

> **Strong rubato, free jazz, music without a fixed metre: set Smoothing to 0%.** Otherwise there are bar lines where
> the music has none. The beats are less certain in such music too, so check the result by ear.

**Output in Resolve:**

- *Create a Subtitle Track in the Timeline:* if the song is in the open Timeline, every audio track with the song gets
  its own Subtitle Track.
- *Adjust marker colours:* one colour per beat of the bar or *no marker*, and colours for cue marks and section changes.
  The small squares show the current choice; the name is in the tooltip.

**The result** is shown in a coloured box: green = everything done, amber = something is missing or a question, red =
error.

**Remove BeatAnalyzer markers** asks first, then takes away the markers, Subtitle Tracks and Subtitle clips. Markers set
by hand stay. The window shows the progress; if you close it earlier, it waits for the end.

### What you get

![Markers on the clip, subtitle track under the song](docs/images/resolve-timeline.png)

- **Markers** on the clip in the Media Pool and on the clips of the song in the open Timeline: red = downbeat, cyan =
  the other beats, yellow = cue mark, purple = section change. The note reads e.g.
  `Bar 2 – Beat 1 | 1.880 s | 130.9 BPM | Confidence 100%`.
- **A cue mark and a section change on the same "1"** become one marker in the colour of the cue mark with both names,
  e.g. `Cue 1 · Section B ▲ +6 dB – Bar 33`.
- **Subtitles**, one per beat, on the Subtitle Track and as `<song>.srt` in the Media Pool folder **BeatAnalyzer**:

  ```
  Downbeat (1)
  Bar 2 – Beat 1
  00:01.880 – 130.9 BPM
  Confidence 100%
  ```

Confidence says how sure the model is; md_beat_this gives none. A new run replaces the markers and tracks of the last
run.

### MP3

Resolve plays some MP3 files slightly later than they are analysed. BeatAnalyzer reads the delay from the file, moves
markers and subtitles by that much and shows the value.

## Web app

`start.bat` opens the web app at <http://localhost:8000>.

### Steps

![Start page of the web app](docs/images/web-start.png)

1. **Choose the model** and set *Smoothing* below it. md_beat_this asks about its licence once per session.
2. **Drop a song into the window**, anywhere, also on the result page. Or click *browse*. You can *Cancel* at any time.
3. **Check** it and [correct](#correcting-grid-and-beats) it if needed.
4. **Export** at the top right.

The header shows what does the analysis, e.g. `beat_this · CUDA (RTX 5080)`.

### The result page

![Result in the web app](docs/images/web-result.png)

| Panel | What for |
|---|---|
| Tiles | Tempo to about 0.1 BPM, time signature, number of bars, tempo stability. "% of the bars" = in that many bars the model itself counted this time signature. "Even grid" = the gaps between the beats vary by ±15 ms at most |
| Waveform & beat grid | Bars and beats as lines, above them the curves of the model for beats (BAF) and downbeats (DAF), cue marks as yellow flags. Dashed yellow lines: the model is unsure here. Zoom from 5 to 60 s, magnifier and an overview; its blue frame is the section you see |
| Player & metronome | Metronome on the detected beats, with a higher click on the "1". Loop for the section (yellow A-B) or the whole song (green), speed 0.5× to 1.5×. *Tap tempo* compares your tapping with the detected tempo |
| Song structure & live | Where the song gets louder (▲), quieter (▼) or different (◆); equal parts have the same letter. *Set cue* marks the beat at the playhead. During playback the bar counter and the live spectrum show where you are and when the next section comes |
| Beat Evidence & Grid Fixes | Kick, snare and hi-hats as lanes, 1× or 2× high. The folded bar lays all bars on top of each other and shows whether the kick sits on the "1". The fixes are next to it |
| Tempo | The tempo over the song and how often each tempo occurs. Folded while the tempo is steady |
| Beat table | Every beat with time, interval, tempo and confidence. The tempo per beat is averaged over about 4 bars. The play button plays from that beat |

A click on the title folds a panel, the grip in front of it (⋮⋮) moves it. *Reset view* at the bottom brings back the
default view.

![Song structure and live view](docs/images/web-structure-live.png)

### Keys

| Key | Effect |
|---|---|
| Space | play and pause |
| ← → | one beat back or forward, with Shift from "1" to "1" |
| M | cue mark on the nearest beat, with Shift on the nearest "1" |
| Ctrl + Z | undo the last grid correction |
| Shift + click, Alt + click | add or delete a beat in the waveform, with 30 s or less in view |
| Escape | close a dialog |

The keys work everywhere except in text fields; in an open dialog only Escape works. While a slider or the speed list
has the focus, ← → change it.

### Correcting grid and beats

- **The "1" is in the wrong place:** *−1 beat* or *+1 beat*. **The click falls between the beats:** *−½ beat* or *+½
  beat*. **Counted twice or half as fast:** *Tempo ½×* or *Tempo 2×*.
- **Another time signature:** *Beats per bar* 2 to 7. BeatAnalyzer only detects bars of 2, 3, 4 and 6 beats by itself;
  set 5/4 and 7/8 here.
- **Suggestion:** if the grid does not fit the music, a fix is offered here, dashed in the folded bar. *Apply* takes it.
- **Apply to:** *Whole song* or only the *Section* in the blue frame.
- **Single beats** in the beat table: move by 10 ms, make it the "1" (`1/X`), add (+) or delete (bin).

*Undo* and *Reset* work for all corrections. *Smoothing* in the *Time signature* tile lays out the bars again; your
corrections stay. Everything goes into every export.

### What is saved

- **Corrections and cue marks** per song, the last 50 edits. When you load the same song again, also under another name,
  the web app offers them. *Apply* only works with the model they were made with.
- **Settings:** smoothing, volumes, metronome, speed and the order of the panels. All of this stays in this
  browser only.

### Without the server

If the server does not answer, the web app says so: run `start.bat` and click *Try again*. *Rough analysis in the
browser* works without the server, but tempo and "1" are then often wrong; the result and the JSON files say so.

## Export

| Format | File | What for |
|---|---|---|
| DaVinci Resolve | `<name>_resolve_markers.json` | *Load JSON* in the Resolve window |
| Audacity | `<name>_audacity_labels.txt` | *File → Import → Labels*, with cue marks and sections |
| JSON | `<name>_beat_this.json` | beats, bars, tempo and confidence, e.g. for your own scripts |
| MIDI | `<name>_click_track.mid` | click track for a DAW; the tempo follows the song |
| CSV | `<name>_beats.csv` | table with time, bar, beat, tempo and confidence |

## Update

When there is a new version, the header of the web app shows the button **Update x.y.z**. Or double-click `update.bat`.
Then restart BeatAnalyzer with `start.bat`.

Replaced files go to `update-backup\<old version>\`. An installed Resolve script is updated too, Python packages only
when needed. The update does not touch a folder made with `git clone`; use `git pull` there.

## Command line

On Windows drop an audio file on `run_cli.bat`. The JSON files are then next to the song; if the analysis fails, the
window shows the reason. Or with options:

```bash
venv\Scripts\python.exe backend\analyze_cli.py song.mp3
```

| Option | Effect |
|---|---|
| `--export-json PATH` | JSON with beats, bars, tempo (default: `<name>_beat_this.json`) |
| `--export-resolve PATH` | marker JSON for Resolve (default: `<name>_resolve_markers.json`) |
| `--only-downbeats` | Resolve markers on downbeats only |
| `--export-audacity PATH` | Audacity label track |
| `--export-csv PATH` | CSV table |
| `--model beat_this\|md_beat_this` | analysis model (`md_beat_this` non-commercial only) |
| `--no-smooth-bars` | without smoothing |
| `--protect 0.5…1` | strength of the smoothing: 0.95 = 90% (default), 1 = 100% |
| `--ffmpeg-dir PATH` | folder with `ffmpeg`; only used when the Python package PyAV is missing |

On Linux and macOS the path of Python is `venv/bin/python`. The command line and the Resolve window also read AIFF,
ALAC and WMA.

## Troubleshooting

| Message / behaviour | Cause | Solution |
|---|---|---|
| "Python was not found on this PC" | Python is missing or not in the PATH | install Python 3.13 with *Add python.exe to PATH* ticked, then run `install_and_run.bat` again |
| "BeatAnalyzer needs Python 3.10 to 3.13" | Python is too old | install Python 3.13 next to it, then run `install_and_run.bat` again |
| "BeatAnalyzer … is still running" at the start | an older version is still running | close the other black window |
| "Another program uses port 8000" at the start | another program has taken the port | close it; or in a command window `set PORT=8001` and then `start.bat` |
| "The local server did not answer" | the black window is closed | run `start.bat`, *Try again* |
| Header shows "librosa (fallback) – beat_this not installed" | no internet during the installation, or BeatAnalyzer was still running | close BeatAnalyzer, run `install_and_run.bat` again |
| Header shows "librosa (fallback) – model not loaded" | no internet when the model was loaded for the first time (about 80 MB) | check the internet, analyse the song again |
| Header shows "beat_this · CPU" despite an NVIDIA card | the CPU build of PyTorch is installed, or the driver is too old | update the driver, run `install_and_run.bat` again. To take a certain build: first `set BEATANALYZER_TORCH=cu126` (or `cu128`, `cpu`) |
| `BeatAnalyzer_Markers` missing under *Workspace → Scripts* | Resolve was not restarted | restart Resolve; otherwise run `install_and_run.bat` again |
| "Python of BeatAnalyzer not found" in Resolve | the script was copied by hand, or the BeatAnalyzer folder was moved | run `start.bat`: it writes folder and Python into the script. Then open the window again |
| Nothing happens in Resolve | the free version does not allow script windows | use DaVinci Resolve Studio |
| "The FLAC file … starts with an ID3 tag" | a tagging program wrote an MP3 tag in front of the data; browsers and Resolve refuse that | remove the tag: `ffmpeg -i "song.flac" -map 0 -c copy fixed.flac` |
| Update reports "No release found" | no release yet, or the repository is private | for a private repository set `BEATANALYZER_GITHUB_TOKEN` to a read token |

`debug_system.bat` writes a report on Python, packages and graphics card to `debug_report.txt`.

## Languages

The web app and the Resolve window speak English, German and Turkish. Change the language at the top of the web app; the
Resolve window follows the next time you open it. Terms of Resolve (marker, Subtitle Track, Media Pool …) and beat,
downbeat and confidence stay English, and so does everything in the black windows and on the command line.

## Models and licences

BeatAnalyzer itself contains **no model** and offers none for download:

- `install_and_run.bat` installs the Python package **beat_this** from PyPI (`beat-this==1.1.0`).
- beat_this downloads its model `final0` **directly from its provider** (Johannes Kepler University Linz) into the
  PyTorch cache: `%USERPROFILE%\.cache\torch\hub\checkpoints\beat_this-final0.ckpt`. `install_and_run.bat` starts this
  and names the cause if it fails.
- BeatAnalyzer **does not change the model**. It lays out the bars from the probabilities the model gives (Smoothing).

| Model | Licence | Commercial use |
|---|---|---|
| beat_this (`final0`), code and published weights | MIT | allowed |
| md_beat_this (optional, installed by hand) | CC BY-NC 4.0 | **not allowed** |
| librosa (fallback without beat_this) | ISC | allowed |

Note of the beat_this authors: some of the training data is copyrighted or under restricted Creative Commons licences.
Whether this affects your use is for you to check. This overview is no legal advice.

Every subtitle file names the model and its licence, e.g. "Model: beat_this – use under the MIT licence".

### md_beat_this (optional, non-commercial only)

BeatAnalyzer contains **neither code nor weights** of md_beat_this and does not download it. For non-commercial purposes
you install it yourself in the BeatAnalyzer folder and then restart BeatAnalyzer:

```bash
# Windows
venv\Scripts\python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
# Linux / macOS
venv/bin/python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
```

The gear on the card of the model opens these steps in the web app. The JSON files name the licence and the authors, the
subtitles the model and its licence.

## Credits

**CPJKU beat_this** – beat and downbeat tracking, Johannes Kepler University Linz, <https://github.com/CPJKU/beat_this>.
Code and model weights under the MIT licence. If you use beat_this in scientific work, please cite:

```bibtex
@inproceedings{foscarin2024beatthis,
    author = {Francesco Foscarin and Jan Schl{\"u}ter and Gerhard Widmer},
    title = {Beat this! Accurate beat tracking without {DBN} postprocessing},
    year = 2024,
    month = nov,
    booktitle = {Proceedings of the 25th International Society for Music Information Retrieval Conference (ISMIR)},
    address = {San Francisco, CA, United States},
}
```

**Masked Diffusion (md_beat_this, optional)** – Francesco Foscarin, Filip Korzeniowski, Richard Vogl,
<https://github.com/fosfrancesco/md_beat_this>. Code, weights, predictions and activations under **CC BY-NC 4.0**
(non-commercial use with attribution).

Further libraries installed with pip: PyTorch (BSD-3-Clause), librosa (ISC), NumPy and SciPy (BSD-3-Clause), soundfile
(BSD-3-Clause), PyAV (BSD-3-Clause; brings FFmpeg libraries, LGPL). The web app in `dist/` contains React, React DOM,
scheduler (MIT) and lucide-react (ISC); their licence texts are in [`dist/.vite/license.md`](dist/.vite/license.md).

BeatAnalyzer is under the [MIT licence](LICENSE).

Project structure, tests and release: [docs/development.md](docs/development.md).
