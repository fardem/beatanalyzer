"""
Tests for resolve/BeatAnalyzer_Markers.lua against a small fake of the DaVinci Resolve API.
Needs the package "lupa" (pip install lupa); without it the tests are skipped.
They do not replace a test in Resolve.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

try:
    from lupa import luajit21
except ImportError:  # pragma: no cover
    luajit21 = None

from analyzer import resolve_marker_data  # noqa: E402
import i18n  # noqa: E402
import resolve_plugin  # noqa: E402

SCRIPT = (ROOT / "resolve" / "BeatAnalyzer_Markers.lua").read_text(encoding="utf-8")

# Fake Resolve: media pool with clips; AddMarker refuses a second marker on the same frame (as Resolve does).
MOCK = r"""
local function clip(name, file, fps, frames)
  local c = { name = name, file = file, fps = fps, frames = frames, markers = {} }
  function c:GetName() return self.name end
  function c:GetClipProperty(key)
    if key == "File Name" then return self.file end
    if key == "FPS" then return self.fps end
    if key == "Frames" then return self.frames end
    if key == "Duration" then return self.duration or "" end
    if key == "File Path" then return self.filepath or "" end
    return ""
  end
  function c:AddMarker(frame, color, name, note, duration, custom)
    if self.markers[frame] then return false end
    self.markers[frame] = { color = color, name = name, note = note, duration = duration, custom = custom }
    return true
  end
  function c:GetMarkers()
    local out = {}
    for f, m in pairs(self.markers) do
      out[f] = { color = m.color, name = m.name, note = m.note, duration = m.duration, customData = m.custom }
    end
    return out
  end
  function c:DeleteMarkerByCustomData(custom)
    for f, m in pairs(self.markers) do
      if m.custom == custom then self.markers[f] = nil; return true end
    end
    return false
  end
  return c
end
local function folder(name, clips)
  local f = { name = name, clips = clips or {}, subs = {} }
  function f:GetName() return self.name end
  function f:GetClipList() local out = {} for i, c in ipairs(self.clips) do out[i] = c end return out end
  function f:GetSubFolderList() local out = {} for i, s in ipairs(self.subs) do out[i] = s end return out end
  return f
end
MOCK = { clip = clip, selected = {}, imported = {}, texts = {} }
local song = clip("Song", "Müller Song.wav", "25", "500")
local other = clip("Other", "other.wav", "25", "500")
MOCK.song, MOCK.other = song, other
local sub = folder("Songs", { song })
local root = folder("Master", { other })
root.subs[1] = sub
MOCK.root = root
local current = root
local pool = {
  GetRootFolder = function() return root end,
  GetSelectedClips = function() return MOCK.selected end,
  GetCurrentFolder = function() return current end,
  SetCurrentFolder = function(_, f) current = f return true end,
  AddSubFolder = function(_, parent, name)
    local f = folder(name)
    parent.subs[#parent.subs + 1] = f
    return f
  end,
  ImportMedia = function(_, paths)
    local out = {}
    for _, p in ipairs(paths) do
      local name = p:match("([^/\\]+)$")
      if MOCK.fail_import then return {} end
      local c = clip(name, name, "25", "500")
      c.path = p
      c.text = PY_READ(p)        -- Resolve keeps the subtitles; the file may be deleted afterwards
      MOCK.texts[name] = c.text
      current.clips[#current.clips + 1] = c
      MOCK.imported[#MOCK.imported + 1] = p
      out[#out + 1] = c
    end
    return out
  end,
  DeleteClips = function(_, list)
    for _, c in ipairs(list) do
      if MOCK.fail_delete and MOCK.fail_delete[c.name] then return false end
      if MOCK.refuse_in_use and MOCK.timeline then          -- Resolve may refuse clips used in a timeline
        for _, t in ipairs(MOCK.timeline.subs) do
          for _, it in ipairs(t.items) do if it.clip == c then return false end end
        end
      end
    end
    local gone = {}
    for _, c in ipairs(list) do gone[c] = true end
    local function purge(f)
      local keep = {}
      for _, c in ipairs(f.clips) do if not gone[c] then keep[#keep + 1] = c end end
      f.clips = keep
      for _, s in ipairs(f.subs) do purge(s) end
    end
    purge(root)
    return true
  end,
}
MOCK.pool = pool
local function media_id(c) return "MID-" .. tostring(c.name) end
song.GetMediaId = function(self) return media_id(self) end
other.GetMediaId = function(self) return media_id(self) end

-- Timeline as measured in Resolve Studio 21.1.2 (WhisperX Workbench, probe_subtitles.lua):
-- AppendToTimeline puts an SRT only on the active subtitle track; on an empty track the SRT times count
-- from the timeline start; AddTrack("subtitle") creates an inactive track.
local function timeline_item(clip, start, left, duration)
  local it = { clip = clip, start = start, left = left, duration = duration }
  function it:GetMediaPoolItem() return self.clip end
  function it:GetStart() return self.start end
  function it:GetLeftOffset() return self.left end
  function it:GetDuration() return self.duration end
  it.markers = {}                                 -- markers on the timeline clip, frames from the clip's start
  local proto = MOCK.clip(nil, nil, nil, nil)
  it.AddMarker = proto.AddMarker
  it.GetMarkers = proto.GetMarkers
  it.DeleteMarkerByCustomData = proto.DeleteMarkerByCustomData
  return it
end
MOCK.timeline_item = timeline_item
local function new_timeline(fps, start_frame)
  local tl = { fps = fps, start = start_frame, audio = { {} }, video = {}, subs = {} }
  function tl:GetName() return "Timeline 1" end
  function tl:GetSetting(k) if k == "timelineFrameRate" then return tostring(self.fps) end end
  function tl:GetStartFrame() return self.start end
  function tl:GetTrackCount(kind)
    if kind == "audio" then return #self.audio elseif kind == "video" then return #self.video end
    return #self.subs
  end
  function tl:GetItemListInTrack(kind, i)
    local list
    if kind == "audio" then list = self.audio[i]
    elseif kind == "video" then list = self.video[i]
    else list = self.subs[i] and self.subs[i].items end
    local out = {} for k, v in ipairs(list or {}) do out[k] = v end return out
  end
  function tl:AddTrack(kind)
    if kind ~= "subtitle" or MOCK.fail_add_track then return false end
    self.subs[#self.subs + 1] = { name = "Subtitle " .. (#self.subs + 1), enabled = false, items = {} }
    return true
  end
  function tl:DeleteTrack(kind, i)
    if kind ~= "subtitle" or not self.subs[i] then return false end
    table.remove(self.subs, i) return true
  end
  function tl:SetTrackEnable(kind, i, on) if self.subs[i] then self.subs[i].enabled = on end return true end
  function tl:GetIsTrackEnabled(kind, i) return self.subs[i] and self.subs[i].enabled or false end
  function tl:GetTrackName(kind, i) return self.subs[i] and self.subs[i].name end
  function tl:SetTrackName(kind, i, name) self.subs[i].name = name return true end
  return tl
end
MOCK.new_timeline = new_timeline
pool.AppendToTimeline = function(_, items)
  local tl = MOCK.timeline
  local active
  for _, t in ipairs(tl.subs) do if t.enabled then active = t end end
  if not active then return {} end
  local out = {}
  for _, c in ipairs(items) do
    local text = c.text           -- read at import; Lua io.open fails on non-ASCII paths on Windows
    local base = tl.start
    for _, it in ipairs(active.items) do base = math.max(base, it.last) end
    for h, m, sec, ms in text:gmatch("(%d+):(%d+):(%d+),(%d+) %-%->") do
      local t = h * 3600 + m * 60 + sec + ms / 1000
      local st = base + math.floor(t * tl.fps + 0.5)
      local it = { GetStart = function() return st end, last = st, clip = c }
      active.items[#active.items + 1] = it
      out[#out + 1] = it
    end
  end
  return out
end
local project = {
  GetMediaPool = function() return pool end,
  GetSetting = function(_, k) if k == "timelineFrameRate" then return "25" end end,
  GetCurrentTimeline = function() return MOCK.timeline end,
  SetCurrentTimeline = function(_, tl) MOCK.timeline = tl return true end,
}
resolve = { GetProjectManager = function() return { GetCurrentProject = function() return project end } end }
BEATTHIS_NO_RUN = true
"""


def sample_result(n_beats=8, interval=0.5):
    beats = []
    for i in range(n_beats):
        beats.append({
            "id": i + 1, "time": round(0.5 + i * interval, 3), "beatInBar": i % 4 + 1, "barIndex": i // 4 + 1,
            "isDownbeat": i % 4 == 0, "confidence": 0.9, "instantBpm": 120.0, "deltaMs": 500,
        })
    return {
        "metadata": {"fileName": "Müller Song.wav", "duration": 20.0},
        "beats": beats, "globalBpm": 120.0, "timeSignature": {"name": "4/4 (Standard)"},
    }


@unittest.skipIf(luajit21 is None, "lupa not installed")
class ResolveScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.load_lang("en")

    def load_script(self, script):
        self.lua = luajit21.LuaRuntime(unpack_returned_tuples=True)
        self.out = []
        self.lua.globals().print = lambda *a: self.out.append(" ".join(str(x) for x in a))
        self.lua.globals().PY_READ = lambda p: Path(p).read_text(encoding="utf-8")
        self.lua.execute(MOCK)
        self.M = self.lua.execute(script)
        self.mock = self.lua.globals().MOCK

    def load_lang(self, code, home="tmp"):
        """The script as the installer writes it for this language (texts of all languages); BeatAnalyzer
        folder = the temporary folder of the test unless home is given."""
        home = self.tmp if home == "tmp" else home
        block = resolve_plugin.render_config(home, None, code, {c: i18n.texts(c) for c in i18n.LANGUAGES})
        self.load_script(resolve_plugin.apply_config(SCRIPT, block))

    def run_apply(self, json_overrides=None, colors=None):
        data = resolve_marker_data(sample_result())
        data.update(json_overrides or {})
        opts = self.lua.table_from({"colors": self.lua.table_from(colors)}) if colors else None
        ok, msg = self.M.apply(self.write_json(data), opts)
        self.assertTrue(ok, msg)
        return msg

    def srt_text(self, name="Müller Song.srt"):
        """Text of the SRT as Resolve imported it (the file itself is deleted after the import)."""
        return self.mock.texts[name]

    def srt_cues(self):
        return self.srt_text().strip().split("\n\n")

    def work_dirs(self):
        d = self.tmp / "resolve_temp"
        return [x for x in d.iterdir() if x.is_dir()] if d.exists() else []

    def intro_cue(self):
        return self.srt_cues()[0].split("\n")[2:]

    def first_beat_cue(self):
        return self.srt_cues()[1].split("\n")[2:]

    def write_json(self, data, name="Müller Song_resolve_markers.json"):
        path = self.tmp / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def markers(self, clip):
        return {int(f): dict(m) for f, m in clip.markers.items()}

    def test_markers_by_file_name_with_colors_and_frames(self):
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        marks = self.markers(self.mock.song)
        self.assertEqual(sorted(marks), [13, 25, 38, 50, 63, 75, 88, 100])  # t * 25, .5 rounded up
        self.assertEqual(marks[13]["color"], "Red")
        self.assertEqual(marks[13]["name"], "Bar 1")
        self.assertEqual(marks[25]["color"], "Cyan")
        self.assertEqual(marks[25]["name"], "1.2")
        self.assertEqual(marks[25]["custom"], "beatthis")
        self.assertEqual(len(self.markers(self.mock.other)), 0)

    def test_selected_clip_wins_and_note_about_other_file(self):
        self.mock.selected = self.lua.table_from([self.mock.other])
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        self.assertEqual(len(self.markers(self.mock.other)), 8)
        self.assertEqual(len(self.markers(self.mock.song)), 0)
        self.assertIn("is not 'Müller Song.wav'", msg)

    def test_ignored_selection_entries_are_logged_once(self):
        # seen in the Resolve console: the same line every second while the window is open
        self.mock.selected = self.lua.table_from([self.lua.eval("{}"), self.mock.song])
        for _ in range(5):
            self.M.selected_clips(self.mock.pool)
        self.assertEqual(len([line for line in self.out if "ignored entries" in line]), 1, self.out)

    def test_selection_entries_that_are_not_clips_are_ignored(self):
        # Resolve Studio 21.2: GetSelectedClips() returned the clip plus an entry without clip methods
        not_a_clip = self.lua.eval("{}")
        self.mock.selected = self.lua.table_from([not_a_clip, self.mock.song, 42])
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        self.assertEqual(len(self.markers(self.mock.song)), 8)
        self.assertIn("8 markers on 1 clip(s): Song", msg)
        self.assertNotIn("skipped", msg)
        self.assertNotIn("is not", msg)
        self.assertFalse([line for line in self.out if "API not available" in line], self.out)

    def bin_clips(self, name="BeatAnalyzer"):
        for f in self.mock.root.subs.values():
            if f.name == name:
                return [c.name for c in f.clips.values()]
        return None

    def test_subtitles_are_written_and_imported_with_song_name(self):
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result(n_beats=5))))
        self.assertTrue(ok, msg)
        srt = self.srt_text()
        cues = srt.strip().split("\n\n")
        self.assertEqual(len(cues), 6)  # intro 0 s -> first beat, then one per beat
        self.assertEqual(cues[0].split("\n")[:2], ["1", "00:00:00,000 --> 00:00:00,500"])
        self.assertEqual(cues[1].split("\n"), ["2", "00:00:00,500 --> 00:00:01,000", "Downbeat (1)",
                                               "Bar 1 – Beat 1", "00:00.500 – 120.0 BPM", "Confidence 90%"])
        self.assertEqual(cues[2].split("\n")[2:4], ["Beat 2", "Bar 1 – Beat 2"])
        self.assertEqual(cues[5].split("\n")[1], "00:00:02,500 --> 00:00:03,000")  # last: + previous interval
        self.assertEqual(self.bin_clips(), ["Müller Song.srt"])
        self.assertIn("Subtitles: Müller Song.srt in media pool bin 'BeatAnalyzer'", msg)
        self.assertFalse((self.tmp / "Müller Song.srt").exists())      # no longer next to the JSON
        self.assertEqual(self.work_dirs(), [])                          # working folder removed
        self.assertTrue(self.lua.eval("MOCK.pool:GetCurrentFolder() == MOCK.root"))

    def test_english_intro(self):
        self.run_apply()
        self.assertEqual(self.intro_cue(), ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120.0 BPM – 4/4"])

    def test_mp3_markers_and_subtitles_move_by_the_resolve_offset(self):
        # test 0.2.2: Resolve plays an MP3 about 51 ms later than it was analysed
        self.load_lang("de")
        self.lua.execute("MOCK.song.file = 'Müller Song.mp3'")
        msg = self.run_apply(json_overrides={"fileName": "Müller Song.mp3", "resolveOffset": 0.05118})
        marks = self.markers(self.mock.song)
        self.assertIn(14, marks)                         # 0.5 s + 51 ms at 25 fps (13 without the offset)
        self.assertNotIn(13, marks)
        self.assertEqual(self.srt_cues()[1].split("\n")[1].split(" --> ")[0], "00:00:00,551")
        self.assertIn("Marker um 51 ms nach hinten gesetzt", msg)

    def test_offset_is_not_used_for_a_wav_clip(self):
        msg = self.run_apply(json_overrides={"resolveOffset": 0.05118})   # clip "Müller Song.wav"
        self.assertIn(13, self.markers(self.mock.song))
        self.assertNotIn("MP3", msg)

    def test_german_output(self):
        self.load_lang("de")
        self.run_apply()
        marks = self.markers(self.mock.song)
        self.assertEqual(marks[13]["name"], "Takt 1")
        self.assertEqual(marks[13]["note"], f"BeatAnalyzer {self.M.VERSION} | Takt 1 – Beat 1 | 0,500 s | 120,0 BPM | Confidence 90 %")   # first marker names the program
        self.assertEqual(marks[25]["name"], "1.2")
        self.assertEqual(self.first_beat_cue(), ["Downbeat (1)", "Takt 1 – Beat 1", "00:00.500 – 120,0 BPM",
                                                 "Confidence 90 %"])

    def test_turkish_output_with_old_json(self):
        self.load_lang("tr")
        self.run_apply(json_overrides={"timeSignature": "4/4 (Standard)"})   # format of 0.0.5
        self.assertEqual(self.markers(self.mock.song)[13]["name"], "Ölçü 1")
        self.assertEqual(self.intro_cue(), ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120,0 BPM – 4/4'lük"])
        self.assertEqual(self.first_beat_cue()[3], "Confidence %90")

    def test_german_messages(self):
        self.load_lang("de")
        msg = self.run_apply()
        self.assertTrue(msg.startswith("8 Marker auf 1 Clip(s): Song"), msg)
        self.mock.selected = self.lua.table_from([self.mock.other])
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertIn("Hinweis: Der ausgewählte Clip ist nicht „Müller Song.wav“ aus der JSON.", msg)
        data = resolve_marker_data(sample_result())
        del data["format"]
        ok, msg = self.M.apply(self.write_json(data))
        self.assertFalse(ok)
        self.assertTrue(msg.startswith("Unbekanntes Format"), msg)

    def test_meter_suffixes(self):
        self.load_lang("tr")
        for text, expected in [("6/8", "6/8'lik"), ("9/16", "9/16'lık"), ("2/2", "2/2'lik"), ("3/4", "3/4'lük"),
                               ("5/32", "5/32"), ("abc", "abc")]:
            self.assertEqual(self.M.fmt_meter(text), expected)

    def test_failed_import_keeps_the_file(self):
        self.mock.fail_import = True
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertIn("by hand", msg)
        kept = list(self.tmp.glob("resolve_temp/*/Müller Song.srt"))
        self.assertEqual(len(kept), 1)
        self.assertIn(str(kept[0]), msg)

    def test_colors_per_beat(self):
        self.run_apply(colors={"downbeat": "Green", "beat2": "Yellow", "beat3": "none", "beat4": "Pink", "other": "Cyan"})
        marks = self.markers(self.mock.song)
        self.assertEqual([marks[f]["color"] for f in sorted(marks)], ["Green", "Yellow", "Pink", "Green", "Yellow", "Pink"])
        self.assertEqual(len(self.srt_cues()), 9)          # subtitles keep all 8 beats (+ intro)

    def test_meters_with_more_than_four_beats(self):
        m = lambda typ, beat: self.lua.table_from({"type": typ, "beat": beat})
        tc = self.lua.table_from({"downbeat": "Red", "beat2": "Blue", "beat3": "Green", "beat4": "Yellow", "other": "Sand"})
        self.assertEqual([self.M.marker_color(m("beat", b), tc) for b in (2, 3, 4, 5, 6, 7)],
                         ["Blue", "Green", "Yellow", "Sand", "Sand", "Sand"])
        self.assertEqual(self.M.marker_color(m("downbeat", 1), tc), "Red")

    def test_unknown_color_falls_back_to_default(self):
        tc = self.lua.table_from({"downbeat": "Purpur", "beat2": "Cyan", "beat3": "Cyan", "beat4": "Cyan", "other": "Cyan"})
        self.assertEqual(self.M.marker_color(self.lua.table_from({"type": "downbeat", "beat": 1}), tc), "Red")
        self.assertEqual(self.M.marker_color(self.lua.table_from({"type": "beat", "beat": 2}), None), "Cyan")

    def test_cue_and_section_colours_adjustable(self):
        # test 0.6.0 N7/25: own colours in the window ("Adjust marker colours"); "no marker" = normal beat colour
        cue = self.lua.table_from({"type": "beat", "bar": 12, "beat": 3, "cue": 1})
        sec = self.lua.table_from({"type": "downbeat", "bar": 33, "beat": 1, "section": "up", "sectionDelta": 5})
        tc = self.lua.table_from({"downbeat": "Red", "beat3": "Cyan", "cue": "Lemon", "section": "Sky"})
        self.assertEqual(self.M.marker_color(cue, tc), "Lemon")
        self.assertEqual(self.M.marker_color(sec, tc), "Sky")
        off = self.lua.table_from({"downbeat": "Red", "beat3": "Cyan", "cue": "none", "section": "none"})
        self.assertEqual(self.M.marker_color(cue, off), "Cyan")
        self.assertEqual(self.M.marker_color(sec, off), "Red")
        self.assertEqual(self.M.DEFAULT_COLORS.cue, "Yellow")
        self.assertEqual(self.M.DEFAULT_COLORS.section, "Purple")

    def test_generator_in_first_marker_note_and_subtitle_info(self):
        # test 0.6.0 b2: the JSON and Resolve name BeatAnalyzer and its version
        data = self.lua.table_from({"fileName": "a.wav", "globalBpm": 120, "timeSignature": "4/4",
                                    "generator": self.lua.table_from({"name": "BeatAnalyzer", "version": "9.8.7"})})
        m = self.lua.table_from({"type": "downbeat", "bar": 1, "beat": 1, "time": 0.5, "bpm": 120})
        self.assertTrue(self.M.marker_note(m, data).startswith("BeatAnalyzer 9.8.7 | "))
        self.assertFalse(self.M.marker_note(m).startswith("BeatAnalyzer"))
        self.assertTrue(self.M.info_lines(data).startswith("BeatAnalyzer 9.8.7\n"))
        old = self.lua.table_from({"fileName": "a.wav", "globalBpm": 120, "timeSignature": "4/4"})
        self.assertTrue(self.M.info_lines(old).startswith("BeatAnalyzer " + self.M.VERSION))   # older JSON

    def test_cue_and_section_markers(self):
        # cue marks (web app, key M) and section changes have own colours and names, also on a "no marker" beat
        tc = self.lua.table_from({"downbeat": "Red", "beat2": "none", "beat3": "none", "beat4": "none", "other": "none"})
        cue = self.lua.table_from({"type": "beat", "bar": 12, "beat": 3, "cue": 2})
        up = self.lua.table_from({"type": "downbeat", "bar": 33, "beat": 1, "section": "up", "sectionDelta": 6.4})
        down = self.lua.table_from({"type": "downbeat", "bar": 49, "beat": 1, "section": "down", "sectionDelta": -4.6})
        plain = self.lua.table_from({"type": "beat", "bar": 12, "beat": 3})
        self.assertEqual(self.M.marker_color(cue, tc), "Yellow")
        self.assertEqual(self.M.marker_color(up, tc), "Purple")
        self.assertIsNone(self.M.marker_color(plain, tc))
        self.assertEqual(self.M.marker_name(cue), "Cue 2 – 12.3")
        self.assertEqual(self.M.marker_name(up), "Section ▲ +6 dB – Bar 33")
        self.assertEqual(self.M.marker_name(down), "Section ▼ −5 dB – Bar 49")
        self.assertEqual(self.M.marker_name(plain), "12.3")
        lettered = self.lua.table_from({"type": "downbeat", "bar": 33, "beat": 1, "section": "up", "sectionDelta": 6.4,
                                        "sectionLabel": "B"})
        self.assertEqual(self.M.marker_name(lettered), "Section B ▲ +6 dB – Bar 33")
        change = self.lua.table_from({"type": "downbeat", "bar": 9, "beat": 1, "section": "change", "sectionLabel": "C"})
        self.assertEqual(self.M.marker_name(change), "Section C ◆ – Bar 9")

    def test_cue_and_section_on_the_same_beat_share_one_marker(self):
        # number 13: Resolve allows one marker per frame; the section change was lost under the cue mark
        data = resolve_marker_data(sample_result())
        data["markers"][4].update({"cue": 1, "section": "up", "sectionDelta": 6.4, "sectionLabel": "B"})
        m = self.lua.table_from(data["markers"][4])
        color = lambda **c: self.M.marker_color(m, self.lua.table_from({"downbeat": "Red", **c}))
        self.assertEqual(color(cue="Lemon", section="Sky"), "Lemon")          # the cue mark was set by hand: it wins
        self.assertEqual(color(cue="none", section="Sky"), "Sky")
        self.assertEqual(color(cue="none", section="none"), "Red")
        self.M.apply(self.write_json(data))
        marks = self.markers(self.mock.song)
        self.assertEqual((len(marks), marks[63]["name"], marks[63]["color"]),
                         (8, "Cue 1 · Section B ▲ +6 dB – Bar 2", "Yellow"))
        self.M.remove(self.lua.table_from([self.mock.song]), None)
        self.assertEqual(self.markers(self.mock.song), {})

    def test_only_downbeats_by_colors(self):
        msg = self.run_apply(colors={"downbeat": "Red", "beat2": "none", "beat3": "none", "beat4": "none", "other": "none"})
        self.assertEqual(sorted(self.markers(self.mock.song)), [13, 63])
        self.assertNotIn("skipped", msg)

    def test_color_list(self):
        self.assertEqual(list(self.M.MARKER_COLORS.values()),
                         ["Blue", "Cyan", "Green", "Yellow", "Red", "Pink", "Purple", "Fuchsia", "Rose", "Lavender",
                          "Sky", "Mint", "Lemon", "Sand", "Cocoa", "Cream"])
        self.assertEqual(self.M.NO_MARKER, "none")

    def test_swatch_colours_as_in_resolve(self):
        # the colours of Resolve's own marker menu (screenshot of the user, test 0.6.1 F7)
        expected = {
            "Blue": "#007FE3", "Cyan": "#00CED0", "Green": "#00AD00", "Yellow": "#F09D00", "Red": "#E12401",
            "Pink": "#FF44C8", "Purple": "#9013FE", "Fuchsia": "#C02E6F", "Rose": "#FFA1B9", "Lavender": "#A193C8",
            "Sky": "#92E2FD", "Mint": "#72DB00", "Lemon": "#DCE95A", "Sand": "#C4915E", "Cocoa": "#6E5143",
            "Cream": "#F5EBE1",
        }
        swatches = {name: self.M.SWATCH_HEX[name] for name in self.M.MARKER_COLORS.values()}
        self.assertEqual(swatches, expected)
        self.assertEqual(len(set(swatches.values())), 16)

    def run_job(self, job):
        steps = 0
        while not job.step():
            steps += 1
            self.assertLess(steps, 1000)
        return steps

    def test_job_runs_in_chunks(self):
        data = resolve_marker_data(sample_result(n_beats=50, interval=0.2))   # 10 s, fits the 20 s clip
        job, err = self.M.start(self.write_json(data), None)
        self.assertIsNotNone(job, err)
        self.assertEqual((job.phase, job.total, job.marked), ("markers", 50, 0))
        self.assertFalse(job.step())
        self.assertEqual(job.marked, 20)
        self.assertFalse(job.step())
        self.assertEqual(job.marked, 40)
        self.run_job(job)
        self.assertEqual(job.phase, "done")
        self.assertTrue(job.ok)
        self.assertTrue(job.msg.startswith("50 markers on 1 clip(s): Song"), job.msg)
        self.assertEqual(len(self.markers(self.mock.song)), 50)
        self.assertEqual(job.srt_name, "Müller Song.srt")

    def test_old_markers_go_in_portions_before_the_new_ones(self):
        # number 11: a second run deleted 800 markers in one step, the window stood still
        path = self.write_json(resolve_marker_data(sample_result(n_beats=120, interval=0.15)))
        self.M.apply(path)
        self.mock.song.AddMarker(self.mock.song, 499, "Green", "by hand", "", 1, "")
        job, _ = self.M.start(path, None)
        self.assertEqual((job.phase, job.cleaner.total, job.total), ("clear", 120, 120))
        job.step()
        self.assertEqual((job.cleaner.deleted, job.marked, len(self.markers(self.mock.song))), (50, 0, 71))
        job.step()
        job.step()
        self.assertEqual((job.phase, sorted(self.markers(self.mock.song))), ("markers", [499]))   # by hand: stays
        self.run_job(job)
        self.assertEqual(len(self.markers(self.mock.song)), 121)

    def test_a_clip_that_refuses_the_deletion_does_not_block(self):
        self.run_apply()
        self.lua.execute("MOCK.song.DeleteMarkerByCustomData = function() return false end")
        self.assertEqual(self.M.remove(self.lua.table_from([self.mock.song]), None).markers, 0)

    def test_job_warns_when_something_is_missing(self):
        # number 12: the result box is green only when everything was done
        def run(setup):
            self.setUp()
            self.setup_timeline()
            self.lua.execute(setup)
            job, _ = self.M.start(self.write_json(resolve_marker_data(sample_result())), None)
            self.run_job(job)
            return bool(job.warn), job.msg
        append = "local add = MOCK.pool.AppendToTimeline MOCK.pool.AppendToTimeline = function(p, c) "
        self.assertFalse(run("")[0])
        self.assertFalse(run("MOCK.selected = { MOCK.other }")[0])          # known before OK, shown there as a warning
        for setup, text in (
                ("MOCK.song.AddMarker = function() return false end", "0 markers on 1 clip(s)"),
                ("MOCK.song:AddMarker(13, 'Green', 'by hand', '', 1, '')", "1 markers skipped"),
                ("MOCK.timeline.audio[1][1]:AddMarker(25, 'Green', 'by hand', '', 1, '')", "1 markers skipped"),
                ("MOCK.fail_import, MOCK.timeline = true, nil", "did not import"),
                ("MOCK.fail_add_track = true", "cannot add a subtitle track"),
                ("MOCK.pool.AppendToTimeline = function() return {} end", "placed no subtitles"),
                (append + "add(p, c) table.remove(MOCK.timeline.subs[1].items) end", "the SRT has"),
                (append + "MOCK.timeline.start = 90005 add(p, c) MOCK.timeline.start = 90000 end", "first subtitle"),
                ("local it = MOCK.timeline.audio[1][1] it.left, it.duration = 26, 5", "no beats in the part"),
                ("MOCK.fail_delete = { ['Müller Song (Timeline).srt'] = true }", "could not be removed")):
            warn, msg = run(setup)
            self.assertTrue(warn, setup)
            self.assertIn(text, msg)

    def test_removal_that_leaves_something_warns(self):
        for setup, warn in (("", False), ("MOCK.fail_delete = { ['Müller Song.srt'] = true }", True),
                            ("MOCK.song.DeleteMarkerByCustomData = function() return false end", True)):
            self.setUp()
            self.run_apply()
            self.lua.execute(setup)
            self.assertEqual(bool(self.M.remove(self.lua.table_from([self.mock.song]), None).warn), warn, setup)

    def test_job_warns_when_old_markers_stay(self):
        # shifted beats: the old markers do not block the new ones, both would stand next to each other in a green box
        self.run_apply()
        self.lua.execute("MOCK.song.DeleteMarkerByCustomData = function() return false end")
        shifted = sample_result()
        for beat in shifted["beats"]:
            beat["time"] += 0.24
        job, _ = self.M.start(self.write_json(resolve_marker_data(shifted)), None)
        self.run_job(job)
        self.assertEqual((job.skipped, len(self.markers(self.mock.song))), (0, 16))
        self.assertTrue(job.warn)
        self.assertIn("8 old BeatAnalyzer markers could not be removed", job.msg)

    def test_job_total_leaves_out_no_marker(self):
        colors = self.lua.table_from({"downbeat": "Red", "beat2": "none", "beat3": "none", "beat4": "none", "other": "none"})
        job, _ = self.M.start(self.write_json(resolve_marker_data(sample_result())), self.lua.table_from({"colors": colors}))
        self.assertEqual(job.total, 2)

    def test_start_error(self):
        data = resolve_marker_data(sample_result())
        data["fileName"] = "fehlt.wav"
        job, err = self.M.start(self.write_json(data), None)
        self.assertIsNone(job)
        self.assertIn("fehlt.wav", err)

    def test_timeline_is_fixed_at_start(self):
        tl = self.setup_timeline()
        job, _ = self.M.start(self.write_json(resolve_marker_data(sample_result())), None)
        self.assertEqual((job.timeline_name, job.track_name), ("Timeline 1", "BeatAnalyzer - Müller Song"))
        self.lua.execute("MOCK.timeline = MOCK.new_timeline(25, 0); MOCK.other_tl = MOCK.timeline")   # user switches
        self.run_job(job)
        self.assertEqual(len(self.sub_tracks(tl)), 1)                  # track in the timeline of the start
        # afterwards Resolve shows again the timeline that was open before the timeline step (user: ok)
        self.assertTrue(self.lua.eval("MOCK.timeline == MOCK.other_tl"))

    def test_no_timeline_when_switched_off(self):
        tl = self.setup_timeline()
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())), self.lua.table_from({"timeline": False}))
        self.assertTrue(ok, msg)
        self.assertEqual(self.sub_tracks(tl), [])
        self.assertNotIn("Timeline:", msg)

    def test_prepare_finds_clip_and_length(self):
        self.load_lang("de")
        info = self.M.prepare(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(info.ok, info.error)
        self.assertEqual(info.clip_text, "Song im Media Pool · 0:20")      # mock: 500 frames at 25 fps
        self.assertEqual(list(info.warnings.values()), [])
        self.assertEqual((info.file_name, info.song), ("Müller Song.wav", "Müller Song"))
        self.assertTrue(info.engine.startswith("Analyse-Programm: in der JSON nicht angegeben"))

    def test_prepare_warns_about_length(self):
        self.load_lang("de")
        data = resolve_marker_data(sample_result())
        data["duration"] = 19.4                                            # 0.6 s difference
        info = self.M.prepare(self.write_json(data))
        self.assertTrue(info.ok)
        self.assertEqual(list(info.warnings.values()),
                         ["Die Laufzeit des Clips (0:20) weicht von der analysierten Datei (0:19) ab."])
        data["duration"] = 19.6                                            # 0.4 s: no warning
        self.assertEqual(list(self.M.prepare(self.write_json(data)).warnings.values()), [])

    def test_prepare_warns_about_other_file(self):
        self.load_lang("de")
        self.mock.selected = self.lua.table_from([self.mock.other])
        info = self.M.prepare(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(info.ok)
        self.assertIn("Der ausgewählte Clip ist nicht „Müller Song.wav“ aus der JSON.", list(info.warnings.values()))

    def test_prepare_without_clip_blocks(self):
        data = resolve_marker_data(sample_result())
        data["fileName"] = "fehlt.wav"
        info = self.M.prepare(self.write_json(data))
        self.assertFalse(info.ok)
        self.assertIn("fehlt.wav", info.error)

    def test_prepare_bad_json_blocks(self):
        path = self.tmp / "kaputt.json"
        path.write_text("{kaputt", encoding="utf-8")
        info = self.M.prepare(str(path))
        self.assertFalse(info.ok)
        self.assertTrue(info.error)

    def test_explanations(self):
        self.load_lang("de")
        tl = self.setup_timeline()
        clips = self.lua.table_from([self.mock.song])
        ti = self.M.timeline_info(tl, clips)
        self.assertEqual((ti.state, ti.track, ti.tc), ("present", 1, "01:00:10:00"))
        # short text in the window, the long one as tooltip (user: "zu viel Text")
        text, tip = self.M.explanation(True, ti, "Müller Song")
        self.assertEqual(text, "Subtitle Track kommt unter den Song (A1). Marker auch auf den Clips in der Timeline (1).")
        self.assertTrue(tip.startswith("In der Timeline „Timeline 1“ liegt der Song auf A1 ab 01:00:10:00. Darunter "
                                       "entsteht der Subtitle Track „BeatAnalyzer - Müller Song"))
        self.assertIn("bekommen die Marker ebenfalls", tip)
        text, tip = self.M.explanation(False, ti, "Müller Song")
        self.assertEqual(text, "Timeline bleibt unverändert, Subtitle im Ordner BeatAnalyzer. "
                               "Marker auch auf den Clips in der Timeline (1).")
        self.assertTrue(tip.startswith("Die Timeline bleibt unverändert."))
        self.assertEqual(self.M.timeline_info(None, clips).state, "none")
        text, tip = self.M.explanation(True, self.M.timeline_info(None, clips), "x")
        self.assertEqual(text, "Keine Timeline offen – nur Subtitle im Media Pool.")
        self.assertTrue(tip.startswith("Keine Timeline offen."))
        self.lua.execute("MOCK.timeline = MOCK.new_timeline(25, 0)")
        absent = self.M.timeline_info(self.lua.globals().MOCK.timeline, clips)
        self.assertEqual(absent.state, "absent")
        text, tip = self.M.explanation(True, absent, "x")
        self.assertEqual(text, "Song nicht in der Timeline „Timeline 1“ – nur Subtitle im Media Pool.")
        self.assertTrue(tip.startswith("Der Song liegt nicht in der Timeline „Timeline 1“."))

    def test_marker_note_has_bar_beat_time_tempo_confidence(self):
        self.load_lang("de")
        m = self.lua.table_from({"time": 106.86, "type": "beat", "bar": 24, "beat": 2, "bpm": 120, "confidence": 0.75})
        self.assertEqual(self.M.marker_note(m), "Takt 24 – Beat 2 | 106,860 s | 120,0 BPM | Confidence 75 %")
        m = self.lua.table_from({"time": 0.5, "type": "downbeat", "bar": 1, "beat": 1, "bpm": 120})
        self.assertEqual(self.M.marker_note(m), "Takt 1 – Beat 1 | 0,500 s | 120,0 BPM")      # no confidence

    def test_markers_carry_the_note(self):
        self.load_lang("de")
        self.run_apply()
        notes = {f: m["note"] for f, m in self.markers(self.mock.song).items()}
        self.assertEqual(notes[13], f"BeatAnalyzer {self.M.VERSION} | Takt 1 – Beat 1 | 0,500 s | 120,0 BPM | Confidence 90 %")
        self.assertEqual(notes[25], "Takt 1 – Beat 2 | 1,000 s | 120,0 BPM | Confidence 90 %")

    def test_engine_text(self):
        t = lambda d: self.M.engine_text(self.lua.table_from(d))
        self.assertEqual(t({"id": "beat_this", "device": "cuda", "gpu": "RTX 3080"}), "beat_this (CUDA, RTX 3080)")
        self.assertEqual(t({"id": "beat_this", "device": "cpu"}), "beat_this (CPU)")
        self.load_lang("de")
        t = lambda d: self.M.engine_text(self.lua.table_from(d))
        self.assertEqual(t({"id": "librosa", "fallbackReason": "not_installed"}), "librosa – beat_this nicht installiert")
        self.assertEqual(t({"id": "browser", "fallbackReason": "no_server"}), "browser – ohne Server, nur grob berechnet")
        self.assertIsNone(self.M.engine_text(None))

    def test_engine_text_md_beat_this(self):
        t = lambda d: self.M.engine_text(self.lua.table_from(d))
        self.assertEqual(t({"id": "md_beat_this", "device": "cpu"}), "md_beat_this (CPU)")
        self.load_lang("de")
        t = lambda d: self.M.engine_text(self.lua.table_from(d))
        self.assertEqual(t({"id": "librosa", "fallbackReason": "not_installed", "requestedModel": "md_beat_this"}),
                         "librosa – md_beat_this nicht installiert")

    def test_md_beat_this_subtitles_without_confidence_with_licence(self):
        self.load_lang("de")
        data = resolve_marker_data(sample_result())
        for m in data["markers"]:
            m["confidence"] = None                       # md_beat_this gives no confidence
        data["engine"] = {"id": "md_beat_this", "device": "cpu", "gpu": None, "fallbackReason": None,
                          "model": {"name": "md_beat_this", "license": "CC BY-NC 4.0", "commercial": False}}
        ok, msg = self.M.apply(self.write_json(data))
        self.assertTrue(ok, msg)
        self.assertEqual(self.first_beat_cue(), ["Downbeat (1)", "Takt 1 – Beat 1", "00:00.500 – 120,0 BPM"])
        self.assertIn("Model: md_beat_this – Nutzung im Rahmen der CC BY-NC 4.0-Lizenz", self.intro_cue())
        self.assertEqual(self.markers(self.mock.song)[13]["note"], f"BeatAnalyzer {self.M.VERSION} | Takt 1 – Beat 1 | 0,500 s | 120,0 BPM")

    def test_prepare_shows_engine(self):
        self.load_lang("de")
        data = resolve_marker_data(sample_result())
        data["engine"] = {"id": "beat_this", "device": "cpu", "gpu": None, "fallbackReason": None}
        self.assertEqual(self.M.prepare(self.write_json(data)).engine, "Analysiert mit beat_this (CPU)")

    def test_length_and_timecode(self):
        self.assertEqual(self.M.fmt_length(222.4), "3:42")
        self.assertEqual(self.M.fmt_length(59.6), "1:00")
        self.assertEqual(self.M.timecode(90250, 25), "01:00:10:00")
        self.assertEqual(self.M.timecode(86413, 23.976), "01:00:00:13")

    def test_removal_counts_then_removes(self):
        tl = self.setup_timeline()
        self.run_apply()
        self.mock.song.markers[400] = self.lua.table_from({"color": "Blue", "name": "Hand", "custom": ""})
        clips = self.lua.table_from([self.mock.song])
        r = self.M.removal(clips, tl)
        # 8 on the Media Pool clip + 6 on the clip in the timeline (Teilprojekt 3)
        self.assertEqual((r.markers, r.tracks, r.srt_clips, r.song), (14, 1, 1, "Müller Song"))
        self.assertEqual(len(self.markers(self.mock.song)), 9)        # nothing removed yet
        done = self.M.remove(clips, tl)
        self.assertEqual((done.markers, done.tracks, done.srt_clips), (14, 1, 1))
        self.assertEqual(sorted(self.markers(self.mock.song)), [400])  # the hand marker stays
        self.assertEqual(self.sub_tracks(tl), [])
        self.assertEqual(self.bin_clips(), [])
        self.assertTrue(done.text.startswith("Removed: 14 markers, 1 Subtitle Track(s), 1 Subtitle clip(s)."))

    def test_removal_with_nothing_there(self):
        self.load_lang("de")
        r = self.M.removal(self.lua.table_from([self.mock.song]), None)
        self.assertEqual((r.markers, r.tracks, r.srt_clips), (0, 0, 0))
        self.assertEqual(r.text, "Nichts von BeatAnalyzer an „Müller Song“ gefunden.")
        self.assertIsNone(self.bin_clips())                           # counting does not create the folder

    def test_removal_text_asks(self):
        self.load_lang("de")
        self.run_apply()
        r = self.M.removal(self.lua.table_from([self.mock.song]), None)
        self.assertTrue(r.text.startswith("Aus „Müller Song“ entfernen: 8 BeatAnalyzer-Marker, 0 Subtitle Track(s)"))

    def test_settings_round_trip(self):
        s = self.M.load_settings()
        self.assertEqual((s.timeline, s.colors_open, s.colors.downbeat, s.json_dir), (True, False, "Red", ""))
        self.assertIsNone(s.geometry)
        s.json_dir = str(self.tmp / "Ördner")
        s.timeline = False
        s.colors.beat3 = "none"
        s.geometry = self.lua.table_from([10, 20, 600, 500])
        self.assertTrue(self.M.save_settings(s))
        s2 = self.M.load_settings()
        self.assertEqual((s2.json_dir, s2.timeline, s2.colors.beat3, s2.colors.beat2), (str(self.tmp / "Ördner"), False, "none", "Cyan"))
        self.assertEqual(list(s2.geometry.values()), [10, 20, 600, 500])
        self.assertEqual(self.M.settings_path(), str(self.tmp / "resolve_temp" / "plugin.txt"))

    def test_broken_settings_give_defaults(self):
        (self.tmp / "resolve_temp").mkdir()
        (self.tmp / "resolve_temp" / "plugin.txt").write_text(
            "kaputt\ncolor_downbeat=Purpur\ntimeline=vielleicht\ngeometry=1,2\n", encoding="utf-8")
        s = self.M.load_settings()
        self.assertEqual((s.colors.downbeat, s.timeline), ("Red", True))
        self.assertIsNone(s.geometry)

    def test_no_settings_without_home(self):
        self.load_lang("en", home=None)
        self.assertIsNone(self.M.settings_path())
        self.assertFalse(self.M.save_settings(self.M.load_settings()))

    def lua_function_source(self, name):
        start = SCRIPT.index("local function " + name + "(")
        return SCRIPT[start:SCRIPT.index("\nend\n", start)]

    def test_windows_file_functions_use_the_wide_api(self):
        # Windows cannot be run here: pin that the Unicode-safe CRT calls are used and no file stays open
        remove = self.lua_function_source("remove_file")
        self.assertIn("_wremove", remove)
        self.assertNotIn("wide_open(", remove)
        self.assertIn("_wrmdir", self.lua_function_source("remove_dir"))
        self.assertIn("_wmkdir", self.lua_function_source("make_dir"))

    def test_working_folder_that_cannot_be_created(self):
        blocker = self.tmp / "kein Ordner"
        blocker.write_text("x", encoding="utf-8")            # BA.home is a file: no folder below it
        self.load_lang("en", home=blocker)
        msg = self.run_apply()
        self.assertIn("working folder", msg)
        self.assertIn(str(blocker), msg)
        self.assertNotIn("cannot write " + "/Müller", msg)

    def test_vehicle_clip_removed_when_track_cannot_be_added(self):
        self.setup_timeline()
        self.mock.fail_add_track = True
        msg = self.run_apply()
        self.assertIn("cannot add a subtitle track", msg)
        self.assertEqual(self.bin_clips(), ["Müller Song.srt"])

    def test_hint_when_vehicle_clip_cannot_be_deleted(self):
        self.setup_timeline()
        self.mock.fail_delete = self.lua.table_from({"Müller Song (Timeline).srt": True})
        msg = self.run_apply()
        self.assertIn("Müller Song (Timeline).srt", msg)
        self.assertIn("by hand", msg)

    def test_length_warning_never_shows_the_same_value_twice(self):
        data = resolve_marker_data(sample_result())
        data["duration"] = 19.5                                  # clip 20.0 s: both round to 0:20
        info = self.M.prepare(self.write_json(data))
        self.assertEqual(list(info.warnings.values()),
                         ["The clip's duration (0:20.0) differs from the analysed file (0:19.5)."])

    def test_clip_length_from_duration_when_frames_are_empty(self):
        # Resolve 21.2 gives no "Frames" for audio clips; "Duration" is a timecode
        self.mock.song.frames = ""
        self.mock.song.duration = "00:00:20:00"
        info = self.M.prepare(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual(info.clip_text, "Song in the Media Pool · 0:20")

    def test_json_without_engine_says_so(self):
        self.load_lang("de")
        info = self.M.prepare(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual(info.engine, "Analyse-Programm: in der JSON nicht angegeben (ältere JSON oder im Browser analysiert)")

    def test_timeline_clips_do_not_pile_up_when_resolve_refuses_clips_in_use(self):
        self.setup_timeline()
        self.mock.refuse_in_use = True
        self.run_apply()
        self.run_apply()
        self.run_apply()
        names = self.bin_clips()
        self.assertEqual(names.count("Müller Song.srt"), 1)
        self.assertLessEqual(names.count("Müller Song (Timeline).srt"), 1)

    def test_second_run_replaces_subtitle_clip(self):
        path = self.write_json(resolve_marker_data(sample_result()))
        self.M.apply(path)
        self.M.apply(path)
        self.assertEqual(self.bin_clips(), ["Müller Song.srt"])
        self.assertEqual(len(self.mock.imported), 2)

    def test_missing_confidence_shows_dash(self):
        data = resolve_marker_data(sample_result(n_beats=1))
        del data["markers"][0]["confidence"]
        self.M.apply(self.write_json(data))
        srt = self.srt_text()
        self.assertIn("00:00.500 – 120.0 BPM\nConfidence –\n", srt)

    # Timeline at 25 fps starting at 01:00:00:00 (frame 90000). The song lies at 10 s, 1 s trimmed at the
    # front, 3 s long: song seconds 1.0-4.0 are visible, song second 0 is at timeline second 9.
    def setup_timeline(self, extra_items=()):
        self.lua.execute("MOCK.timeline = MOCK.new_timeline(25, 90000)")
        tl = self.lua.globals().MOCK.timeline
        item = self.lua.globals().MOCK.timeline_item(self.mock.song, 90000 + 250, 25, 75)
        tl.audio[1][1] = item
        for track, start in extra_items:
            if track not in tl.audio:
                tl.audio[track] = self.lua.table()
            other = self.lua.globals().MOCK.timeline_item(self.mock.song, start, 0, 500)
            tl.audio[track][len(tl.audio[track]) + 1] = other
        return tl

    # --- markers on the song's clips in the timeline (Teilprojekt 3, wish of the user) -------------------

    def item_markers(self, item):
        return sorted(int(f) for f in item.markers.keys())

    def test_timeline_clip_markers_count_from_the_start_of_the_file(self):
        # Resolve 0.1.7 test: on a clip trimmed at the start the markers were shifted. TimelineItem marker frames
        # count from the start of the source file, not from the visible start (no left offset to subtract).
        tl = self.setup_timeline()                     # song on A1: left offset 25 frames, 75 frames long
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        item = tl.audio[1][1]
        # beats at 0.5 ... 4.0 s = frames 13 ... 100 of the file; only the visible part 25 ... 99 gets markers
        self.assertEqual(self.item_markers(item), [25, 38, 50, 63, 75, 88])
        self.assertEqual(item.markers[25].custom, self.M.MARKER_TAG)
        self.assertEqual(item.markers[25].color, "Cyan")          # beat 2 of bar 1 at 1.0 s
        self.assertIn("6", msg)
        self.assertEqual(len(self.markers(self.mock.song)), 8)    # the Media Pool clip as before

    def test_every_use_of_the_song_in_the_timeline_gets_markers(self):
        tl = self.setup_timeline(extra_items=[(2, 90000 + 1000)])
        self.lua.execute("MOCK.timeline.video[1] = { MOCK.timeline_item(MOCK.song, 90000, 0, 500) }")
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual(len(self.item_markers(tl.audio[2][1])), 8)
        self.assertEqual(len(self.item_markers(tl.video[1][1])), 8)

    def test_cut_song_counts_only_the_visible_beats(self):
        # number 10: beats outside a piece used up the work of a step, a song in 20 pieces waited 42 s instead of 4 s
        self.lua.execute("""
          MOCK.timeline = MOCK.new_timeline(25, 0)
          for i = 0, 3 do MOCK.timeline.audio[1][i + 1] = MOCK.timeline_item(MOCK.song, i * 125, i * 125, 125) end
        """)
        job, _ = self.M.start(self.write_json(resolve_marker_data(sample_result(n_beats=36))), None)
        self.assertEqual(job.total, 72)                 # 36 on the clip + 36 on the four pieces, not 36 + 4 * 36
        steps = 0
        while job.phase != "subtitles":
            job.step()
            steps += 1
        self.assertEqual((steps, job.marked), (4, 72))  # 20 markers per step: 2 steps for the clip, 2 for the pieces
        pieces = self.mock.timeline.audio[1]
        self.assertEqual([len(self.item_markers(pieces[i])) for i in (1, 2, 3, 4)], [9, 10, 10, 7])
        named = [[f for f, m in self.markers(pieces[i]).items() if m["note"].startswith("BeatAnalyzer")] for i in (1, 2, 3, 4)]
        self.assertEqual(named, [[13], [125], [250], [375]])   # only the first marker of a piece names the program

    def test_other_clips_in_the_timeline_get_no_markers(self):
        tl = self.setup_timeline()
        self.lua.execute("MOCK.timeline.audio[2] = { MOCK.timeline_item(MOCK.other, 90000, 0, 500) }")
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual(self.item_markers(tl.audio[2][1]), [])

    def test_timeline_markers_also_without_subtitle_track(self):
        tl = self.setup_timeline()
        self.M.apply(self.write_json(resolve_marker_data(sample_result())), self.lua.table_from({"timeline": False}))
        self.assertEqual(len(self.item_markers(tl.audio[1][1])), 6)
        self.assertEqual(self.sub_tracks(tl), [])

    def test_new_run_replaces_timeline_markers_and_keeps_own(self):
        tl = self.setup_timeline()
        item = tl.audio[1][1]
        item.AddMarker(item, 70, "Green", "by hand", "", 1, "")
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual(self.item_markers(item), [25, 38, 50, 63, 70, 75, 88])

    def test_remove_deletes_timeline_markers_but_not_own(self):
        tl = self.setup_timeline()
        item = tl.audio[1][1]
        item.AddMarker(item, 70, "Green", "by hand", "", 1, "")
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        clips = self.lua.table_from([self.mock.song])
        self.assertEqual(self.M.removal(clips, tl).markers, 8 + 6)
        self.M.remove(clips, tl)
        self.assertEqual(self.item_markers(item), [70])

    def test_explanation_mentions_timeline_markers(self):
        self.load_lang("de")
        tl = self.setup_timeline()
        info = self.M.timeline_info(tl, self.lua.table_from([self.mock.song]))
        self.assertEqual(info["items"], 1)
        for checked in (True, False):
            text, tip = self.M.explanation(checked, info, "Müller Song")
            self.assertIn("Marker auch auf den Clips in der Timeline (1)", text)
            self.assertIn("Clips des Songs in dieser Timeline", tip)
        absent = self.M.timeline_info(self.lua.globals().MOCK.new_timeline(25, 0), self.lua.table_from([self.mock.song]))
        text, tip = self.M.explanation(True, absent, "Müller Song")
        self.assertNotIn("Clips", text)
        self.assertNotIn("Clips des Songs", tip)

    def sub_tracks(self, tl):
        return [(t.name, t.enabled, [it.GetStart() for it in t["items"].values()]) for t in tl.subs.values()]

    def test_timeline_subtitles_under_the_song(self):
        tl = self.setup_timeline()
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        tracks = self.sub_tracks(tl)
        self.assertEqual(len(tracks), 1)
        name, enabled, starts = tracks[0]
        self.assertEqual((name, enabled), ("BeatAnalyzer - Müller Song", True))
        # beats 1.0, 1.5 ... 3.5 s of the song -> timeline 10.0 ... 12.5 s
        self.assertEqual(starts, [90250, 90263, 90275, 90288, 90300, 90313])  # .5 frames rounded up
        self.assertIn("Timeline: 6 subtitles on track ST1 'BeatAnalyzer - Müller Song'", msg)
        self.assertNotIn("difference", msg)
        srt = self.srt_text("Müller Song (Timeline).srt")
        self.assertTrue(srt.startswith("1\n00:00:10,000 --> 00:00:10,500\nBeat 2\nBar 1 – Beat 2"), srt[:80])
        self.assertIn("00:00:12,500 --> 00:00:13,000", srt)  # last subtitle ends at the clip end
        self.assertIn("00:01.000 – 120.0 BPM", srt)          # line 3 keeps the song time
        self.assertEqual(sorted(self.bin_clips()), ["Müller Song.srt"])   # the timeline SRT is only on the track
        self.assertEqual(self.work_dirs(), [])

    # --- one subtitle track per audio track with the song (user, answer a) ------------------------------

    def setup_three_uses(self):
        tl = self.setup_timeline(extra_items=[(1, 90000 + 1000)])     # A1: trimmed use + a second, later use
        self.lua.execute("MOCK.timeline.audio[2] = { MOCK.timeline_item(MOCK.song, 92000, 100, 200) }")   # A2
        return tl

    def test_subtitle_track_per_audio_track(self):
        tl = self.setup_three_uses()
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        tracks = {name: (enabled, starts) for name, enabled, starts in self.sub_tracks(tl)}
        self.assertEqual(sorted(tracks), ["BeatAnalyzer - Müller Song (A1)", "BeatAnalyzer - Müller Song (A2)"])
        a1 = tracks["BeatAnalyzer - Müller Song (A1)"][1]
        # first use as before (visible beats 1.0 ... 3.5 s, info block under the first), second use at 40 s:
        # info subtitle from the clip start (0.5 s room, 0.1.7) and all 8 beats, nothing twice
        self.assertEqual(a1, [90250, 90263, 90275, 90288, 90300, 90313,
                              91000, 91013, 91025, 91038, 91050, 91063, 91075, 91088, 91100])
        self.assertEqual(tracks["BeatAnalyzer - Müller Song (A2)"][1], [92000])   # visible part 4 ... 12 s: beat 4.0
        self.assertEqual(sum(1 for e, _ in tracks.values() if e), 1)               # Resolve: one active track
        self.assertIn("(A1)", msg)
        self.assertIn("(A2)", msg)
        self.assertEqual(sorted(self.bin_clips()), ["Müller Song.srt"])
        self.assertEqual(self.work_dirs(), [])

    def test_second_run_replaces_per_track_and_old_named_tracks(self):
        tl = self.setup_three_uses()
        self.lua.execute("""
            local tl = MOCK.timeline
            tl:AddTrack("subtitle")
            tl.subs[1].name = "BeatAnalyzer - Müller Song"         -- track of 0.1.5 (one track, no "(A1)")
        """)
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        names = sorted(name for name, _, _ in self.sub_tracks(tl))
        self.assertEqual(names, ["BeatAnalyzer - Müller Song (A1)", "BeatAnalyzer - Müller Song (A2)"])

    def test_remove_finds_all_tracks_per_audio_track(self):
        tl = self.setup_three_uses()
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        clips = self.lua.table_from([self.mock.song])
        self.assertEqual(self.M.removal(clips, tl).tracks, 2)
        self.M.remove(clips, tl)
        self.assertEqual(self.sub_tracks(tl), [])

    # --- info block with model and licence in every subtitle (user, 0.1.7) --------------------------------

    def data_with_model(self, first_beat=0.5, commercial=True, model=True):
        result = sample_result()
        shift = first_beat - 0.5
        for b in result["beats"]:
            b["time"] = round(b["time"] + shift, 3)
        if model:
            result["engineInfo"] = {"id": "beat_this", "device": "cpu", "gpu": None, "fallbackReason": None,
                                    "model": {"name": "beat_this", "license": "MIT", "commercial": commercial}}
        return resolve_marker_data(result)

    MODEL_LINE = "Model: beat_this – Nutzung im Rahmen der MIT-Lizenz"   # user, 0.1.8

    def test_info_block_before_the_first_beat_with_model_and_licence(self):
        self.load_lang("de")
        self.M.apply(self.write_json(self.data_with_model(first_beat=0.5)))
        srt = self.srt_text()
        first = srt.split("\n\n")[0]
        self.assertEqual(first.splitlines()[1], "00:00:00,000 --> 00:00:00,500")
        self.assertEqual(first.splitlines()[2:], ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120,0 BPM – 4/4", self.MODEL_LINE])

    def test_info_block_under_the_first_beat_without_room(self):
        self.load_lang("de")
        self.M.apply(self.write_json(self.data_with_model(first_beat=0.2)))
        cues = [c.splitlines() for c in self.srt_text().split("\n\n")]
        # media-pool SRT: a cue from 0 s keeps the timing when the SRT is placed at the clip start (reviewer)
        self.assertEqual(cues[0][1], "00:00:00,000 --> 00:00:00,200")
        self.assertEqual(cues[0][2:], ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120,0 BPM – 4/4", self.MODEL_LINE])
        # only 0.2 s: the info block is also under the first beat, so it can be read
        self.assertEqual(cues[1][1], "00:00:00,200 --> 00:00:00,700")              # the first beat itself
        self.assertEqual(cues[1][2:6], ["Downbeat (1)", "Takt 1 – Beat 1", "00:00.200 – 120,0 BPM", "Confidence 90 %"])
        self.assertEqual(cues[1][6:], ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120,0 BPM – 4/4", self.MODEL_LINE])

    def test_media_pool_srt_starting_on_the_first_beat_needs_no_anchor(self):
        self.load_lang("de")
        self.M.apply(self.write_json(self.data_with_model(first_beat=0.0)))
        cues = [c.splitlines() for c in self.srt_text().split("\n\n")]
        self.assertEqual(cues[0][1], "00:00:00,000 --> 00:00:00,500")
        self.assertEqual(cues[0][2], "Downbeat (1)")
        self.assertIn(self.MODEL_LINE, cues[0])

    def test_info_block_for_every_use_in_the_timeline(self):
        self.load_lang("de")
        tl = self.setup_three_uses()
        self.M.apply(self.write_json(self.data_with_model()))
        a1 = self.srt_text("Müller Song (Timeline A1).srt")
        cues = [c.splitlines() for c in a1.strip().split("\n\n")]
        # use 1: trimmed to 1.0 s, its first visible beat is at 1.0 s -> no room -> under the first beat
        self.assertEqual(cues[0][1], "00:00:10,000 --> 00:00:10,500")
        self.assertIn(self.MODEL_LINE, cues[0])
        self.assertIn("Beat 2", cues[0])
        # use 2 at 40 s, untrimmed: 0.5 s before the first beat -> own info cue 40.0 ... 40.5 s
        info = [c for c in cues if c[1].startswith("00:00:40,000")]
        self.assertEqual(len(info), 1)
        self.assertEqual(info[0][2:], ["BeatAnalyzer " + self.M.VERSION, "Müller Song.wav", "120,0 BPM – 4/4", self.MODEL_LINE])

    def test_model_line_for_another_licence_and_without_model(self):
        self.load_lang("de")
        data = self.data_with_model(commercial=False)
        data["engine"]["model"]["license"] = "CC BY-NC 4.0"
        self.M.apply(self.write_json(data))
        self.assertIn("Model: beat_this – Nutzung im Rahmen der CC BY-NC 4.0-Lizenz", self.srt_text())
        self.M.apply(self.write_json(self.data_with_model(model=False)))
        srt = self.srt_text()
        self.assertNotIn("Model:", srt)
        self.assertIn(f"BeatAnalyzer {self.M.VERSION}\nMüller Song.wav\n120,0 BPM – 4/4", srt)

    def test_old_tracks_stay_when_the_new_srt_cannot_be_written(self):
        tl = self.setup_three_uses()
        self.lua.execute("""
            local tl = MOCK.timeline
            tl:AddTrack("subtitle")
            tl.subs[1].name = "BeatAnalyzer - Müller Song (A1)"
        """)
        data = self.lua.eval("function(t) return t end")(self.M.prepare(self.write_json(
            resolve_marker_data(sample_result()))).data)
        line = self.M.place_in_timeline(self.mock.pool, tl, data, self.lua.table_from([self.mock.song]),
                                        str(self.tmp / "gibt es nicht"), "Müller Song")
        self.assertIn("gibt es nicht", str(line))
        self.assertEqual([n for n, _, _ in self.sub_tracks(tl)], ["BeatAnalyzer - Müller Song (A1)"])   # kept

    def test_tooltip_names_the_tracks_when_the_song_is_on_several(self):
        self.load_lang("de")
        tl = self.setup_three_uses()
        info = self.M.timeline_info(tl, self.lua.table_from([self.mock.song]))
        text, tip = self.M.explanation(True, info, "Müller Song")
        self.assertIn("A1, A2", tip)
        self.assertIn("„BeatAnalyzer - Müller Song (A1)“", tip)
        self.assertNotIn("„BeatAnalyzer - Müller Song“", tip)

    def test_song_on_one_track_keeps_the_plain_track_name(self):
        tl = self.setup_timeline()
        self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertEqual([n for n, _, _ in self.sub_tracks(tl)], ["BeatAnalyzer - Müller Song"])

    def test_explanation_names_every_audio_track(self):
        self.load_lang("de")
        tl = self.setup_three_uses()
        info = self.M.timeline_info(tl, self.lua.table_from([self.mock.song]))
        text, tip = self.M.explanation(True, info, "Müller Song")
        self.assertTrue(text.startswith("Subtitle Track kommt unter den Song (A1, A2)."), text)

    def test_timeline_second_run_replaces_track_and_keeps_other_tracks(self):
        tl = self.setup_timeline()
        self.lua.execute("""
            local tl = MOCK.timeline
            tl:AddTrack("subtitle")
            tl.subs[1].name = "Dialog"
            tl.subs[1].enabled = true
            tl.subs[1].items[1] = { GetStart = function() return 90010 end, last = 90020 }
        """)
        path = self.write_json(resolve_marker_data(sample_result()))
        self.M.apply(path)
        ok, msg = self.M.apply(path)
        self.assertTrue(ok, msg)
        tracks = self.sub_tracks(tl)
        self.assertEqual([(n, e, len(s)) for n, e, s in tracks],
                         [("Dialog", False, 1), ("BeatAnalyzer - Müller Song", True, 6)])
        self.assertIn("(old track replaced)", msg)

    def test_timeline_earlier_use_on_another_track_gets_its_own_track(self):
        # up to 0.1.5 only the first use got subtitles; now one track per audio track (user, answer a)
        tl = self.setup_timeline(extra_items=[(2, 90000 + 50)])  # earlier use on A2 at 2 s, nothing trimmed
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        tracks = {name: starts for name, _, starts in self.sub_tracks(tl)}
        a2 = tracks["BeatAnalyzer - Müller Song (A2)"]
        self.assertEqual(len(a2), 9)                  # info subtitle (0.5 s before the first beat) + 8 beats
        self.assertEqual(a2[0], 90000 + 50)
        self.assertEqual(a2[1], 90000 + 50 + 13)  # 0.5 s x 25 fps = 12.5, rounded up
        self.assertEqual(len(tracks["BeatAnalyzer - Müller Song (A1)"]), 6)

    def test_no_timeline_track_when_song_is_not_in_timeline(self):
        self.lua.execute("MOCK.timeline = MOCK.new_timeline(25, 90000)")
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result())))
        self.assertTrue(ok, msg)
        self.assertNotIn("Timeline:", msg)
        self.assertEqual(self.sub_tracks(self.lua.globals().MOCK.timeline), [])

    def test_second_run_replaces_own_markers_and_keeps_manual_ones(self):
        self.mock.song.AddMarker(self.mock.song, 300, "Green", "manual", "", 1, "")
        path = self.write_json(resolve_marker_data(sample_result()))
        self.M.apply(path)
        ok, msg = self.M.apply(path)
        self.assertTrue(ok, msg)
        marks = self.markers(self.mock.song)
        self.assertEqual(len(marks), 9)
        self.assertEqual(marks[300]["color"], "Green")

    def test_markers_after_clip_end_are_skipped(self):
        ok, msg = self.M.apply(self.write_json(resolve_marker_data(sample_result(n_beats=50))))
        self.assertTrue(ok, msg)
        self.assertEqual(len(self.markers(self.mock.song)), 39)  # 0.5 ... 19.5 s; 20.0 s = frame 500 = clip end
        self.assertIn("11 markers skipped", msg)

    def test_only_downbeats(self):
        self.M.apply(self.write_json(resolve_marker_data(sample_result(), only_downbeats=True)))
        marks = self.markers(self.mock.song)
        self.assertEqual(sorted(marks), [13, 63])
        self.assertTrue(all(m["color"] == "Red" for m in marks.values()))

    def test_ntsc_frame_rate(self):
        self.mock.song.fps = "29.97"
        self.M.apply(self.write_json(resolve_marker_data(sample_result(n_beats=1))))
        self.assertEqual(sorted(self.markers(self.mock.song)), [15])  # 0.5 * 30000/1001 = 14.985

    def test_no_clip_found(self):
        data = resolve_marker_data(sample_result())
        data["fileName"] = "missing.wav"
        ok, msg = self.M.apply(self.write_json(data))
        self.assertFalse(ok)
        self.assertIn("No clip found", msg)

    def test_wrong_format(self):
        ok, msg = self.M.apply(self.write_json({"beats": [1, 2]}))
        self.assertFalse(ok)
        self.assertIn("Unknown format", msg)

    def test_json_decoder(self):
        decode = self.M.json_decode
        v = decode('{"a": [1, -2.5e2, true, false, null], "s": "x\\"\\u00fc\\n", "e": {}}')
        self.assertEqual(v["a"][1], 1)
        self.assertEqual(v["a"][2], -250)
        self.assertEqual(v["s"], 'x"ü\n')
        with self.assertRaises(Exception):
            decode('{"a": 1,}')



@unittest.skipIf(luajit21 is None, "lupa not installed")
class ResolveJobScriptTests(unittest.TestCase):
    """Analysis job from Resolve: job.txt, start of Python, polling of progress.txt/done.txt (Teilprojekt 3)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "Bea Ünal"
        self.tmp.mkdir()
        (self.tmp / "venv" / "bin").mkdir(parents=True)
        (self.tmp / "venv" / "bin" / "python").write_text("", encoding="utf-8")
        block = resolve_plugin.render_config(self.tmp, self.tmp / "venv" / "bin" / "python", "de",
                                             {c: i18n.texts(c) for c in i18n.LANGUAGES})
        self.lua = luajit21.LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().print = lambda *a: None
        self.lua.globals().PY_READ = lambda p: Path(p).read_text(encoding="utf-8")
        self.lua.execute(MOCK)
        self.M = self.lua.execute(resolve_plugin.apply_config(SCRIPT, block))
        self.mock = self.lua.globals().MOCK
        self.spawned = []
        self.M.spawn = lambda cmd: self.spawned.append(cmd) or True
        # on Windows launch() starts through ShellExecuteW first: never start anything in a test
        self.M.shell_execute = lambda python, params: self.spawned.append(python + " " + params) or True

    def kv(self, path):
        return dict(line.split("=", 1) for line in Path(path).read_text(encoding="utf-8").splitlines() if "=" in line)

    def test_slider_to_protect(self):
        self.assertEqual(self.M.slider_to_protect(90), 0.95)
        self.assertEqual(self.M.slider_to_protect(100), 1.0)
        self.assertEqual(self.M.slider_to_protect(1), 0.505)
        self.assertEqual(self.M.slider_to_protect(250), 1.0)
        self.assertEqual(self.M.slider_to_protect(-5), 0.5)

    def test_new_job_writes_job_txt(self):
        audio = str(self.tmp / "Şarkı – Müller.mp3")
        job = self.M.new_job(audio, self.lua.table_from({"lang": "de", "slider": 90}))
        self.assertTrue(Path(job).is_dir())
        self.assertEqual(Path(job).parent, self.tmp / "resolve_temp")
        kv = self.kv(Path(job) / "job.txt")
        self.assertEqual(kv, {"format": "beatanalyzer-resolve-job/1", "audio": audio, "lang": "de",
                              "smooth": "1", "protect": "0.95", "model": "beat_this"})

    def test_new_job_with_md_beat_this(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"lang": "de", "model": "md_beat_this"}))
        self.assertEqual(self.kv(Path(job) / "job.txt")["model"], "md_beat_this")

    def test_new_job_slider_zero_is_off(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"lang": "en", "slider": 0}))
        self.assertEqual(self.kv(Path(job) / "job.txt")["smooth"], "0")

    def test_launch_starts_resolve_job_with_the_venv_python(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90}))
        ok = self.M.launch(job)
        self.assertTrue(ok)
        self.assertEqual(len(self.spawned), 1)
        cmd = self.spawned[0]
        self.assertIn(str(self.tmp / "venv" / "bin" / "python"), cmd)
        self.assertIn(str(self.tmp / "backend" / "resolve_job.py"), cmd)
        self.assertIn(job, cmd)

    def test_launch_with_missing_python_file(self):
        (self.tmp / "venv" / "bin" / "python").unlink()                  # venv deleted
        ok, err = self.M.launch("/x/job")
        self.assertFalse(ok)
        self.assertIn("Python", err)
        self.assertEqual(self.spawned, [])                                 # nothing started

    def test_remove_job_also_removes_log_txt(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90}))
        (Path(job) / "log.txt").write_text("x", encoding="utf-8")
        self.M.remove_job(job)
        self.assertFalse(Path(job).exists())

    def test_launch_without_python_in_config(self):
        block = resolve_plugin.render_config(self.tmp, None, "de", {c: i18n.texts(c) for c in i18n.LANGUAGES})
        M = self.lua.execute(resolve_plugin.apply_config(SCRIPT, block))
        ok, err = M.launch("/x/job")
        self.assertFalse(ok)
        self.assertTrue(err)

    def poll(self, job, started, now):
        r = self.M.poll(job, started, now)
        return {k: r[k] for k in ("state", "step", "markers_path", "message") if r[k] is not None}

    def test_poll_states(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90}))
        self.assertEqual(self.poll(job, 1000, 1010), {"state": "running"})
        self.assertEqual(self.poll(job, 1000, 1061)["state"], "no_start")      # 60 s without progress.txt
        (Path(job) / "progress.txt").write_text("step=analyze\n", encoding="utf-8")
        self.assertEqual(self.poll(job, 1000, 1061), {"state": "running", "step": "analyze"})
        self.assertEqual(self.poll(job, 1000, 1601)["state"], "timeout")       # 10 min without done.txt
        (Path(job) / "done.txt").write_text("state=ok\nmarkers=markers.json\n", encoding="utf-8")
        r = self.poll(job, 1000, 1601)
        self.assertEqual(r["state"], "ok")
        self.assertEqual(r["markers_path"], str(Path(job) / "markers.json"))
        (Path(job) / "done.txt").write_text("state=error\nmessage=kaputt\n", encoding="utf-8")
        self.assertEqual(self.poll(job, 1000, 1010), {"state": "error", "message": "kaputt"})
        (Path(job) / "done.txt").write_text("state=cancelled\n", encoding="utf-8")
        self.assertEqual(self.poll(job, 1000, 1010)["state"], "cancelled")

    def test_cancel_writes_cancel_txt(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90}))
        self.M.cancel(job)
        self.assertTrue((Path(job) / "cancel.txt").exists())

    def test_remove_job_removes_the_folder(self):
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90}))
        for name in ("progress.txt", "done.txt", "markers.json", "cancel.txt"):
            (Path(job) / name).write_text("x", encoding="utf-8")
        self.M.remove_job(job)
        self.assertFalse(Path(job).exists())

    def test_cleanup_removes_finished_jobs_at_once(self):
        # user: folders of cancelled analyses stayed; Python writes done.txt also when cancelled
        done = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90, "now": 1000}))
        running = self.M.new_job("/x/b.mp3", self.lua.table_from({"slider": 90, "now": 1000}))
        (Path(done) / "cancel.txt").write_text("", encoding="utf-8")
        (Path(done) / "done.txt").write_text("state=cancelled\n", encoding="utf-8")
        self.M.cleanup_jobs(1000 + 60)
        self.assertFalse(Path(done).exists())
        self.assertTrue(Path(running).exists())                # Python may still write into it

    def test_cleanup_forgets_vanished_folders_quietly(self):
        out = []
        self.lua.globals().print = lambda *a: out.append(" ".join(str(x) for x in a))
        job = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90, "now": 1000}))
        self.M.remove_job(job)
        out.clear()
        self.M.cleanup_jobs(1000 + 2 * 86400)
        self.assertEqual([line for line in out if "Cannot remove" in line], [])
        self.assertEqual((self.tmp / "resolve_temp" / "jobs.txt").read_text(encoding="utf-8"), "")

    def test_cleanup_removes_only_old_jobs(self):
        old = self.M.new_job("/x/a.mp3", self.lua.table_from({"slider": 90, "now": 1000}))
        new = self.M.new_job("/x/b.mp3", self.lua.table_from({"slider": 90, "now": 1000 + 86400}))
        (Path(old) / "done.txt").write_text("state=ok\n", encoding="utf-8")
        self.M.cleanup_jobs(1000 + 86400 + 10)
        self.assertFalse(Path(old).exists())
        self.assertTrue(Path(new).exists())
        self.M.cleanup_jobs(1000 + 2 * 86400 + 10)
        self.assertFalse(Path(new).exists())

    def target(self):
        clip, reason = self.M.analysis_target(self.mock.pool)
        return clip, reason

    def test_analysis_target(self):
        self.lua.execute("MOCK.selected = {}")
        self.assertEqual(self.target(), (None, "none"))
        self.lua.execute("MOCK.selected = { MOCK.song, MOCK.other }")
        self.assertEqual(self.target(), (None, "many"))
        self.lua.execute("MOCK.selected = { MOCK.song }")
        self.assertEqual(self.target(), (None, "no_path"))                    # e.g. a compound clip
        self.lua.execute("MOCK.song.filepath = '/Musik/Müller Song.wav'; MOCK.selected = { MOCK.song }")
        clip, reason = self.target()
        self.assertEqual(clip.GetName(clip), "Song")
        self.assertIsNone(reason)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(luajit21 is None, "lupa not installed")
class ProbeScriptTests(unittest.TestCase):
    def test_probe_timeline_runs_and_cleans_up(self):
        lua = luajit21.LuaRuntime(unpack_returned_tuples=True)
        out = []
        lua.globals().print = lambda *a: out.append(" ".join(str(x) for x in a))
        lua.globals().PY_READ = lambda p: Path(p).read_text(encoding="utf-8")
        lua.execute(MOCK)
        tmp = tempfile.mkdtemp()
        lua.globals().PROBE_TMP = tmp
        lua.execute("""
            MOCK.timeline = MOCK.new_timeline(25, 90000)
            local tl = MOCK.timeline
            function tl:GetStartTimecode() return "01:00:00:00" end
            local it = MOCK.timeline_item(MOCK.song, 90250, 25, 75)
            function it:GetEnd() return self.start + self.duration end
            function it:GetRightOffset() return 0 end
            function it:GetName() return "Song" end
            tl.audio[1][1] = it
            MOCK.selected = { MOCK.song }
            local project = resolve:GetProjectManager():GetCurrentProject()
            resolve.GetProjectManager = function()
              return { GetCurrentProject = function() return project end, SaveProject = function() return true end }
            end
            resolve.GetVersionString = function() return "mock" end
            Resolve = function() return resolve end
            os.getenv = function() return PROBE_TMP end
        """)
        lua.execute((ROOT / "resolve" / "tools" / "probe_timeline.lua").read_text(encoding="utf-8"))
        text = "\n".join(out)
        self.assertIn("[probe] RESULT: OK", text)
        self.assertIn("Test track and test clip removed", text)
        self.assertEqual(len(list(lua.globals().MOCK.timeline.subs.values())), 0)


@unittest.skipIf(luajit21 is None, "lupa not installed")
class RenameTransitionTests(unittest.TestCase):
    def setUp(self):
        self.lua = luajit21.LuaRuntime(unpack_returned_tuples=True)
        self.out = []
        self.lua.globals().print = lambda *a: self.out.append(" ".join(str(x) for x in a))
        self.lua.globals().PY_READ = lambda p: Path(p).read_text(encoding="utf-8")
        self.lua.execute(MOCK)
        self.tmp = Path(tempfile.mkdtemp())

    def test_old_track_name_is_replaced(self):
        M = self.lua.execute(SCRIPT)
        self.lua.execute("""
            MOCK.timeline = MOCK.new_timeline(25, 90000)
            MOCK.timeline.audio[1][1] = MOCK.timeline_item(MOCK.song, 90000, 0, 500)
            MOCK.timeline:AddTrack("subtitle")
            MOCK.timeline.subs[1].name = "BeatThis - Müller Song"
            MOCK.timeline.subs[1].items[1] = { GetStart = function() return 90010 end, last = 90010 }
        """)
        path = self.tmp / "Müller Song_resolve_markers.json"
        path.write_text(json.dumps(resolve_marker_data(sample_result()), ensure_ascii=False), encoding="utf-8")
        ok, msg = M.apply(str(path))
        self.assertTrue(ok, msg)
        names = [t.name for t in self.lua.globals().MOCK.timeline.subs.values()]
        self.assertEqual(names, ["BeatAnalyzer - Müller Song"])
        self.assertIn("(old track replaced)", msg)

    def test_transition_script_starts_the_new_script(self):
        # Both files in one folder, as in Resolve's Scripts/Utility; dofile gives the stub its own path
        for name in ("BeatAnalyzer_Markers.lua", "BeatThis_Markers.lua"):
            (self.tmp / name).write_text((ROOT / "resolve" / name).read_text(encoding="utf-8"), encoding="utf-8")
        self.lua.execute("BEATTHIS_NO_RUN = nil")
        self.lua.globals().STUB = str(self.tmp / "BeatThis_Markers.lua")
        self.lua.execute("dofile(STUB)")
        text = "\n".join(self.out)
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertIn(f"[BeatAnalyzer] BeatAnalyzer_Markers {version}", text)
        self.assertIn("No window available.", text)     # main() ran; no window without Resolve
        self.assertNotIn("Not found or not started", text)
