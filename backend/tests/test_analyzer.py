"""
Tests fuer backend/analyzer.py
Ausfuehren:  python -m unittest discover -s backend/tests -v
"""

import os
import sys
import tempfile
import time
import types
import importlib
import unittest
from unittest import mock

import numpy as np
import soundfile as sf

# load it first, so a torch stub in a test does not disturb the backend detection of scipy
import librosa.onset  # noqa: F401
import librosa.beat  # noqa: F401
import scipy.signal  # noqa: F401

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

SR = 44100


def write_click_track(path, bpm=120.0, seconds=12.0):
    y = np.zeros(int(SR * seconds), dtype=np.float32)
    k = np.arange(int(0.05 * SR))
    for i, t in enumerate(np.arange(0.5, seconds, 60.0 / bpm)):
        n = int(t * SR)
        f = 1500 if i % 4 == 0 else 800
        burst = (0.9 if i % 4 == 0 else 0.5) * np.sin(2 * np.pi * f * k / SR) * np.exp(-k / (0.01 * SR))
        y[n:n + len(k)] += burst[: len(y) - n]
    sf.write(path, y, SR)


def load_analyzer_with_fake_beat_this(fake_inference):
    pkg = types.ModuleType("beat_this")
    pkg.inference = fake_inference
    sys.modules["beat_this"] = pkg
    sys.modules["beat_this.inference"] = fake_inference
    sys.modules.pop("analyzer", None)
    return importlib.import_module("analyzer")


class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.wav = os.path.join(self.tmp, "click.wav")
        write_click_track(self.wav)

    def tearDown(self):
        for name in ("beat_this", "beat_this.inference", "md_beat_this", "md_beat_this.inference", "analyzer"):
            sys.modules.pop(name, None)

    def test_m4a_is_read_without_ffmpeg(self):
        # Resolve test 0.2.2: m4a (AAC) failed without an installed ffmpeg; PyAV brings its own decoders
        try:
            import av
        except ImportError:
            self.skipTest("PyAV (av) not installed")
        y, sr = sf.read(self.wav, dtype="float32")
        m4a = os.path.join(self.tmp, "click.m4a")
        with av.open(m4a, "w") as out:
            stream = out.add_stream("aac", rate=SR, layout="mono")
            frame = av.AudioFrame.from_ndarray(y.reshape(1, -1), format="flt", layout="mono")
            frame.sample_rate = SR
            for packet in stream.encode(frame):
                out.mux(packet)
            for packet in stream.encode(None):
                out.mux(packet)
        sys.modules["beat_this"] = None
        sys.modules.pop("analyzer", None)
        analyzer = importlib.import_module("analyzer")
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = ""                                  # no ffmpeg anywhere
        try:
            m, msr = analyzer.load_audio_safely(m4a)
        finally:
            os.environ["PATH"] = old_path
        self.assertEqual(msr, 44100)
        self.assertAlmostEqual(len(m) / msr, len(y) / SR, delta=0.05)
        # (whether the AAC encoder delay is dropped depends on the edit list the encoder writes; with an m4a from
        # ffmpeg the start matched the WAV to the sample, checked by hand)

    def test_without_pyav_an_installed_ffmpeg_is_used(self):
        import shutil
        if not shutil.which("ffmpeg"):
            self.skipTest("no ffmpeg on this machine")
        ogg_free = os.path.join(self.tmp, "click.m4a")
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", self.wav, "-c:a", "aac", ogg_free], check=True)
        sys.modules["beat_this"] = None
        sys.modules["av"] = None                                  # PyAV missing
        try:
            sys.modules.pop("analyzer", None)
            analyzer = importlib.import_module("analyzer")
            m, msr = analyzer.load_audio_safely(ogg_free)
            w, _ = analyzer.load_audio_safely(self.wav)
        finally:
            sys.modules.pop("av", None)
        self.assertEqual(msr, 44100)
        first = lambda a: int(np.argmax(np.abs(a) > 0.3))
        self.assertLess(abs(first(m) - first(w)) / 44100, 0.005)   # ffmpeg drops the AAC encoder delay

    def test_unreadable_format_names_the_remedy(self):
        bad = os.path.join(self.tmp, "kaputt.m4a")
        with open(bad, "wb") as f:
            f.write(b"no audio")
        sys.modules["beat_this"] = None
        sys.modules["av"] = None
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = ""
        try:
            sys.modules.pop("analyzer", None)
            analyzer = importlib.import_module("analyzer")
            with self.assertRaises(RuntimeError) as ctx:
                analyzer.load_audio_safely(bad)
        finally:
            os.environ["PATH"] = old_path
            sys.modules.pop("av", None)
        self.assertIn("pip install av", str(ctx.exception))

    def test_resolve_offset_goes_into_the_marker_json(self):
        from analyzer import resolve_marker_data
        result = {"metadata": {"fileName": "a.mp3", "duration": 1.0}, "globalBpm": 120.0,
                  "timeSignature": {"name": "4/4"}, "beats": [], "resolveOffset": 0.05118}
        self.assertEqual(resolve_marker_data(result)["resolveOffset"], 0.05118)
        result["resolveOffset"] = 0.0   # MP3 without Xing frame: checked, no shift; the field stays
        self.assertEqual(resolve_marker_data(result)["resolveOffset"], 0.0)
        del result["resolveOffset"]
        self.assertNotIn("resolveOffset", resolve_marker_data(result))

    def test_fallback_without_beat_this(self):
        sys.modules["beat_this"] = None  # erzwingt ImportError
        sys.modules.pop("analyzer", None)
        analyzer = importlib.import_module("analyzer")
        self.assertFalse(analyzer.BEAT_THIS_AVAILABLE)

        result = analyzer.analyze_audio_file(self.wav, "click.wav")
        self.assertIn("Librosa", result["engine"])
        self.assertAlmostEqual(result["globalBpm"], 120.0, delta=2.0)
        self.assertEqual(result["timeSignature"]["numerator"], 4)

    # --- helpers -------------------------------------------------------------------------------------

    def analyze_without_beat_this(self):
        sys.modules["beat_this"] = None  # erzwingt ImportError
        sys.modules.pop("analyzer", None)
        self.analyzer = importlib.import_module("analyzer")
        return self.analyzer.analyze_audio_file(self.wav, "click.wav")

    def analyze_with_fake(self, init_raises=None, frames_raise=None, calls=None, no_downbeats=False,
                          extra_downbeat_at=None, smooth=True, extra_logit=0.5,
                          protect=None, extra_beat_at=None):
        """Analyse with FakeBeatThis (50 frames/s, 600 frames): beat logit 4.0 at every beat (0.5 s, 1.0 s, ...),
        downbeat logit 2.0 one frame after every fourth beat, -4.0 everywhere else."""
        calls = {} if calls is None else calls
        beats = np.arange(0.5, 12.0, 0.5)

        class FakeBeatThis:
            def __init__(self, checkpoint_path="final0", device="cpu", float16=False, dbn=False):
                if init_raises:
                    raise init_raises
                calls["init"] = dict(checkpoint_path=checkpoint_path, device=device)

            def signal2spect(self, signal, sr):
                calls["signal"], calls["sr"] = signal, sr
                return "spect"

            def spect2frames(self, spect):
                calls["frames"] = calls.get("frames", 0) + 1
                if frames_raise and not calls.get("stop_raising"):
                    raise frames_raise
                beat = np.full(600, -4.0)
                down = np.full(600, -4.0)
                for i, t in enumerate(beats):
                    beat[int(round(t * 50))] = 4.0
                    if i % 4 == 0:
                        down[int(round(t * 50)) + 1] = 2.0
                if extra_downbeat_at is not None:          # doubtful extra downbeat reported by the model
                    down[int(round(extra_downbeat_at * 50))] = extra_logit
                return beat, down

            def frames2beats(self, beat_logits, downbeat_logits):
                downs = [] if no_downbeats else list(beats[::4])
                if extra_downbeat_at is not None:
                    downs = sorted(downs + [extra_downbeat_at])
                found = beats if extra_beat_at is None else np.sort(np.append(beats, extra_beat_at))
                return found, np.array(downs)

        class ExplodingFile2Beats(FakeBeatThis):
            def __call__(self, audio_path):
                raise AssertionError("File2Beats must not be used (torchaudio/FFmpeg dependency)")

        fake = types.ModuleType("beat_this.inference")
        fake.Audio2Beats = FakeBeatThis
        fake.File2Beats = ExplodingFile2Beats

        torch_stub_needed = "torch" not in sys.modules
        if torch_stub_needed:
            torch_stub = types.ModuleType("torch")
            torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
            sys.modules["torch"] = torch_stub
        try:
            self.analyzer = load_analyzer_with_fake_beat_this(fake)
            self.assertTrue(self.analyzer.BEAT_THIS_AVAILABLE)
            kw = {} if protect is None else {"protect": protect}
            return self.analyzer.analyze_audio_file(self.wav, "click.wav", smooth=smooth, **kw)
        finally:
            if torch_stub_needed:
                sys.modules.pop("torch", None)

    # --- beat_this ---------------------------------------------------------------------------------

    def test_model_load_failure_logs_the_real_cause(self):
        # seen at the user: beat_this hides the reason of a failed download behind "Could not load the checkpoint"
        import contextlib, io, urllib.error

        def hidden():
            try:
                raise urllib.error.URLError("getaddrinfo failed")
            except Exception:
                raise ValueError("Could not load the checkpoint given the provided name", "final0")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.analyze_with_fake(init_raises=None)
            self.analyzer.predictor_instance = None

            class Failing:
                def __init__(self, *a, **k):
                    hidden()
            self.analyzer.Audio2Beats = Failing
            torch_stub = types.ModuleType("torch")
            torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
            had_torch = sys.modules.get("torch")
            sys.modules["torch"] = had_torch or torch_stub
            try:
                self.assertIsNone(self.analyzer.get_predictor())
            finally:
                if had_torch is None:
                    sys.modules.pop("torch", None)
        self.assertIn("getaddrinfo failed", out.getvalue())

    def test_model_load_failure_falls_back_even_if_the_cause_cannot_be_read(self):
        self.analyze_with_fake()
        self.analyzer.predictor_instance = None

        class Failing:
            def __init__(self, *a, **k):
                raise ValueError("Could not load the checkpoint given the provided name", "final0")
        self.analyzer.Audio2Beats = Failing
        torch_stub = types.ModuleType("torch")
        torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
        had_torch, had_check = sys.modules.get("torch"), sys.modules.get("model_check", "missing")
        sys.modules["torch"] = had_torch or torch_stub
        sys.modules["model_check"] = None                       # import fails inside the error handler
        try:
            self.assertIsNone(self.analyzer.get_predictor())    # no exception: the analysis falls back
        finally:
            if had_torch is None:
                sys.modules.pop("torch", None)
            if had_check == "missing":
                sys.modules.pop("model_check", None)
            else:
                sys.modules["model_check"] = had_check

    def test_beat_this_gets_decoded_signal_not_file_path(self):
        calls = {}
        result = self.analyze_with_fake(calls=calls)
        self.assertEqual(result["engine"], "CPJKU beat_this Transformer")
        self.assertEqual(calls["init"]["checkpoint_path"], "final0")
        self.assertIsInstance(calls["signal"], np.ndarray)
        self.assertEqual(calls["signal"].ndim, 1)
        self.assertGreater(calls["sr"], 0)
        self.assertEqual(result["totalBeats"], 23)
        self.assertAlmostEqual(result["globalBpm"], 120.0, delta=0.5)

    def test_a_beat_reported_twice_is_one_beat(self):
        result = self.analyze_with_fake(extra_beat_at=3.08)
        self.assertEqual(result["totalBeats"], 23)
        self.assertEqual({b["deltaMs"] for b in result["beats"][1:]}, {500})
        self.assertEqual(max(b["beatInBar"] for b in result["beats"]), 4)

    def test_confidence_from_model_values(self):
        result = self.analyze_with_fake()
        self.assertEqual(result["beats"][1]["confidence"], 0.982)   # sigmoid(4.0)
        self.assertEqual(result["beats"][0]["confidence"], 0.881)   # Downbeat: sigmoid(2.0), einen Frame daneben

    def test_curves_from_model(self):
        result = self.analyze_with_fake()
        curve = result["activationCurve"]
        self.assertEqual(result["activationSource"], "beat_this")
        self.assertEqual(max(p["beatActivation"] for p in curve), 0.982)
        self.assertEqual(max(p["downbeatActivation"] for p in curve), 0.881)

    def test_curve_peaks_stand_at_their_own_time(self):
        self.analyze_without_beat_this()
        beat, down = np.zeros(30000), np.zeros(30000)           # 10 minutes: blocks of 3 frames
        beat[2501], down[2503] = 0.9, 0.8
        curve = self.analyzer.activation_curve(beat, down)
        self.assertEqual([p["time"] for p in curve if p["beatActivation"] == 0.9], [50.02])
        self.assertEqual([p["time"] for p in curve if p["downbeatActivation"] == 0.8], [50.06])
        self.assertLessEqual(len(curve), 20000)
        times = [p["time"] for p in curve]
        self.assertEqual(times, sorted(set(times)))

    def test_curve_of_a_song_up_to_200_s_has_every_frame(self):
        self.analyze_without_beat_this()
        curve = self.analyzer.activation_curve(np.zeros(10000), None)
        self.assertEqual((len(curve), curve[1]["time"], curve[-1]["time"]), (10000, 0.02, 199.98))
        self.assertTrue(all(p["downbeatActivation"] is None for p in curve))

    def test_librosa_has_no_confidence(self):
        result = self.analyze_without_beat_this()
        self.assertTrue(all(b["confidence"] is None for b in result["beats"]))
        self.assertEqual(result["activationSource"], "onset")
        self.assertTrue(all(p["downbeatActivation"] is None for p in result["activationCurve"]))
        self.assertIsNone(self.analyzer.resolve_marker_data(result)["markers"][0]["confidence"])

    def test_meter_and_bar_share(self):
        self.analyze_without_beat_this()
        beats = [i * 0.5 for i in range(40)]
        downs = [beats[i] for i in range(0, 36, 4)] + [beats[36], beats[39]]   # 9 Takte zu 4, einer zu 3
        self.assertEqual(self.analyzer.meter_from_beats(beats, downs), (4, 90))
        self.assertEqual(self.analyzer.meter_from_beats(beats, [0.0]), (4, None))
        self.assertEqual(self.analyzer.meter_from_beats(beats, []), (4, None))

    def test_time_signature_fields(self):
        ts = self.analyze_with_fake()["timeSignature"]
        self.assertEqual(ts, {"numerator": 4, "denominator": 4, "name": "4/4", "barShare": 100})


    def test_beat_this_without_downbeats(self):
        result = self.analyze_with_fake(no_downbeats=True)
        self.assertEqual(result["timeSignature"], {"numerator": 4, "denominator": 4, "name": "4/4", "barShare": None})
        self.assertTrue(result["beats"][0]["isDownbeat"])
        self.assertEqual(result["beats"][0]["confidence"], 0.982)   # forced downbeat: beat probability

    def test_librosa_has_no_bar_share(self):
        self.assertIsNone(self.analyze_without_beat_this()["timeSignature"]["barShare"])

    def test_health_does_not_start_cuda(self):
        calls = []
        torch_stub = types.ModuleType("torch")
        torch_stub.cuda = types.SimpleNamespace(
            is_available=lambda: True, is_initialized=lambda: False,
            get_device_name=lambda i: calls.append(i) or "RTX Test")
        sys.modules["torch"] = torch_stub
        try:
            fake = types.ModuleType("beat_this.inference")
            fake.Audio2Beats = object
            analyzer = load_analyzer_with_fake_beat_this(fake)
            self.assertEqual(analyzer.engine_status(), {"id": "beat_this", "device": "cuda", "gpu": None,
                                                        "fallbackReason": None, "model": analyzer.MODELS["beat_this"]})
            self.assertEqual(calls, [])
            torch_stub.cuda.is_initialized = lambda: True
            self.assertEqual(analyzer.engine_status()["gpu"], "RTX Test")
        finally:
            sys.modules.pop("torch", None)

    def test_analysis_smooths_a_doubtful_bar(self):
        result = self.analyze_with_fake(extra_downbeat_at=1.5)   # extra doubtful downbeat (logit 0.5) at beat 2
        self.assertTrue(result["barSmoothing"]["applied"])
        self.assertEqual(result["barSmoothing"]["changedBeats"], 1)
        self.assertEqual(result["barSmoothing"]["meter"], 4)
        self.assertTrue(all(b["beatInBar"] == (i % 4) + 1 for i, b in enumerate(result["beats"])))
        self.assertEqual([b["barIndex"] for b in result["beats"][:9]], [1, 1, 1, 1, 2, 2, 2, 2, 3])
        self.assertLess(result["timeSignature"]["barShare"], 100)    # share before smoothing
        self.assertEqual(result["beats"][2]["confidence"], 0.982)    # no downbeat now: beat value
        self.assertEqual(result["totalBars"], len(result["downbeats"]))

    def test_analysis_without_smoothing_keeps_the_model(self):
        result = self.analyze_with_fake(extra_downbeat_at=1.5, smooth=False)
        self.assertFalse(result["barSmoothing"]["applied"])
        self.assertTrue(result["beats"][2]["isDownbeat"])            # beat at 1.5 s stays a downbeat

    def test_beat_numbers_count_on_after_a_short_bar(self):
        # a clear extra downbeat (logit 4) at 1.5 s: bars of 2 beats then 4; numbers must be 1 2 | 1 2 3 4
        # protect 0.85: the model's own downbeats (logit 2 = 0.88) stay too; with the default 0.95 the grid may
        # turn the first two beats into a pickup, which is not what this test is about
        result = self.analyze_with_fake(extra_downbeat_at=1.5, extra_logit=4.0, protect=0.85)
        self.assertEqual([b["beatInBar"] for b in result["beats"][:6]], [1, 2, 1, 2, 1, 2])
        self.assertTrue(result["beats"][2]["isDownbeat"])

    def test_beats_are_counted_like_in_the_web_app(self):
        self.analyze_without_beat_this()
        down = {2, 6, 11}                                # pickup of 2 beats, then bars of 4, 5 and 3 beats
        counted = self.analyzer.count_beats([i in down for i in range(14)], 4)
        self.assertEqual([b for _, b in counted], [3, 4, 1, 2, 3, 4, 1, 2, 3, 4, 5, 1, 2, 3])
        self.assertEqual([b for b, _ in counted], [1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4])
        long_pickup = self.analyzer.count_beats([False] * 6 + [True], 4)
        self.assertEqual(long_pickup, [(1, 1), (1, 1), (1, 1), (1, 2), (1, 3), (1, 4), (2, 1)])

    def test_bars_of_a_two_hour_mix_are_counted_at_once(self):
        self.analyze_without_beat_this()
        beats = [round(i * 60 / 128, 2) for i in range(15360)]
        start = time.process_time()
        self.assertEqual(self.analyzer.meter_from_beats(beats, beats[::4]), (4, 100))
        self.assertEqual(self.analyzer.nearest_beats(beats, beats[::4]), set(range(0, 15360, 4)))
        self.assertLess(time.process_time() - start, 0.5)

    def test_nearest_beat_of_a_downbeat(self):
        self.analyze_without_beat_this()
        near = self.analyzer.nearest_beats
        self.assertEqual(near([1.0, 1.5, 2.0], [0.95, 1.6, 2.1]), {0, 1, 2})
        self.assertEqual(near([1.0, 1.125], [1.0625]), {0})                # in the middle: the earlier one
        self.assertEqual(near([1.0, 2.0], [0.87, 1.5, 2.13]), set())     # further than 0.12 s: no beat there
        self.assertEqual((near([], [1.0]), near([1.0], [1.0])), (set(), {0}))

    # --- second run on the same file: only the smoothing is computed again ----------------------------

    def test_second_run_on_same_file_skips_the_model(self):
        calls = {}
        first = self.analyze_with_fake(calls=calls, extra_downbeat_at=1.5, extra_logit=4.0)
        loose = self.analyzer.analyze_audio_file(self.wav, "click.wav", protect=1.0)
        self.assertEqual(self.analyzer.PROTECT_CONF, 0.95)                    # default: "Glätten" 90 %
        again = self.analyzer.analyze_audio_file(self.wav, "click.wav")
        self.assertEqual(calls["frames"], 1)                                  # beat_this ran once
        self.assertEqual(first["barSmoothing"]["protect"], 0.95)
        self.assertEqual(loose["barSmoothing"]["protect"], 1.0)
        self.assertNotEqual([b["isDownbeat"] for b in loose["beats"]], [b["isDownbeat"] for b in first["beats"]])
        self.assertEqual(again["beats"], first["beats"])                      # same value, same result

    def test_other_file_content_runs_the_model_again(self):
        calls = {}
        self.analyze_with_fake(calls=calls)
        write_click_track(self.wav, bpm=100)                                  # same name, other content
        self.analyzer.analyze_audio_file(self.wav, "click.wav")
        self.assertEqual(calls["frames"], 2)

    def test_failed_model_run_is_not_cached(self):
        calls = {}
        first = self.analyze_with_fake(calls=calls, frames_raise=RuntimeError("boom"))
        self.assertEqual(first["engineInfo"]["id"], "librosa")
        calls["stop_raising"] = True
        second = self.analyzer.analyze_audio_file(self.wav, "click.wav")
        self.assertEqual(second["engineInfo"]["id"], "beat_this")
        self.assertEqual(calls["frames"], 2)

    def test_cache_replaced_during_a_run_is_not_mixed(self):
        # two requests at once (ThreadingHTTPServer): another file's analysis finishes in the middle of this run
        calls = {}
        first = self.analyze_with_fake(calls=calls)
        analyzer = self.analyzer
        other = os.path.join(self.tmp, "other.wav")
        write_click_track(other, bpm=100)
        original = analyzer.engine_info
        state = {"done": False}

        def other_request_finishes(*a, **k):
            if not state["done"]:
                state["done"] = True
                real_run = analyzer.run_beat_this

                def other_beats(predictor, y, sr):                 # the other song has other beats
                    beats, downs, bp, dp = real_run(predictor, y, sr)
                    return [b + 0.1 for b in beats], [d + 0.1 for d in downs], bp, dp
                analyzer.run_beat_this = other_beats
                try:
                    analyzer.analyze_audio_file(other, "other.wav")
                finally:
                    analyzer.run_beat_this = real_run
            return original(*a, **k)
        analyzer.engine_info = other_request_finishes
        try:
            result = analyzer.analyze_audio_file(self.wav, "click.wav")
        finally:
            analyzer.engine_info = original
        self.assertTrue(state["done"])
        self.assertEqual(result["beats"], first["beats"])        # this file's cached data, not the other one's
        self.assertEqual(result["metadata"]["duration"], first["metadata"]["duration"])

    def test_librosa_is_not_smoothed(self):
        self.assertEqual(self.analyze_without_beat_this()["barSmoothing"],
                         {"applied": False, "meter": 4, "changedBeats": 0, "reanchors": 0, "protect": 0.95})

    # --- engineInfo --------------------------------------------------------------------------------

    def test_engine_info_without_beat_this(self):
        result = self.analyze_without_beat_this()
        self.assertEqual(result["engineInfo"],
                         {"id": "librosa", "device": None, "gpu": None, "fallbackReason": "not_installed",
                          "model": {"name": "librosa", "license": "ISC", "commercial": True}})
        self.assertEqual(self.analyzer.engine_status()["fallbackReason"], "not_installed")

    def test_engine_info_beat_this_on_cpu(self):
        result = self.analyze_with_fake()      # torch-Stub: cuda.is_available() -> False
        self.assertEqual(result["engineInfo"], {"id": "beat_this", "device": "cpu", "gpu": None, "fallbackReason": None,
                                                "model": {"name": "beat_this", "license": "MIT", "commercial": True}})
        self.assertEqual(result["engine"], "CPJKU beat_this Transformer")

    def test_model_load_failed(self):
        result = self.analyze_with_fake(init_raises=RuntimeError("kein Modell"))
        self.assertEqual(result["engineInfo"]["fallbackReason"], "model_load_failed")
        self.assertEqual(result["engineInfo"]["id"], "librosa")
        self.assertEqual(self.analyzer.engine_status()["fallbackReason"], "model_load_failed")

    def test_inference_failed(self):
        result = self.analyze_with_fake(frames_raise=RuntimeError("CUDA out of memory"))
        self.assertEqual(result["engineInfo"]["fallbackReason"], "inference_failed")
        self.assertEqual(result["engine"], "Librosa MIR (Fallback)")

    def test_marker_json_carries_engine(self):
        result = self.analyze_with_fake()
        self.assertEqual(self.analyzer.resolve_marker_data(result)["engine"], result["engineInfo"])
        self.assertEqual(self.analyzer.resolve_marker_data(result)["engine"]["model"]["license"], "MIT")
        del result["engineInfo"]
        self.assertNotIn("engine", self.analyzer.resolve_marker_data(result))

    # --- md_beat_this (Non-Commercial) -------------------------------------------------------------

    def test_md_beat_this_model_selection(self):
        calls = {}
        beats = np.arange(0.5, 12.0, 0.5)

        class FakeMdAudio2Beats:
            def __init__(self, checkpoint_path="run1", device="cpu"):
                calls["init"] = dict(checkpoint_path=checkpoint_path, device=device)

            def __call__(self, signal, sr):
                calls["calls"] = calls.get("calls", 0) + 1
                calls["sr"] = sr
                return beats, beats[::4]

        fake_md = types.ModuleType("md_beat_this.inference")
        fake_md.Audio2Beats = FakeMdAudio2Beats
        pkg = types.ModuleType("md_beat_this")
        pkg.inference = fake_md
        sys.modules["md_beat_this"] = pkg
        sys.modules["md_beat_this.inference"] = fake_md
        sys.modules["beat_this"] = None

        torch_stub_needed = "torch" not in sys.modules
        if torch_stub_needed:
            torch_stub = types.ModuleType("torch")
            torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
            sys.modules["torch"] = torch_stub
        try:
            sys.modules.pop("analyzer", None)
            analyzer = importlib.import_module("analyzer")
            self.assertTrue(analyzer.MD_BEAT_THIS_AVAILABLE)
            self.assertEqual(analyzer.engine_status("md_beat_this")["id"], "md_beat_this")

            result = analyzer.analyze_audio_file(self.wav, "click.wav", model="md_beat_this")
            self.assertEqual(result["engine"], "Masked Diffusion md_beat_this (Non-Commercial)")
            self.assertEqual(result["engineInfo"]["id"], "md_beat_this")
            self.assertEqual(result["selectedModel"], "md_beat_this")
            self.assertEqual(calls["init"]["checkpoint_path"], "run1")
            self.assertEqual(result["totalBeats"], 23)
            self.assertEqual(result["timeSignature"]["barShare"], 100)
            self.assertEqual(result["license"], "CC BY-NC 4.0")
            self.assertIn("fosfrancesco/md_beat_this", result["attribution"])
            marker_json = analyzer.resolve_marker_data(result)
            self.assertEqual(marker_json["license"], "CC BY-NC 4.0")
            self.assertIn("CC BY-NC 4.0", marker_json["attribution"])
        finally:
            if torch_stub_needed:
                sys.modules.pop("torch", None)

    def test_md_beat_this_fallback_when_not_installed(self):
        sys.modules["beat_this"] = None
        sys.modules["md_beat_this"] = None
        sys.modules.pop("analyzer", None)
        analyzer = importlib.import_module("analyzer")
        self.assertFalse(analyzer.MD_BEAT_THIS_AVAILABLE)
        self.assertEqual(analyzer.engine_status("md_beat_this")["fallbackReason"], "not_installed")

        result = analyzer.analyze_audio_file(self.wav, "click.wav", model="md_beat_this")
        self.assertEqual(result["engineInfo"]["id"], "librosa")
        self.assertEqual(result["engineInfo"]["fallbackReason"], "not_installed")
        self.assertEqual(result["selectedModel"], "md_beat_this")

    def test_cache_separates_beat_this_and_md_beat_this(self):
        calls = {}
        md_beats = np.arange(0.6, 12.0, 0.5)

        class FakeMdAudio2Beats:
            def __init__(self, checkpoint_path="run1", device="cpu"):
                pass

            def __call__(self, signal, sr):
                calls["md"] = calls.get("md", 0) + 1
                return md_beats, md_beats[::4]

        fake_md = types.ModuleType("md_beat_this.inference")
        fake_md.Audio2Beats = FakeMdAudio2Beats
        pkg = types.ModuleType("md_beat_this")
        pkg.inference = fake_md
        sys.modules["md_beat_this"] = pkg
        sys.modules["md_beat_this.inference"] = fake_md

        first = self.analyze_with_fake(calls=calls)
        # md_beat_this imports torch for the device choice; CI has no torch (Gemini's environment had it)
        torch_stub_needed = "torch" not in sys.modules
        if torch_stub_needed:
            torch_stub = types.ModuleType("torch")
            torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
            sys.modules["torch"] = torch_stub
        try:
            second = self.analyzer.analyze_audio_file(self.wav, "click.wav", model="md_beat_this")
        finally:
            if torch_stub_needed:
                sys.modules.pop("torch", None)
        self.assertEqual(first["selectedModel"], "beat_this")
        self.assertEqual(second["selectedModel"], "md_beat_this")
        self.assertEqual(calls["md"], 1)
        self.assertNotEqual(first["beats"][0]["time"], second["beats"][0]["time"])


if __name__ == "__main__":
    unittest.main()


def raster(bpm, count, start=0.503):
    """Beats of a steady song as the models give them: on a 20 ms raster."""
    return [round(round((start + k * 60 / bpm) * 50) / 50, 2) for k in range(count)]


def after(*gaps, start=0.5):
    """Beat times from the gaps between them."""
    times = [start]
    for g in gaps:
        times.append(round(times[-1] + g, 3))
    return times


class TestTempo(unittest.TestCase):
    """Tempo of the song and of each beat (test 0.6.0, "Teoman – Ağır Kapı": tile 131, curve Ø 152, histogram 115)."""

    def setUp(self):
        self.analyzer = importlib.import_module("analyzer")

    def test_steady_song_shows_its_tempo(self):
        self.assertEqual(self.analyzer.tempo_stats(raster(128, 100)), {
            "globalBpm": 128.0, "averageBpm": 128.0, "medianBpm": 128.0, "minBpm": 127.7, "maxBpm": 128.6, "tempoStability": 100})

    def test_every_tempo_within_a_tenth(self):
        for bpm in range(70, 181):
            self.assertAlmostEqual(self.analyzer.tempo_stats(raster(bpm, 300))["globalBpm"], bpm, delta=0.11)

    def test_double_counted_parts_do_not_move_the_main_tempo(self):
        beats = after(*[0.52] * 60, *[0.26] * 40)
        self.assertEqual(self.analyzer.tempo_stats(beats)["globalBpm"], 115.4)
        bpms = self.analyzer.local_bpms(beats)
        self.assertEqual((bpms[0], bpms[60], bpms[61], bpms[100]), (115.4, 115.4, 230.8, 230.8))

    def test_half_the_song_counted_double(self):
        self.assertEqual(self.analyzer.tempo_stats(after(*[0.26] * 50, *[0.52] * 50))["globalBpm"], 115.4)

    def test_break_and_too_few_beats(self):
        self.assertEqual(self.analyzer.local_bpms(after(*[0.5] * 10, 4.0, *[0.5] * 10)), [120.0] * 22)
        self.assertEqual(self.analyzer.local_bpms([1.0]), [120.0])
        for beats in ([], [0, 3, 7]):   # nothing, or only breaks
            stats = self.analyzer.tempo_stats(beats)
            self.assertEqual((stats["globalBpm"], stats["tempoStability"]), (120.0, 100))

    def test_rounds_like_the_web_app(self):
        self.assertEqual(self.analyzer.tempo_stats([0, 0.384])["globalBpm"], 156.3)   # 156.25; round() gives 156.2

    def test_marker_json_has_the_smoothed_tempo_of_each_beat(self):
        beats, prob = raster(128, 40), np.full(1000, 0.5)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(self.analyzer, "get_predictor", return_value=object()), \
                mock.patch.object(self.analyzer, "run_beat_this", return_value=(beats, beats[::4], prob, prob)):
            wav = os.path.join(tmp, "click.wav")
            write_click_track(wav)
            data = self.analyzer.resolve_marker_data(self.analyzer.analyze_audio_file(wav, "click.wav"))
        self.assertEqual(data["globalBpm"], 128.0)
        for m in data["markers"]:
            self.assertTrue(127.5 <= m["bpm"] <= 128.7, m)


class TestCloseBeats(unittest.TestCase):
    """beat_this sometimes reports one beat twice, 80 to 140 ms apart."""

    def setUp(self):
        self.analyzer = importlib.import_module("analyzer")

    def merge(self, beats, downbeats, probs):
        prob = None
        if probs is not None:
            prob = np.zeros(200)
            for t, p in zip(beats, probs):
                prob[round(t * 50)] = p
        return self.analyzer.merge_close_beats(beats, downbeats, prob)

    def test_the_more_probable_beat_stays(self):
        self.assertEqual(self.merge([.24, .84, .92, 1.60], [.24], [.98, .757, .93, .97]), ([.24, .92, 1.60], [.24]))

    def test_a_downbeat_wins_over_probability(self):
        self.assertEqual(self.merge([.24, .84, .92, 1.60], [.84], [.98, .757, .93, .97]), ([.24, .84, 1.60], [.84]))

    def test_three_in_a_row_are_one_beat(self):
        self.assertEqual(self.merge([.36, .60, .74, .82, 1.08], [.60, .82], [.8, .721, .715, .697, .8]),
                         ([.36, .60, 1.08], [.60]))

    def test_fast_beats_stay(self):
        self.assertEqual(self.merge([0, .16, .32, .48], [0], [.9] * 4), ([0, .16, .32, .48], [0]))

    def test_without_probabilities_the_first_stays(self):
        self.assertEqual(self.merge([.5, .58, 1.0], [1.0], None), ([.5, 1.0], [1.0]))


class TestGenerator(unittest.TestCase):
    def test_marker_json_names_beatanalyzer_and_version(self):
        from analyzer import resolve_marker_data
        result = {"metadata": {"fileName": "a.mp3", "duration": 1.0}, "globalBpm": 120.0,
                  "timeSignature": {"name": "4/4"}, "beats": []}
        gen = resolve_marker_data(result)["generator"]
        self.assertEqual(gen["name"], "BeatAnalyzer")
        self.assertEqual(gen["version"], open(os.path.join(os.path.dirname(BACKEND_DIR), "VERSION")).read().strip())
