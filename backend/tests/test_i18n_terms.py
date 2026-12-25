"""Glossary checks of the language files (concept 3.2): Resolve terms stay English in every language."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LANG = ROOT / "lang"


def plugin(code):
    return json.loads((LANG / f"{code}.json").read_text(encoding="utf-8"))["plugin"]


def texts(code):
    out = []

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        else:
            out.append(str(v))
    walk(json.loads((LANG / f"{code}.json").read_text(encoding="utf-8")))
    return out


class GlossaryTests(unittest.TestCase):
    def test_turkish_says_marker(self):
        # Resolve test 0.3.0: Resolve has no Turkish interface, so "marker" stays the English word (not "işaretçi")
        self.assertEqual([t for t in texts("tr") if "işaretç" in t.lower()], [])

    def test_turkish_says_klip(self):
        # one word for it; "Compound Clip" is a name in Resolve, {clip} a placeholder
        for text in texts("tr"):
            self.assertNotRegex(re.sub(r"\{\w+\}|Compound Clip", "", text), r"(?i)clip")

    def test_every_plugin_text_is_used(self):
        code = (ROOT / "resolve" / "BeatAnalyzer_Markers.lua").read_text(encoding="utf-8").split("-- <<< BA-CONFIG <<<")[1]
        code += "".join(p.read_text(encoding="utf-8") for p in (ROOT / "src").rglob("*.ts*"))
        built = re.compile(r"reason_\w+|analyze_(none|many|no_path)|step_(model|analyze|write)")   # names put together
        self.assertEqual([k for k in plugin("en") if not re.search(rf"plugin\.{k}\b", code) and not built.fullmatch(k)], [])

    def test_messages_promise_nothing_unknown_and_need_no_test_script(self):
        for code in ("de", "en", "tr"):
            for key in ("note_mp3", "warn_mp3"):                 # the delay of the file is not known here
                self.assertNotRegex(plugin(code)[key], r"\d+ ms", (code, key))
            self.assertEqual([k for k, v in plugin(code).items() if ".lua" in v or "Console" in v], [], code)

    def test_progress_line_does_not_repeat_itself(self):
        # Resolve test 0.3.0: "Parça analiz ediliyor (analiz ediliyor)"
        for code in ("de", "en", "tr"):
            plugin = json.loads((LANG / f"{code}.json").read_text(encoding="utf-8"))["plugin"]
            task, step = plugin["task_analyze"].lower(), plugin["step_analyze"].lower()
            self.assertNotIn(step, task, code)

    def test_the_program_speaks_english(self):
        # printed lines, error texts and comments outside lang/*.json
        german = re.compile(r"\b(aktualisiert|Aufruf|Dateien?|einrichten|entfernt|ersetzt|extrahieren|Fehler|ggf|installieren|"
                            r"Installiert|kein|keine|neu|Neuestes|nicht|oder|Signalverarbeitung|Skript|unbekannt|und|wird|geschrieben|Vorlage)\b")
        files = [p for pattern in ("backend/*.py", "scripts/*.*", "*.bat", "*.sh", "requirements.txt", ".github/workflows/*.yml")
                 for p in sorted(ROOT.glob(pattern))]
        self.assertGreater(len(files), 20)
        self.assertEqual([f"{p.name}:{no}: {line.strip()}" for p in files
                          for no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if german.search(line)], [])


if __name__ == "__main__":
    unittest.main()
