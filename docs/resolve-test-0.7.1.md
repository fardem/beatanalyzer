# Test – Version 0.7.1

Nur das, was sich gegenüber 0.7.0 geändert hat. Analyse und Resolve-Fenster sind gleich geblieben.
Die Spalte „Ergebnis“ ist für dich: „ok“ reicht, sonst kurz, was anders war.

## Vorher

1. Neue Version holen:
   - **nach dem Release:** in der Web-App auf *Update* klicken. Danach zuerst Nr. 1 ansehen, erst dann weiter mit
     Schritt 2;
   - **vor dem Release:** auf GitHub den Branch wählen, *Code → Download ZIP*, den Inhalt über deinen BeatAnalyzer-Ordner
     kopieren und `install_and_run.bat` starten. Der Ordner `venv` bleibt dabei erhalten.
2. Schwarzes Fenster schließen, `start.bat` starten.
3. DaVinci Resolve neu starten.

## Tests

| Nr. | Was tun | Was soll passieren | Ergebnis |
|---|---|---|---|
| 1 | nach dem Klick auf *Update* F5 drücken, dann neu starten (Schritt 2) | beim Schritt von 0.7.0 auf 0.7.1 kommt die Meldung noch auf Englisch (sie stammt aus 0.7.0); nach F5 steht der Hinweis zum Neustart in deiner Sprache da, nach dem Neustart oben „v0.7.1“ und kein Hinweis mehr | |
| 2 | oben rechts auf „GitHub“ klicken | die Seite von BeatAnalyzer öffnet sich | |
| 3 | eine Datei ohne Musik laden (Stille); dieselbe Datei auf `run_cli.bat` ziehen | gelbe Zeile „… keine oder zu wenige Beats gefunden …“, in den Kacheln „–“; im schwarzen Fenster „No beats found“ | |
| 4 | einen normalen Song laden | alles wie in 0.7.0 | |
| 5 | Zahnrad an der Kachel md_beat_this; danach „Lokal starten“ öffnen und ganz nach unten gehen | im ersten Fenster steht nichts mehr von ffmpeg; im zweiten steht es als letzter Punkt, ohne Warnfarbe | |
| 6 | alle schwarzen Fenster schließen, den BeatAnalyzer-Ordner umbenennen; eine Audiodatei auf `run_cli.bat` ziehen, Fenster schließen; `install_and_run.bat` starten; danach alle Fenster schließen, zurückbenennen und `start.bat` starten | alles läuft, keine Meldung wie „Fatal error in launcher“ oder „No module named …“ | |
| 7 | `debug_system.bat` starten | läuft bis zum Ende durch | |
| 8 | nur wenn du neu installierst: Größe des Ordners `venv` ansehen | mit deiner RTX 5080 etwa 8 GB, Download etwa 3,5 GB | |
