"""What analyze_cli.py (run_cli.bat) prints."""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analyze_cli  # noqa: E402


def result(times):
    beats = [{"id": i + 1, "time": t, "barIndex": 1, "beatInBar": i % 4 + 1, "isDownbeat": i % 4 == 0, "confidence": None,
              "instantBpm": 120.0, "deltaMs": 0} for i, t in enumerate(times)]
    return {"engine": "beat_this", "metadata": {"fileName": "a.wav", "duration": 20.0}, "globalBpm": 120.0, "beats": beats,
            "timeSignature": {"name": "4/4 (Standard)"}, "totalBeats": len(beats), "totalBars": 0, "tempoStability": 100}


class CliTests(unittest.TestCase):
    def run_cli(self, times):
        with tempfile.TemporaryDirectory() as tmp:
            song, out = Path(tmp, "a.wav"), io.StringIO()
            song.write_bytes(b"x")
            with mock.patch.object(analyze_cli, "analyze_audio_file", return_value=result(times)), \
                    mock.patch.object(sys, "argv", ["analyze_cli.py", str(song)]), redirect_stdout(out):
                analyze_cli.main()
            self.assertTrue(os.path.exists(Path(tmp, "a_beat_this.json")))
        return out.getvalue()

    def test_song(self):
        self.assertIn("120.0 BPM", self.run_cli([0.5, 1.0, 1.5]))

    def test_no_beats_is_no_song_of_120_bpm(self):
        for times in ([], [3.0]):
            out = self.run_cli(times)
            self.assertIn("No beats found", out)
            self.assertNotIn("BPM", out)
            self.assertNotIn("100%", out)


if __name__ == "__main__":
    unittest.main()
