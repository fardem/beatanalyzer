# Test – Version 0.7.0

Die Nummern sind die aus dem Plan und dem Prüfbericht. I1–I3 stehen noch aus dem Test 0.6.4 hier, dafür fehlt ein Ergebnis.
Die Spalte „Ergebnis“ ist für dich: „ok“ reicht, sonst kurz, was anders war.

## Vorher

1. Neue Version holen:
   - **nach dem Release:** `update.bat` doppelklicken;
   - **vor dem Release:** auf GitHub den Branch wählen, *Code → Download ZIP*, den Inhalt über deinen BeatAnalyzer-Ordner
     kopieren und `install_and_run.bat` starten. Der Ordner `venv` bleibt dabei erhalten.
2. `start.bat` starten. Das bringt auch das Resolve-Skript auf den neuen Stand.
3. DaVinci Resolve neu starten.

Wo nichts anderes steht: mit **beat_this** analysieren.

## Installation und Start

| Nr. | Was tun | Was soll passieren | Ergebnis |
|---|---|---|---|
| 9 | `update.bat`, danach `debug_system.bat`. Wenn möglich `install_and_run.bat` auf einem PC ohne Git | beat_this „version 1.1.0“, Kopfzeile zeigt das Modell und nicht „librosa (Ersatz)“; keine Meldung über Git | |
| 34 | `start.bat` starten, dann noch einmal | das zweite Fenster sagt „already running“, der Browser öffnet die Seite; keine Fehlermeldung | |
| 33 | eine Datei wie „Song (Remix).mp3“ und eine wie „Simon & Garfunkel.mp3“ auf `run_cli.bat` ziehen; danach eine Datei, die keine Musik ist | Analyse läuft bis „Done.“; bei der falschen Datei steht „The analysis failed“ und kein „Done.“ | |
| 35 | nur wenn du neu installierst: `install_and_run.bat` ohne `venv`-Ordner | Zeile „Python found“ mit 3.10 bis 3.13; am Ende die wirklich installierte PyTorch-Version | |
| 37 | nach dem Update auf 0.7.0 `update.bat` noch einmal ausführen | „BeatAnalyzer 0.7.0 is up to date.“; „files replaced“ statt „Dateien ersetzt“ steht erst beim nächsten Update da, denn auf 0.7.0 bringt dich noch der alte Updater | |

## Resolve

| Nr. | Was tun | Was soll passieren | Ergebnis |
|---|---|---|---|
| 1 | MP3 mit großem Cover (über 256 KB) in die Timeline legen, Marker setzen, an den ersten Beat zoomen | Marker sitzt auf dem Schlag, nicht ein bis zwei Frames davor | |
| 10 | Song in der Timeline in etwa 10 Stücke schneiden, Marker setzen | die Zahl hinter „Marker werden gesetzt“ ist etwa doppelt so groß wie die Zahl der Beats, nicht das Zehnfache; es dauert nicht länger als mit einem Stück | |
| 11 | denselben Song noch einmal mit Markern versehen; danach „BeatAnalyzer-Marker entfernen“ → Entfernen und dabei das Fenster verschieben; einmal während des Entfernens auf das X klicken | „Alte Marker werden entfernt 350 / 800“ zählt hoch, das Fenster lässt sich bewegen (bitte notieren, ob es ruckelt); nach dem X schließt es, sobald alle Marker weg sind; ein von Hand gesetzter Marker bleibt | |
| 12 | im Media Pool von Hand einen Marker genau auf einen Beat setzen, dann Marker setzen; danach ein Lauf ohne den Hand-Marker | erst gelb mit „1 Marker übersprungen“, dann grün | |
| 13 | Web-App: Shift+M auf einer „1“, auf der ein Abschnitt beginnt; JSON exportieren, in Resolve laden | ein Marker in der Cue-Farbe mit Namen wie „Cue 1 · Abschnitt B ▲ +6 dB – Takt 33“; „Entfernen“ nimmt ihn mit weg | |
| 18 | nach einem fertigen Lauf „Nächster Clip“, anderen Song auswählen, analysieren; am Ende OK (einmal mit Enter) | zurück zur Auswahl, Ergebnis weg, Einstellungen noch da; OK und Enter schließen wie bisher | |
| 19 | Songdatei auf der Festplatte kurz umbenennen und analysieren (Fehler), dann einen anderen Clip wählen, dann zurück | roter Kasten; beim anderen Clip ist er weg und „Analysieren“ geht; beim ersten Clip ist er wieder da | |
| 20 | Markerfarben aufklappen, Analyse starten, auf Reiter, Modelle, Häkchen und Farblisten schauen; danach „Nächster Clip“ | alles grau, aber gut lesbar; danach sehen Häkchen und Farblisten aus wie vorher | |
| 21 | md_beat_this wählen, Häkchen noch nicht setzen | rechts neben dem Häkchen gelb „← Häkchen setzen“, oben der Clip normal weiß; mit Häkchen ist der Hinweis weg; das Fenster wird nicht breiter | |
| 22 | Maus auf die kleinen Farbfelder rechts neben „Markerfarben anpassen“ | „Downbeat: Red“, „Beat 2: Cyan“ …, heller Text auf dunklem Grund | |
| 23 | Song in die Timeline legen, auf den Text unter „Subtitle Track in der Timeline anlegen“ schauen, Häkchen aus- und einschalten | keine leere Zeile darunter, nichts abgeschnitten | |
| 24 | im Resolve-Fenster eine MP3 auswählen; danach in der Web-App die Sprache auf Türkisch stellen und das Resolve-Fenster neu öffnen | Hinweis ohne „50 ms“; überall „klip“ statt „clip“ | |
| I3 | Resolve-Fenster: *Markerfarben anpassen* aufklappen | über „Aus der Web-App“ ist etwa eine halbe Zeile Luft; die Überschrift klebt nicht mehr an der Reihe Downbeat … übrige | |

## Web-App

| Nr. | Was tun | Was soll passieren | Ergebnis |
|---|---|---|---|
| 40 | Startseite öffnen | keine Demo-Songs mehr, nur Modelle, „Glätten“ und das Ablagefeld | |
| 2 | Song mit bekanntem Tempo analysieren (z. B. 128 BPM); danach die BPM in Beat-Tabelle und Marker-Notizen ansehen | Kachel, Haupttempo über der Tempokurve und Haupt-Peak im Histogramm zeigen dieselbe Zahl, höchstens etwa 0,1 daneben; in Tabelle und Notizen kein Wechsel zwischen 125,0 und 130,4 mehr | |
| 3 | denselben gleichmäßigen Song ansehen, danach einen mit deutlichem Tempowechsel oder live gespielten | erst „sehr gleichmäßig“, „Raster gleichmäßig“, Tempokarte zugeklappt; dann „Tempo schwankt“, Karte offen (falls du sie nie selbst auf- oder zugeklappt hast) | |
| 4 | einen Song mit beat_this analysieren, der bisher einzelne Takte mit 5 Beats hatte; an diese Stellen gehen | keine zwei Beat-Linien direkt nebeneinander (unter 150 ms) | |
| 5 | einen Walzer analysieren; danach bei einem 4/4-Song mehrere Ausschnitte von etwa 15 s ansehen | kein Vorschlag „4 Beats pro Takt“, keine Vorschläge „½ Beat“, wo der Klick richtig sitzt | |
| 6 | mitten im Song abspielen, hineinzoomen, „Glätten“ verschieben; dasselbe pausiert | Musik läuft weiter, Stelle und Zoom bleiben, nur die Takte ändern sich; die angezeigte Taktnummer passt zur Linie | |
| 7 | Lautstärke verschieben, „Mitlaufen“ anklicken, einen Knopf drücken; jeweils danach Leertaste und M. Player-Feld zuklappen und Leertaste; dann im Suchfeld der Beat-Tabelle tippen | Leertaste spielt/stoppt, M setzt einen Cue; im Suchfeld erscheinen nur die Buchstaben | |
| 8 | in einem Song über 4 Minuten nah an einen Beat zoomen | die Spitzen von BAF und DAF liegen auf den Linien, nicht links davon | |
| 14 | Korrektur und einige Cues setzen, F5, denselben Song laden, „Übernehmen“; danach auf den Papierkorb neben „Cue setzen“ klicken und unten auf „Rückgängig“ | oben eine Zeile „Gespeicherte Bearbeitung vom …“, nach dem Klick ist alles wieder da, auch das Glätten; die Cues kommen zurück | |
| 14 | die Songdatei umbenennen und laden; danach einen neuen Mix unter dem alten Namen laden | umbenannt: wird angeboten; neuer Mix: keine Zeile | |
| 15 | `start.bat` frisch starten (dann lädt er zuerst das Modell), Song laden und sofort „Abbrechen“; denselben Song noch einmal laden, Glätten verschieben und sofort „Neue Datei“ | zurück auf der Startseite, die Zeit lief mit, kein alter Song taucht später auf | |
| 16 | `start.bat` frisch starten, Song laden und sofort das Serverfenster schließen; `start.bat` wieder starten, im alten Tab „Erneut versuchen“ | roter Kasten mit zwei Knöpfen, oben „kein Server“, kein Ergebnis; danach das normale Ergebnis | |
| 16 | Serverfenster schließen, im offenen Tab einen Song laden, „Grob im Browser rechnen“ klicken, exportieren, die JSON in Resolve laden | gelber Hinweis im Ergebnis und im Export; Resolve nennt „browser – ohne Server, nur grob berechnet“ | |
| 17 | Exportieren, Modell-Info, „Lokal starten“ und den Hinweis zu md_beat_this öffnen; Leertaste, M, Tab, dann Escape | nichts spielt, kein neuer Cue, Escape schließt | |
| 17 | Song aus dem Explorer auf die Wellenform ziehen; einmal wieder aus dem Fenster hinausziehen; ein Bild ablegen | „Song hier ablegen“, dann wird der neue Song analysiert; beim Hinausziehen verschwindet der Hinweis; beim Bild eine Meldung; nie ein neuer Tab | |
| 25 | drei Cues mit M setzen, „Tempo ½×“, dann „Rückgängig“ | alle drei Cues sitzen wieder genau wie vorher | |
| 26 | Kachel „Taktart“ merken, dann einen Beat in der Tabelle um 10 ms schieben | keine Zahl in den Kacheln springt | |
| 27 | Glätten, beide Lautstärken und Geschwindigkeit verstellen, Metronom aus; „Neue Datei“, danach F5 | Werte bleiben; auf der Startseite steht unter den Modellen „Glätten“ mit deinem Wert | |
| 28 | pausiert in der Beat-Tabelle auf den Play-Knopf einer Zeile klicken | der Song spielt ab diesem Beat | |
| 29 | → und ← drücken, dann mit Umschalt; → etwa 6 s gedrückt halten; beim Abspielen mehrmals zügig ←; eine Korrektur machen und Strg+Z | Beat für Beat, mit Umschalt von „1“ zu „1“; gehalten läuft es flüssig durch; beim Abspielen geht es mit jedem ← weiter zurück; die Korrektur ist zurückgenommen. Alle Tasten stehen im „?“ am Player | |
| 30 | zwei Cues setzen und auf die Wellenform schauen | gelbe Fahnen „Cue 1“, „Cue 2“, in der Übersicht gelbe Dreiecke | |
| 31 | Seite auf deinem Bildschirm im Vollbild ansehen, einmal mit deiner Windows-Skalierung | kleine Texte gut lesbar, Wellenform nutzt die Breite, nichts abgeschnitten | |
| 32 | Song laden, nichts abspielen, Seite 1 Minute stehen lassen, Task-Manager ansehen; danach mehrere Songs nacheinander laden | Browser bei nahe 0 % CPU und GPU | |
| 38 | einen Song nehmen, der in der Beat-Evidenz „Raster passt“ zeigt; „+1 Beat“ klicken, dann den Vorschlag „−1 Beat“ mit einem Doppelklick auf „Anwenden“ übernehmen | „2 Schritt(e) aktiv“, danach „Raster passt“ | |
| I1 | Wellenform auf 15 s zoomen, Song abspielen; den **blauen Rahmen** anfassen und langsam hin und her ziehen, dann loslassen. Zum Vergleich einmal ins freie Feld der Übersicht klicken und ziehen. Danach Schleife „Ausschnitt“ (gelb A-B) einschalten und den Rahmen nochmal ziehen | beim Ziehen des Rahmens läuft der Playhead mit der Maus mit und man hört, wo man ist (Scrubbing) – genau wie beim Ziehen im freien Feld; nach dem Loslassen spielt der Song dort weiter. Ein Klick auf den Rahmen ohne Ziehen ändert nichts. Mit Schleife „Ausschnitt“: kein Scrubbing, die Schleife beginnt am linken Rand | |
| I2 | Beat-Tabelle: einen Beat ±10 ms verschieben, dann Rückgängig und Zurücksetzen | „1 Schritt(e) aktiv“, **Rückgängig** und Zurücksetzen (Kreispfeil) stehen in der Kopfzeile der Tabelle links neben „AKTION“; die Leiste darüber hat nur noch Mitlaufen, Filter und Suche | |

## README

| Nr. | Was tun | Was soll passieren | Ergebnis |
|---|---|---|---|
| README | die README in deiner Sprache auf GitHub durchlesen | stimmt mit dem Programm überein; Bilder der Web-App neu, die aus Resolve noch alt | |

Nr. 36 zeigt sich beim Release auf GitHub: Unter *Actions* laufen erst die Tests, dann entsteht das ZIP. Nr. 39 zeigt sich
nur, wenn md_beat_this nicht installiert ist; das prüft ein automatischer Test.
