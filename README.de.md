# BeatAnalyzer

**Version 0.7.1** · [Changelog](CHANGELOG.md) · [Lizenz](LICENSE) · [English](README.md) · **Deutsch** · [Türkçe](README.tr.md)

BeatAnalyzer erkennt in einem Song **Beats, Downbeats, Tempo und Taktart** und bringt sie nach **DaVinci Resolve** – als
**farbige Marker auf deinem Audio-Clip** und als **Subtitle Track** unter dem Song. Die Analyse läuft auf deinem PC. Du
startest sie aus einem Fenster in Resolve oder nutzt die Web-App im Browser.

![BeatAnalyzer in DaVinci Resolve: Marker auf dem Clip, Subtitles mit Takt und Beat](docs/images/resolve-result.png)

## Was BeatAnalyzer kann

- **Takte, nicht nur Beats:** Jeder Beat kennt seinen Takt und seinen Platz darin. Der erste Beat eines Takts, die „1“,
  heißt Downbeat.
- **Marker und Subtitles in Resolve:** eine Farbe je Beat des Takts, dazu Takt, Beat, Zeit, Tempo und Confidence – auch
  auf gekürzten Clips.
- **Analyse aus dem Resolve-Fenster:** Clip auswählen, *Analysieren* drücken, fertig.
- **Glätten:** ein gleichmäßiges Taktraster auch durch Intros und Breaks. Wie streng, bestimmst du.
- **Prüfen vor dem Schnitt:** Wellenform mit Beat-Raster, Metronom auf den erkannten Beats, Loop, Tempo-Verlauf.
- **Raster mit einem Klick richten:** BeatAnalyzer schlägt die Korrektur vor und zeigt sie als Vorschau, für den ganzen
  Song oder einen Ausschnitt.
- **Songstruktur und Cue-Marken:** Abschnittswechsel und deine eigenen Marken kommen als Marker in eigener Farbe nach
  Resolve.
- **Formate:** MP3, WAV, FLAC, AAC/M4A, OGG und Opus. Export für Resolve und Audacity, als MIDI, CSV und JSON.
- **Zwei Modelle:** beat_this (MIT, auch für kommerzielle Arbeiten) oder md_beat_this (nur nicht-kommerziell).
- **Lokal und in drei Sprachen:** kein Upload, kein Konto. Englisch, Deutsch und Türkisch.

## Inhalt

[Voraussetzungen](#voraussetzungen) · [Installation](#installation) · [DaVinci Resolve](#davinci-resolve) · [Web-App](#web-app) · [Export](#export) ·
[Update](#update) · [Kommandozeile](#kommandozeile) · [Fehlersuche](#fehlersuche) · [Sprachen](#sprachen) · [Modelle und Lizenzen](#modelle-und-lizenzen) · [Credits](#credits)

## Voraussetzungen

| Was | Version | Hinweis |
|---|---|---|
| Windows | 10 oder 11 | Linux und macOS gehen auch |
| Python | 3.10 bis 3.13 | Von [python.org](https://www.python.org/downloads/) 3.13 nehmen, nicht die neueste Version. Im Installer unten das Häkchen bei *Add python.exe to PATH* setzen. Die Installation von BeatAnalyzer prüft die Version |
| DaVinci Resolve **Studio** | 21 | Nur für das Fenster in Resolve. Die kostenlose Version erlaubt keine Skripte mit Fenster; die Web-App läuft ohne Resolve |
| NVIDIA-Grafikkarte | optional | Rechnet deutlich schneller als der Prozessor. Der Treiber muss CUDA 12.6 oder neuer können, für RTX-50-Karten 12.8 |
| Speicherplatz | ca. 8 GB mit NVIDIA-Karte, 4 GB ohne | Hauptsächlich PyTorch im Ordner `venv\`. Die Installation braucht bis zu 7 GB mehr auf Laufwerk C:; die Hälfte davon bleibt dort im Cache von pip |

Getestet mit Windows, Python 3.13, einer GeForce RTX 5080 und DaVinci Resolve Studio 21. Alle Paketversionen stehen in
[docs/tested-environment.md](docs/tested-environment.md).

## Installation

### Windows

1. [BeatAnalyzer.zip](https://github.com/fardem/beatanalyzer/releases/latest/download/BeatAnalyzer.zip) herunterladen.
2. Rechtsklick auf die ZIP → *Alle extrahieren*, am besten in einen Ordner ohne Leerzeichen, z. B. `C:\BeatAnalyzer`.
3. `install_and_run.bat` doppelklicken. Warnt Windows, weil die Datei aus dem Internet kommt: *Weitere Informationen* →
   *Trotzdem ausführen*.
4. Warten, bis der Browser <http://localhost:8000> öffnet. Der erste Lauf dauert mehrere Minuten: PyTorch ist ein
   Download von bis zu 3,5 GB mit NVIDIA-Karte, 0,6 GB ohne.
5. DaVinci Resolve neu starten. Das Skript steht dann unter **Workspace → Scripts → BeatAnalyzer_Markers**.

**Danach** startest du BeatAnalyzer mit `start.bat`. Läuft es schon, öffnet ein zweiter Start nur die Web-App. Das
schwarze Fenster ist der Server der Web-App; schließt du es, ist sie beendet.

PyTorch, beat_this und die übrigen Python-Pakete kommen in den Ordner `venv\`; das Python deines PCs bleibt, wie es ist.
Das Protokoll der Installation steht in `install_log.txt`.

**Deinstallieren:** den BeatAnalyzer-Ordner löschen, dazu das Resolve-Skript
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\BeatAnalyzer_Markers.lua`. Außerhalb davon
liegen das Modell (81 MB, siehe [Modelle und Lizenzen](#modelle-und-lizenzen)) und die Downloads, die pip in
`%LOCALAPPDATA%\pip\cache` aufhebt.

### Linux / macOS

```bash
./install_and_run.sh
```

Dieselbe ZIP entpacken und das Skript im Terminal in diesem Ordner starten; auch der nächste Start geht damit. Das
Modell lädt erst die erste Analyse, sie braucht also Internet. Unter Linux nimmt pip immer die PyTorch-Fassung für
NVIDIA-Karten: etwa 7 GB auf der Platte, auch ohne solche Karte.

## DaVinci Resolve

### Skript installieren

Die Installation richtet das Skript ein, wenn Resolve auf dem PC ist; ein Update hält es aktuell. Kam Resolve erst
später dazu: `install_and_run.bat` noch einmal starten. Oder einen Song analysieren und *Exportieren → DaVinci Resolve →
In Resolve installieren* klicken. Danach Resolve einmal neu starten.

### Das Fenster

Öffnen mit **Workspace → Scripts → BeatAnalyzer_Markers**. Die Web-App muss dafür nicht laufen.

<img src="docs/images/resolve-window.png" alt="BeatAnalyzer-Fenster in Resolve" width="560">

1. Im Media Pool einen Audio-Clip auswählen. Das Fenster zeigt oben den Song und die offene Timeline.
2. Modell wählen: *beat_this* ist der Standard, auch für kommerzielle Arbeiten.
3. **Analysieren** drücken. Marker und Subtitles kommen von selbst.
4. *Nächster Clip* geht zurück zur Auswahl, *OK* schließt das Fenster. Es merkt sich seine Einstellungen.

Abbrechen geht, bis die Marker gesetzt werden; bis dahin ändert sich nichts in deinem Projekt.

**JSON laden** statt *Ausgewählten Clip analysieren* nimmt eine Marker-JSON aus der Web-App, mit deinen Korrekturen,
Cue-Marken und Abschnitten. *Marker setzen* überträgt sie.

**md_beat_this** ist nur für nicht-kommerzielle Zwecke. Du bestätigst das jedes Mal mit einem Häkchen; solange es fehlt,
steht daneben „← Häkchen setzen“.

<img src="docs/images/resolve-window-md.png" alt="md_beat_this mit Lizenzhinweis" width="560">

**Glätten** (0 % = aus, Standard 90 %): beat_this entscheidet jede „1“ für sich, und Intros und Breaks bekommen so Takte
mit 2 oder 3 Beats. Glätten zählt volle Takte weiter und setzt nur dort neu an, wo das Modell klar eine neue „1“ hört.
Die Beats selbst ändern sich nie. Für md_beat_this gibt es kein Glätten.

> **Starkes Rubato, Free Jazz, Musik ohne festes Metrum: Glätten auf 0 % stellen.** Sonst stehen Taktstriche, wo
> musikalisch keine sind. Auch die Beats sind in solcher Musik unsicherer – das Ergebnis nach Gehör prüfen.

**Ausgabe in Resolve:**

- *Subtitle Track in der Timeline anlegen:* Liegt der Song in der offenen Timeline, bekommt jede Audiospur mit dem Song
  einen eigenen Subtitle Track.
- *Markerfarben anpassen:* eine Farbe je Beat des Takts oder *kein Marker*, dazu Farben für Cue-Marken und
  Abschnittswechsel. Die kleinen Farbfelder zeigen die aktuelle Wahl; der Name steht im Tooltip.

**Das Ergebnis** steht in einem farbigen Kasten: grün = alles erledigt, gelb = etwas fehlt oder eine Rückfrage, rot =
Fehler.

**BeatAnalyzer-Marker entfernen** nimmt nach einer Rückfrage Marker, Subtitle Tracks und Subtitle-Clips wieder weg. Von
Hand gesetzte Marker bleiben. Das Fenster zeigt den Fortschritt; schließt du es vorher, wartet es darauf.

### Was du bekommst

![Marker auf dem Clip, Subtitle Track unter dem Song](docs/images/resolve-timeline.png)

- **Marker** auf dem Clip im Media Pool und auf den Clips des Songs in der offenen Timeline: Rot = Downbeat, Cyan = die
  übrigen Beats, Gelb = Cue-Marke, Lila = Abschnittswechsel. Die Notiz lautet z. B.
  `Takt 2 – Beat 1 | 1,880 s | 130,9 BPM | Confidence 100 %`.
- **Cue-Marke und Abschnittswechsel auf derselben „1“** werden ein Marker in der Farbe der Cue-Marke mit beiden Namen,
  z. B. `Cue 1 · Abschnitt B ▲ +6 dB – Takt 33`.
- **Subtitles**, einer je Beat, auf dem Subtitle Track und als `<Song>.srt` im Media-Pool-Ordner **BeatAnalyzer**:

  ```
  Downbeat (1)
  Takt 2 – Beat 1
  00:01.880 – 130,9 BPM
  Confidence 100 %
  ```

Confidence sagt, wie sicher das Modell ist; md_beat_this liefert keine. Ein neuer Lauf ersetzt die Marker und Tracks des
letzten Laufs.

### MP3

Resolve spielt manche MP3-Dateien etwas später ab, als sie analysiert werden. BeatAnalyzer liest die Verzögerung aus der
Datei, verschiebt Marker und Subtitles um diesen Wert und zeigt ihn an.

## Web-App

`start.bat` öffnet die Web-App unter <http://localhost:8000>.

### Ablauf

![Startseite der Web-App](docs/images/web-start.png)

1. **Modell wählen** und darunter *Glätten* einstellen. md_beat_this fragt einmal je Sitzung nach der Lizenz.
2. **Song ins Fenster ziehen**, egal wohin, auch auf der Ergebnisseite. Oder auf *durchsuchen* klicken. *Abbrechen* geht
   jederzeit.
3. **Prüfen** und bei Bedarf [korrigieren](#raster-und-beats-korrigieren).
4. **Exportieren** oben rechts.

Die Kopfzeile zeigt, womit gerechnet wird, z. B. `beat_this · CUDA (RTX 5080)`.

### Die Ergebnisseite

![Ergebnis in der Web-App](docs/images/web-result.png)

| Bereich | Wofür |
|---|---|
| Kacheln | Tempo auf etwa 0,1 BPM genau, Taktart, Taktanzahl, Tempo-Stabilität. „% der Takte“ = in so vielen Takten hat das Modell selbst diese Taktart gezählt. „Raster gleichmäßig“ = die Beat-Abstände schwanken höchstens ±15 ms |
| Wellenform & Beat-Raster | Takte und Beats als Linien, darüber die Kurven des Modells für Beats (BAF) und Downbeats (DAF), Cue-Marken als gelbe Fahnen. Gelb gestrichelte Linien: Hier ist das Modell unsicher. Zoom 5 bis 60 s, Lupe und eine Übersicht; der blaue Rahmen darin ist der Ausschnitt |
| Player & Metronom | Metronom auf den erkannten Beats, mit höherem Klick auf der „1“. Loop für den Ausschnitt (gelb A-B) oder den ganzen Song (grün), Geschwindigkeit 0,5× bis 1,5×. *Tap-Tempo* vergleicht dein Tippen mit dem erkannten Tempo |
| Songstruktur & Live | Wo der Song lauter (▲), leiser (▼) oder anders (◆) wird; gleiche Teile haben denselben Buchstaben. *Cue setzen* markiert den Beat an der Abspielposition. Beim Abspielen zeigen Taktzähler und Live-Spektrum, wo du bist und wann der nächste Abschnitt kommt |
| Beat-Evidenz & Takt-Korrektur | Kick, Snare und Hi-Hats als Spuren, 1× oder 2× hoch. Der gefaltete Takt legt alle Takte übereinander und zeigt, ob die Kick auf der „1“ sitzt. Daneben die Korrekturen |
| Tempo | Tempo-Verlauf und wie oft jedes Tempo vorkommt. Zugeklappt, solange das Tempo gleichmäßig ist |
| Beat-Tabelle | Jeder Beat mit Zeit, Abstand, Tempo und Confidence. Das Tempo je Beat ist über etwa 4 Takte gemittelt. Der Play-Knopf spielt ab diesem Beat |

Ein Klick auf den Titel klappt einen Bereich zu, der Griff davor (⋮⋮) verschiebt ihn. *Ansicht zurücksetzen* unten
stellt die Standard-Ansicht wieder her.

![Songstruktur und Live-Ansicht](docs/images/web-structure-live.png)

### Tasten

| Taste | Wirkung |
|---|---|
| Leertaste | abspielen und anhalten |
| ← → | ein Beat zurück oder vor, mit Umschalt von „1“ zu „1“ |
| M | Cue-Marke auf den nächstgelegenen Beat, mit Umschalt auf die nächstgelegene „1“ |
| Strg + Z | letzte Korrektur am Raster rückgängig machen |
| Umschalt + Klick, Alt + Klick | Beat in der Wellenform einfügen oder löschen, bei höchstens 30 s Ausschnitt |
| Escape | Dialog schließen |

Die Tasten gelten überall außer in Textfeldern; in einem offenen Dialog gilt nur Escape. Ist ein Regler oder die
Tempo-Liste angeklickt, verstellen ← → diese.

### Raster und Beats korrigieren

- **Die „1“ sitzt falsch:** *−1 Beat* oder *+1 Beat*. **Der Klick liegt zwischen den Schlägen:** *−½ Beat* oder *+½
  Beat*. **Doppelt oder halb so schnell gezählt:** *Tempo ½×* oder *Tempo 2×*.
- **Andere Taktart:** *Beats pro Takt* 2 bis 7. Von selbst erkennt BeatAnalyzer nur Takte mit 2, 3, 4 und 6 Beats; 5/4
  und 7/8 stellst du hier ein.
- **Vorschlag:** Passt das Raster nicht zur Musik, steht hier eine Korrektur, gestrichelt im gefalteten Takt. *Anwenden*
  übernimmt sie.
- **Gilt für:** *Ganzer Song* oder nur der *Ausschnitt* im blauen Rahmen.
- **Einzelne Beats** in der Beat-Tabelle: um 10 ms verschieben, zur „1“ machen (`1/X`), einfügen (+) oder löschen
  (Papierkorb).

*Rückgängig* und *Zurücksetzen* gelten für alle Korrekturen. *Glätten* in der Kachel *Taktart* teilt die Takte neu ein;
deine Korrekturen bleiben. Alles geht in jeden Export.

### Was gespeichert wird

- **Korrekturen und Cue-Marken** je Song, die letzten 50 Bearbeitungen. Lädst du denselben Song wieder, auch unter
  anderem Namen, bietet die Web-App sie an. *Übernehmen* geht nur mit dem Modell, mit dem sie entstanden sind.
- **Einstellungen:** Glätten, Lautstärken, Metronom, Geschwindigkeit und die Reihenfolge der Bereiche. Alles bleibt nur
  in diesem Browser.

### Ohne Server

Antwortet der Server nicht, meldet die Web-App das: `start.bat` starten und *Erneut versuchen* klicken. *Grob im Browser
rechnen* geht ohne ihn, aber Tempo und „1“ stimmen dann oft nicht; Ergebnis und JSON-Dateien weisen darauf hin.

## Export

| Format | Datei | Wofür |
|---|---|---|
| DaVinci Resolve | `<Name>_resolve_markers.json` | *JSON laden* im Resolve-Fenster |
| Audacity | `<Name>_audacity_labels.txt` | *Datei → Importieren → Textmarken*, mit Cue-Marken und Abschnitten |
| JSON | `<Name>_beat_this.json` | Beats, Takte, Tempo und Confidence, z. B. für eigene Skripte |
| MIDI | `<Name>_click_track.mid` | Klickspur für eine DAW; das Tempo folgt dem Song |
| CSV | `<Name>_beats.csv` | Tabelle mit Zeit, Takt, Beat, Tempo und Confidence |

## Update

Gibt es eine neue Version, zeigt die Kopfzeile der Web-App den Knopf **Update x.y.z**. Oder `update.bat` doppelklicken.
Danach BeatAnalyzer mit `start.bat` neu starten.

Ersetzte Dateien kommen nach `update-backup\<alte Version>\`. Ein installiertes Resolve-Skript wird mit aktualisiert,
Python-Pakete nur bei Bedarf. Einen Ordner aus `git clone` ändert das Update nicht; dort `git pull` verwenden.

## Kommandozeile

Unter Windows eine Audiodatei auf `run_cli.bat` ziehen. Die JSON-Dateien liegen danach neben dem Song; scheitert die
Analyse, steht der Grund im Fenster. Oder mit Optionen:

```bash
venv\Scripts\python.exe backend\analyze_cli.py song.mp3
```

| Option | Wirkung |
|---|---|
| `--export-json PFAD` | JSON mit Beats, Takten, Tempo (Standard: `<Name>_beat_this.json`) |
| `--export-resolve PFAD` | Marker-JSON für Resolve (Standard: `<Name>_resolve_markers.json`) |
| `--only-downbeats` | Resolve-Marker nur auf Downbeats |
| `--export-audacity PFAD` | Audacity-Textspur |
| `--export-csv PFAD` | CSV-Tabelle |
| `--model beat_this\|md_beat_this` | Analyse-Modell (`md_beat_this` nur nicht-kommerziell) |
| `--no-smooth-bars` | ohne Glätten |
| `--protect 0.5…1` | Stärke des Glättens: 0.95 = 90 % (Standard), 1 = 100 % |
| `--ffmpeg-dir PFAD` | Ordner mit `ffmpeg`; nur benutzt, wenn das Python-Paket PyAV fehlt |

Unter Linux und macOS heißt der Python-Pfad `venv/bin/python`. Kommandozeile und Resolve-Fenster lesen auch AIFF, ALAC
und WMA.

## Fehlersuche

| Meldung / Verhalten | Ursache | Lösung |
|---|---|---|
| „Python was not found on this PC“ | Python fehlt oder ist nicht im PATH | Python 3.13 installieren und *Add python.exe to PATH* ankreuzen, dann `install_and_run.bat` noch einmal starten |
| „BeatAnalyzer needs Python 3.10 to 3.13“ | Python ist zu alt | Python 3.13 zusätzlich installieren, dann `install_and_run.bat` noch einmal starten |
| „BeatAnalyzer … is still running“ beim Start | eine ältere Version läuft noch | das andere schwarze Fenster schließen |
| „Another program uses port 8000“ beim Start | ein anderes Programm belegt den Port | es beenden; oder in der Eingabeaufforderung `set PORT=8001` und dann `start.bat` |
| „Der lokale Server hat nicht geantwortet“ | das schwarze Fenster ist zu | `start.bat` starten, *Erneut versuchen* |
| Kopfzeile zeigt „librosa (Ersatz) – beat_this nicht installiert“ | bei der Installation fehlte das Internet, oder BeatAnalyzer lief noch | BeatAnalyzer schließen, `install_and_run.bat` noch einmal starten |
| Kopfzeile zeigt „librosa (Ersatz) – Modell nicht geladen“ | beim ersten Laden des Modells (rund 80 MB) fehlte das Internet | Internet prüfen, den Song noch einmal analysieren |
| Kopfzeile zeigt „beat_this · CPU“ trotz NVIDIA-Karte | die CPU-Fassung von PyTorch ist installiert, oder der Treiber ist zu alt | Treiber aktualisieren, `install_and_run.bat` noch einmal starten. Eine bestimmte Fassung nehmen: vorher `set BEATANALYZER_TORCH=cu126` (oder `cu128`, `cpu`) |
| `BeatAnalyzer_Markers` fehlt unter *Workspace → Scripts* | Resolve wurde nicht neu gestartet | Resolve neu starten; sonst `install_and_run.bat` noch einmal starten |
| „Python von BeatAnalyzer nicht gefunden“ in Resolve | das Skript wurde von Hand kopiert, oder der BeatAnalyzer-Ordner wurde verschoben | `start.bat` starten: Das trägt Ordner und Python neu ein. Dann das Fenster neu öffnen |
| In Resolve passiert nichts | die kostenlose Version erlaubt keine Skript-Fenster | DaVinci Resolve Studio verwenden |
| „Die FLAC-Datei … beginnt mit einem ID3-Tag“ | ein Tag-Programm hat einen MP3-Tag vor die Daten geschrieben; Browser und Resolve lehnen das ab | Tag entfernen: `ffmpeg -i "song.flac" -map 0 -c copy neu.flac` |
| Update meldet „No release found“ | noch kein Release, oder das Repository ist privat | bei privatem Repository `BEATANALYZER_GITHUB_TOKEN` mit einem Lese-Token setzen |

`debug_system.bat` schreibt einen Bericht über Python, Pakete und Grafikkarte nach `debug_report.txt`.

## Sprachen

Web-App und Resolve-Fenster sprechen Englisch, Deutsch und Türkisch. Umstellen kannst du oben in der Web-App; das
Resolve-Fenster zieht beim nächsten Öffnen nach. Begriffe aus Resolve (Marker, Subtitle Track, Media Pool …) sowie Beat,
Downbeat und Confidence bleiben englisch, ebenso alles in den schwarzen Fenstern und auf der Kommandozeile.

## Modelle und Lizenzen

BeatAnalyzer selbst enthält **kein Modell** und bietet keins zum Download an:

- `install_and_run.bat` installiert das Python-Paket **beat_this** von PyPI (`beat-this==1.1.0`).
- beat_this lädt sein Modell `final0` **direkt beim Anbieter** (Johannes Kepler Universität Linz) in den Cache von
  PyTorch: `%USERPROFILE%\.cache\torch\hub\checkpoints\beat_this-final0.ckpt`. `install_and_run.bat` stößt das an und
  nennt die Ursache, wenn es scheitert.
- BeatAnalyzer **verändert das Modell nicht**. Es teilt aus dessen Wahrscheinlichkeiten die Takte ein (Glätten).

| Modell | Lizenz | Kommerzielle Nutzung |
|---|---|---|
| beat_this (`final0`), Code und veröffentlichte Gewichte | MIT | erlaubt |
| md_beat_this (optional, von Hand installiert) | CC BY-NC 4.0 | **nicht erlaubt** |
| librosa (Ersatz ohne beat_this) | ISC | erlaubt |

Hinweis der Autoren von beat_this: Einige der Trainingsdaten sind urheberrechtlich geschützt oder stehen unter
eingeschränkten Creative-Commons-Lizenzen. Ob das deine Nutzung betrifft, musst du selbst prüfen. Diese Übersicht ist
keine Rechtsberatung.

Jede Subtitle-Datei nennt das Modell und seine Lizenz, z. B. „Model: beat_this – Nutzung im Rahmen der MIT-Lizenz“.

### md_beat_this (optional, nur nicht-kommerziell)

BeatAnalyzer enthält **weder Code noch Gewichte** von md_beat_this und lädt es auch nicht herunter. Für
nicht-kommerzielle Zwecke installierst du es selbst im BeatAnalyzer-Ordner und startest BeatAnalyzer danach neu:

```bash
# Windows
venv\Scripts\python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
# Linux / macOS
venv/bin/python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip
```

Das Zahnrad auf der Karte des Modells öffnet diese Schritte in der Web-App. Die JSON-Dateien nennen Lizenz und Autoren,
die Subtitles das Modell und seine Lizenz.

## Credits

**CPJKU beat_this** – Beat- und Downbeat-Erkennung, Johannes Kepler Universität Linz,
<https://github.com/CPJKU/beat_this>. Code und Modellgewichte unter der MIT-Lizenz. Wenn du beat_this in einer
wissenschaftlichen Arbeit verwendest, zitiere bitte:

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
<https://github.com/fosfrancesco/md_beat_this>. Code, Gewichte, Vorhersagen und Aktivierungen unter **CC BY-NC 4.0**
(nicht-kommerzielle Nutzung mit Namensnennung).

Weitere Bibliotheken, die per pip installiert werden: PyTorch (BSD-3-Clause), librosa (ISC), NumPy und SciPy
(BSD-3-Clause), soundfile (BSD-3-Clause), PyAV (BSD-3-Clause; bringt FFmpeg-Bibliotheken mit, LGPL). Die Web-App in
`dist/` enthält React, React DOM, scheduler (MIT) und lucide-react (ISC); ihre Lizenztexte stehen in
[`dist/.vite/license.md`](dist/.vite/license.md).

BeatAnalyzer steht unter der [MIT-Lizenz](LICENSE).

Aufbau des Projekts, Tests und Release: [docs/development.md](docs/development.md) (englisch).
