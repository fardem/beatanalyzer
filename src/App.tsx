import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { Activity, AlertTriangle, AudioLines, Layers, ListOrdered, PlayCircle, RotateCcw, Settings, TrendingUp } from 'lucide-react';
import { AnalysisModel, AnalysisResult, BeatItem, PlaybackSpeed } from './types/analyzer';
import { analyzeAudioFile, LocalizedError, ServerGoneError } from './utils/audioAnalyzer';
import { useI18n } from './i18n';
import { BeatPlayer } from './utils/audioPlayer';
import { BackendHealth, getBackendHealth } from './utils/localBackend';
import { Header } from './components/Header';
import { UploadZone } from './components/UploadZone';
import { MetricsCards } from './components/MetricsCards';
import { WaveformBeatVisualizer } from './components/WaveformBeatVisualizer';
import { PlayerControls } from './components/PlayerControls';
import { BeatEvidenceLab } from './components/BeatEvidenceLab';
import { TempoPanel, TempoRangeLabel } from './components/TempoPanel';
import { LiveSpectrumSource } from './components/LiveSpectrum';
import { StructureLivePanel } from './components/StructureLivePanel';
import { PanelDrag, PanelShell } from './components/PanelShell';
import { DiagramInfoTooltip } from './components/DiagramInfoTooltip';
import {
  defaultLayout,
  isDefaultLayout,
  loadLayout,
  movePanel,
  movePanelBy,
  PanelId,
  PanelLayout,
  saveLayout,
} from './utils/panelLayout';
import { hasTempo, hasTempoDrift } from './utils/beatStats';
import { barFeatures, computeSongStructure, stepBeat } from './utils/songStructure';
import { CueMark, placeCues } from './utils/cues';
import { findWork, putWork, removeWork, SavedWork } from './utils/savedWork';
import { isUndoKey, shortcutsOff, stepKey } from './utils/keyboard';
import { BeatTable } from './components/BeatTable';
import { applyGridOps, GridOp, opsFromBeatEdit } from './utils/beatTransforms';
import { loadPrefs, savePrefs, toProtect, toSlider } from './utils/prefs';
import { FileDrop } from './components/FileDrop';
import { ExportModal } from './components/ExportModal';
import { ModelInfoModal } from './components/ModelInfoModal';
import { LocalSetupModal } from './components/LocalSetupModal';
import { NonCommercialNoticeModal } from './components/NonCommercialNoticeModal';

export default function App() {
  const { t, lang } = useI18n();
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const resultRef = useRef<AnalysisResult | null>(null);
  resultRef.current = result;
  const [selectedModel, setSelectedModel] = useState<AnalysisModel>('beat_this');
  const [mdConfirmedInSession, setMdConfirmedInSession] = useState<boolean>(false);
  const [showMdSetupModal, setShowMdSetupModal] = useState<boolean>(false);
  const [backendHealth, setBackendHealth] = useState<BackendHealth | null | undefined>(undefined);   // undefined: not asked yet
  const [startedAt, setStartedAt] = useState<number | null>(null);   // start of the running analysis; null: none runs
  const runRef = useRef<AbortController | null>(null);
  const [stage, setStage] = useState<{ key: string; params?: Record<string, string | number> }>({ key: '' });
  const stageText = stage.key ? t(stage.key, stage.params) : '';
  const [error, setError] = useState<string | null>(null);
  const [serverGone, setServerGone] = useState<boolean>(false);   // the last analysis failed for lack of a server: offer a choice
  // the decoded audio, for a detailed waveform (the peaks in the result are too coarse when zoomed in)
  const [audioBuffer, setAudioBuffer] = useState<AudioBuffer | null>(null);
  const [prefs] = useState(loadPrefs);   // as left the last time
  const [smoothBars, setSmoothBars] = useState<boolean>(prefs.smoothing > 0);
  const [protect, setProtect] = useState<number>(prefs.smoothing > 0 ? toProtect(prefs.smoothing) : 0.95); // protection of clear "1"s; 0.95 = "Glätten" 90 %
  const smoothing = smoothBars ? Math.max(1, toSlider(protect)) : 0;
  // analysis result as the server gave it, and the grid corrections on top of it (see commitGrid)
  const baseRef = useRef<AnalysisResult | null>(null);
  const [gridOps, setGridOps] = useState<GridOp[]>([]);
  const gridOpsRef = useRef<GridOp[]>([]);
  const lastAudioRef = useRef<AudioBuffer | null>(null);
  const lastFileRef = useRef<{ file: File | Blob; name: string } | null>(null);

  // Playback state
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [currentTime, setCurrentTime] = useState<number>(0);
  const [activeBeat, setActiveBeat] = useState<BeatItem | null>(null);
  const [playbackSpeed, setPlaybackSpeed] = useState<PlaybackSpeed>(prefs.speed);
  const [metronomeEnabled, setMetronomeEnabled] = useState<boolean>(prefs.clickOn);
  const [metronomeVolume, setMetronomeVolume] = useState<number>(prefs.clickVolume);
  const [musicVolume, setMusicVolume] = useState<number>(prefs.songVolume);
  useEffect(() => {
    savePrefs({ smoothing, songVolume: musicVolume, clickVolume: metronomeVolume, clickOn: metronomeEnabled, speed: playbackSpeed });
  }, [smoothing, musicVolume, metronomeVolume, metronomeEnabled, playbackSpeed]);
  const [songMuted, setSongMuted] = useState<boolean>(false);
  // loop: off, the section the waveform shows at the click, or the whole song
  const [loopMode, setLoopMode] = useState<'off' | 'view' | 'song'>('off');
  const [loopRange, setLoopRange] = useState<{ start: number; end: number } | null>(null);
  const [viewRange, setViewRange] = useState<{ start: number; end: number } | null>(null);
  const viewRef = useRef<{ start: number; end: number } | null>(null);
  const loopModeRef = useRef<'off' | 'view' | 'song'>('off');
  const loopTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // panel layout (order, folded) and drag state
  const [layout, setLayout] = useState<PanelLayout>(loadLayout);
  const updateLayout = useCallback((fn: (l: PanelLayout) => PanelLayout) => {
    setLayout((prev) => {
      const next = fn(prev);
      saveLayout(next);
      return next;
    });
  }, []);
  const [dragging, setDragging] = useState<PanelId | null>(null);
  const [dragOver, setDragOver] = useState<{ id: PanelId; place: 'before' | 'after' } | null>(null);
  const dragOverRef = useRef(dragOver);
  dragOverRef.current = dragOver;

  // cue marks set while listening (key M), kept where the key was pressed; the beat is only looked up for the display,
  // so undoing a grid correction puts them back; cleared with a new song
  const [cueMarks, setCueMarks] = useState<CueMark[]>([]);
  const cues = useMemo(() => (result ? placeCues(cueMarks, result.beats) : []), [cueMarks, result]);

  // corrections and cues are saved in this browser, one entry per visit (visit: start time, the id of the entry);
  // offer: saved work of an earlier visit to this song
  const [song, setSong] = useState<{ id: string; visit: number } | null>(null);
  const [offer, setOffer] = useState<SavedWork | null>(null);
  const workRef = useRef<SavedWork | null>(null);   // the work of this visit
  useEffect(() => {
    const engine = resultRef.current?.engineInfo?.id;
    if (!song || !engine) return;
    const work = { id: song.visit, song: song.id, engine, smooth: smoothBars, protect, savedAt: Date.now(), ops: gridOps, cues: cueMarks };
    workRef.current = work;
    putWork(work);
  }, [song, gridOps, cueMarks, smoothBars, protect]);

  // short message at the bottom, with "Undo" when something was removed
  const [notice, setNotice] = useState<{ text: string; undo?: () => void } | null>(null);
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), 10000);
    return () => clearTimeout(timer);
  }, [notice]);

  // Modals
  const [showExportModal, setShowExportModal] = useState<boolean>(false);
  const [showModelInfoModal, setShowModelInfoModal] = useState<boolean>(false);
  const [showLocalSetupModal, setShowLocalSetupModal] = useState<boolean>(false);

  // Audio player ref
  const playerRef = useRef<BeatPlayer | null>(null);

  useEffect(() => {
    const player = new BeatPlayer();
    playerRef.current = player;
    player.setMusicVolume(prefs.songVolume);
    player.setMetronomeVolume(prefs.clickVolume);
    player.setMetronomeEnabled(prefs.clickOn);
    player.setPlaybackRate(prefs.speed);

    player.onTimeUpdate = (time) => {
      setCurrentTime(time);
    };

    player.onBeatTrigger = (beat) => {
      setActiveBeat(beat);
    };

    player.onEnded = () => {
      setIsPlaying(false);
      setCurrentTime(0);
      setActiveBeat(null);
    };

    return () => {
      player.destroy();
      playerRef.current = null;
    };
  }, [prefs]);

  // the server may start or stop while the page is open: ask at the start and whenever the user comes back to the tab
  const askServer = useCallback(() => {
    getBackendHealth().then(setBackendHealth);
  }, []);
  useEffect(() => {
    askServer();
    window.addEventListener('focus', askServer);
    return () => window.removeEventListener('focus', askServer);
  }, [askServer]);

  const handleCancel = useCallback(() => {
    runRef.current?.abort();
    runRef.current = null;
    setStartedAt(null);
  }, []);

  // true: the result is shown; false: failed or cancelled.
  // reanalysis: the same file once more with other smoothing settings (decoded audio reused);
  // browser: the rough analysis without the server; ops: these corrections instead of the present ones
  const handleFileSelected = async (
    file: File | Blob,
    name: string,
    opts: {
      smooth?: boolean;
      protect?: number;
      reanalysis?: boolean;
      model?: AnalysisModel;
      browser?: boolean;
      ops?: GridOp[];
    } = {}
  ): Promise<boolean> => {
    const smooth = opts.smooth ?? smoothBars;
    const protectValue = opts.protect ?? protect;
    const activeModel = opts.model ?? selectedModel;
    if (opts.reanalysis) handleCancel();
    else {
      handleReset();
      lastAudioRef.current = null;
    }
    const run = new AbortController();
    runRef.current = run;
    lastFileRef.current = { file, name };
    try {
      setError(null);
      setServerGone(false);
      setStartedAt(Date.now());

      const { result: analysisResult, audioBuffer, songId } = await analyzeAudioFile(
        file,
        name,
        (key, params) => setStage({ key, params }),
        {
          smoothBars: smooth,
          browser: opts.browser,
          onServer: setBackendHealth,
          protect: protectValue,
          audioBuffer: opts.reanalysis ? lastAudioRef.current ?? undefined : undefined,
          model: activeModel,
          signal: run.signal,
        }
      );

      lastAudioRef.current = audioBuffer;
      setAudioBuffer(audioBuffer);
      // a re-analysis (smoothing) keeps the corrections; a new file starts without
      const ops = opts.ops ?? (opts.reanalysis ? gridOpsRef.current : []);
      const shown = applyGridOps(analysisResult, ops);
      // another grid gets a new entry, the old one stays
      const engine = analysisResult.engineInfo?.id;
      if (!opts.reanalysis || engine !== baseRef.current?.engineInfo?.id) {
        const id = opts.reanalysis ? song?.id : songId;
        setSong(id ? { id, visit: Date.now() } : null);
        setOffer(id && engine ? findWork(id, engine) : null);
      }
      baseRef.current = analysisResult;
      gridOpsRef.current = ops;
      setGridOps(ops);
      setResult(shown);
      setSmoothBars(smooth); // only now: a failed re-analysis leaves box and slider as they were
      setProtect(protectValue);
      if (opts.reanalysis) {
        playerRef.current?.updateBeats(shown.beats);
        setActiveBeat((prev) => shown.beats.find((b) => b.time === prev?.time) ?? null);   // same beat, new bar number
      } else {
        playerRef.current?.loadBuffer(audioBuffer, shown.beats);
      }
      return true;
    } catch (err: unknown) {
      if (run.signal.aborted) return false;
      console.error('Analysis error:', err);
      const msg =
        err instanceof LocalizedError ? t(err.key, err.params) : err instanceof Error ? err.message : t('web.error.unexpected');
      setError(msg);
      // the number tile only has room for the beginning of it; a browser result shows it in its own bar
      if (opts.reanalysis && baseRef.current?.engineInfo?.id !== 'browser') {
        setNotice({ text: t('web.metrics.reanalysis_failed', { message: msg }) });
      }
      if (err instanceof ServerGoneError) {
        setBackendHealth(null);
        setServerGone(!opts.reanalysis);
      }
      return false;
    } finally {
      if (runRef.current === run) {
        runRef.current = null;
        setStartedAt(null);
      }
    }
  };

  const handlePlay = useCallback(() => {
    if (!playerRef.current || !result) return;
    playerRef.current.play();
    setIsPlaying(true);
  }, [result]);

  const handlePause = useCallback(() => {
    if (!playerRef.current) return;
    playerRef.current.pause();
    setIsPlaying(false);
  }, []);

  const applyLoop = useCallback((mode: 'off' | 'view' | 'song', range: { start: number; end: number } | null) => {
    loopModeRef.current = mode;
    setLoopMode(mode);
    setLoopRange(range);
    playerRef.current?.setLoop(range);
  }, []);

  const handleSeek = useCallback((targetTime: number) => {
    if (!playerRef.current) return;
    // a jump out of the looped section ends the loop
    if (loopRange && loopMode === 'view' && (targetTime < loopRange.start || targetTime >= loopRange.end)) {
      applyLoop('off', null);
    }
    playerRef.current.seek(targetTime);
    setCurrentTime(targetTime);
  }, [loopRange, loopMode, applyLoop]);

  // beat table and double-click on the blue frame: play from here (the jump first: it may end the loop)
  const handlePlayFrom = useCallback((time: number) => {
    handleSeek(time);
    handlePlay();
  }, [handleSeek, handlePlay]);

  // off -> section of the waveform (skipped when it shows the whole song) -> whole song -> off
  const handleCycleLoop = useCallback(() => {
    if (!result) return;
    const dur = result.metadata.duration;
    const view = viewRef.current;
    const viewIsPart = view !== null && view.end - view.start < dur - 0.05;
    if (loopMode === 'off' && viewIsPart && view) applyLoop('view', { start: view.start, end: view.end });
    else if (loopMode !== 'song' && !(loopMode === 'off' && viewIsPart)) applyLoop('song', { start: 0, end: dur });
    else applyLoop('off', null);
  }, [result, loopMode, applyLoop]);

  // the blue frame moved or the zoom changed: with the loop "section" its left edge is the start, its right edge the
  // end (wish of the user, test 0.2.8); applied when the frame rests for a moment, not at every step of a drag
  const handleViewChange = useCallback((start: number, end: number) => {
    viewRef.current = { start, end };
    setViewRange((prev) =>
      prev && Math.abs(prev.start - start) < 1e-6 && Math.abs(prev.end - end) < 1e-6
        ? prev
        : { start, end }
    );
    if (loopModeRef.current !== 'view') return;
    if (loopTimerRef.current) clearTimeout(loopTimerRef.current);
    loopTimerRef.current = setTimeout(() => {
      if (loopModeRef.current === 'view') applyLoop('view', { start, end });
    }, 150);
  }, [applyLoop]);

  const handleToggleSongMuted = useCallback(() => {
    setSongMuted((prev) => {
      playerRef.current?.setSongMuted(!prev);
      return !prev;
    });
  }, []);

  const handleSetMusicVolume = useCallback((vol: number) => {
    setMusicVolume(vol);
    playerRef.current?.setMusicVolume(vol);
  }, []);

  const handleSetSpeed = useCallback((speed: PlaybackSpeed) => {
    setPlaybackSpeed(speed);
    if (playerRef.current) {
      playerRef.current.setPlaybackRate(speed);
    }
  }, []);

  const handleToggleMetronome = useCallback(() => {
    setMetronomeEnabled((prev) => {
      const next = !prev;
      playerRef.current?.setMetronomeEnabled(next);
      return next;
    });
  }, []);

  const handleSetMetronomeVolume = useCallback((vol: number) => {
    setMetronomeVolume(vol);
    playerRef.current?.setMetronomeVolume(vol);
  }, []);

  // Grid corrections are kept as steps (GridOp) on top of the analysis result (baseRef): undo drops the last step,
  // a re-analysis with other smoothing applies the same steps to the new result (before, every correction was
  // lost silently when the smoothing slider moved).
  const commitGrid = useCallback((ops: GridOp[]) => {
    const base = baseRef.current;
    if (!base) return;
    const next = applyGridOps(base, ops);
    gridOpsRef.current = ops;
    setGridOps(ops);
    setNotice(null);   // its "Undo" would take this correction back
    setResult(next);
    playerRef.current?.updateBeats(next.beats);
  }, []);

  const handleUpdateBeats = useCallback(
    (updatedBeats: BeatItem[]) => {
      const current = resultRef.current;
      if (!current) return;
      const ops = opsFromBeatEdit(current.beats, updatedBeats);
      if (ops.length > 0) commitGrid([...gridOpsRef.current, ...ops]);
    },
    [commitGrid]
  );

  // fix buttons and the suggestion add steps (with a range when only the section is fixed)
  const handleApplyOps = useCallback((ops: GridOp[]) => commitGrid([...gridOpsRef.current, ...ops]), [commitGrid]);
  const handleUndoGrid = useCallback(() => commitGrid(gridOpsRef.current.slice(0, -1)), [commitGrid]);
  const handleResetGrid = () => {
    const ops = gridOpsRef.current;
    commitGrid([]);
    setNotice({ text: t('web.work.grid_reset', { n: ops.length }), undo: () => commitGrid(ops) });
  };

  // live spectrum of the player for the expert view ("Live"); stable object, reads the player at call time
  const liveSource = useMemo<LiveSpectrumSource>(
    () => ({
      read: (target) => playerRef.current?.readFrequencyData(target) ?? false,
      config: () =>
        playerRef.current?.getSpectrumConfig() ?? { binCount: 2048, sampleRate: 44100, minDecibels: -85, maxDecibels: -10 },
    }),
    []
  );

  // song structure: harmony, sound colour and level per bar, section changes on a "1"; follows grid corrections
  const structure = useMemo(() => {
    if (!result || !audioBuffer) return null;
    const features = barFeatures(audioBuffer, result.beats);
    return features ? computeSongStructure(features, result.metadata.duration) : null;
  }, [result, audioBuffer]);

  // a cue goes on the nearest beat (Shift: the nearest "1"); a second cue on the same beat is ignored
  const handleAddCue = useCallback((downbeat: boolean) => {
    const r = resultRef.current;
    if (!r) return;
    setNotice(null);   // its "Undo" would remove this cue
    const mark = { time: playerRef.current?.getCurrentTime() ?? 0, downbeat };
    setCueMarks((prev) =>
      placeCues([...prev, mark], r.beats).length > placeCues(prev, r.beats).length ? [...prev, mark] : prev
    );
  }, []);
  const handleClearCues = () => {
    const marks = cueMarks;
    setCueMarks([]);
    setNotice({ text: t('web.work.cues_cleared', { n: cues.length }), undo: () => setCueMarks(marks) });
  };

  const handleTakeWork = async () => {
    if (!offer || !song || !lastFileRef.current) return;
    const { file, name } = lastFileRef.current;
    const model = offer.engine === 'beat_this' || offer.engine === 'md_beat_this' ? offer.engine : null;
    if (model && (offer.smooth !== smoothBars || offer.protect !== protect)) {   // the steps fit the bars of this smoothing
      const done = await handleFileSelected(file, name, { reanalysis: true, smooth: offer.smooth, protect: offer.protect, model });
      if (!done || baseRef.current?.engineInfo?.id !== offer.engine) return;   // failed, or librosa stood in: the entry stays
    }
    setSong({ ...song, visit: offer.id });   // the visit goes on in its entry
    commitGrid(offer.ops);
    setCueMarks(offer.cues);
    const own = workRef.current;
    const swap = own !== null && own.ops.length + own.cues.length > 0;
    setOffer(swap ? own : null);   // what this visit had is offered in turn, so nothing seems lost
    if (swap) setNotice({ text: t('web.work.taken_swap') });
  };
  const handleDiscardWork = () => {
    const engine = result?.engineInfo?.id;
    if (!offer || !song || !engine) return;
    removeWork(offer.id);
    setOffer(findWork(song.id, engine, song.visit));   // the next older one
    setNotice({
      text: t('web.work.discarded'),
      undo: () => {
        putWork(offer);
        setOffer(offer);
      },
    });
  };

  // arrow keys: to the beat (or "1") before or after the playhead; table and display follow also while paused
  const handleStep = useCallback((dir: -1 | 1, downbeat: boolean) => {
    const r = resultRef.current;
    if (!r) return;
    const beat = stepBeat(r.beats, playerRef.current?.getCurrentTime() ?? 0, dir, downbeat, isPlaying);
    if (!beat) return;
    handleSeek(beat.time);
    setActiveBeat(beat);
  }, [handleSeek, isPlaying]);

  useEffect(() => {
    if (!result) return;
    const onKey = (e: KeyboardEvent) => {
      if (shortcutsOff(e.target)) return;
      const step = stepKey(e);
      if (step) {
        e.preventDefault();
        handleStep(step.dir, step.downbeat);
        return;
      }
      if (isUndoKey(e)) {
        if (gridOpsRef.current.length === 0) return;
        e.preventDefault();
        handleUndoGrid();
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.code === 'Space') {
        e.preventDefault();
        if (isPlaying) handlePause();
        else handlePlay();
      } else if (e.code === 'KeyM') {
        e.preventDefault();
        handleAddCue(e.shiftKey);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [handleAddCue, handlePause, handlePlay, handleStep, handleUndoGrid, isPlaying, result]);

  const markerExtras = useMemo(
    () => ({
      cues: cues.map((c) => c.time),
      sections: (structure?.sections ?? [])
        .filter((x) => x.kind !== 'start')
        .map((x) => ({ time: x.time, kind: x.kind as 'up' | 'down' | 'change', delta: x.delta, label: x.label })),
    }),
    [cues, structure]
  );

  const panelDrag: PanelDrag = useMemo(
    () => ({
      dragging,
      over: dragOver,
      start: (id) => setDragging(id),
      hover: (id, place) =>
        setDragOver((prev) => (prev && prev.id === id && prev.place === place ? prev : { id, place })),
      drop: () => {
        const over = dragOverRef.current;
        if (dragging && over) updateLayout((l) => ({ ...l, order: movePanel(l.order, dragging, over.id, over.place) }));
        setDragging(null);
        setDragOver(null);
      },
      end: () => {
        setDragging(null);
        setDragOver(null);
      },
      moveBy: (id, delta) => updateLayout((l) => ({ ...l, order: movePanelBy(l.order, id, delta) })),
    }),
    [dragging, dragOver, updateLayout]
  );

  const tempoDrift = useMemo(() => (result ? hasTempoDrift(result) : false), [result]);
  const isCollapsed = (id: PanelId) => layout.collapsed[id] ?? (id === 'tempo' ? !tempoDrift : false);
  const toggleCollapsed = (id: PanelId) =>
    updateLayout((l) => ({ ...l, collapsed: { ...l.collapsed, [id]: !isCollapsed(id) } }));

  const handleReset = useCallback(() => {
    handleCancel();
    applyLoop('off', null);
    playerRef.current?.stop();
    setIsPlaying(false);
    setCurrentTime(0);
    setActiveBeat(null);
    setViewRange(null);
    setCueMarks([]);
    setSong(null);
    setOffer(null);
    setNotice(null);
    baseRef.current = null;
    gridOpsRef.current = [];
    setGridOps([]);
    setResult(null);
    setError(null);
    setServerGone(false);
    askServer();
  }, [applyLoop, askServer, handleCancel]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col selection:bg-cyan-500 selection:text-slate-950 font-sans">
      {/* Header */}
      <Header
        result={result}
        selectedModel={selectedModel}
        serverEngine={backendHealth && (backendHealth.models?.[selectedModel] ?? backendHealth.engineInfo ?? null)}
        serverVersion={backendHealth?.version}
        onAskServer={askServer}
        onReset={handleReset}
        onOpenExport={() => setShowExportModal(true)}
        onOpenModelInfo={() => setShowModelInfoModal(true)}
        onOpenLocalSetup={() => setShowLocalSetupModal(true)}
      />

      {/* Main Content Area */}
      <main className="flex-1 max-w-[1900px] w-full mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        {!result ? (
          <UploadZone
            onFileSelected={handleFileSelected}
            startedAt={startedAt}
            onCancel={handleCancel}
            stageText={stageText}
            error={error}
            selectedModel={selectedModel}
            onSelectModel={(model) => {
              if (model === 'md_beat_this' && !mdConfirmedInSession) {
                setShowMdSetupModal(true);
                return;
              }
              setSelectedModel(model);
            }}
            onOpenMdSetup={() => setShowMdSetupModal(true)}
            smoothing={smoothing}
            onChangeSmoothing={(value) => {
              setSmoothBars(value > 0);
              if (value > 0) setProtect(toProtect(value));
            }}
            backendHealth={backendHealth}
            onRetry={
              serverGone && lastFileRef.current
                ? (browser) => handleFileSelected(lastFileRef.current!.file, lastFileRef.current!.name, { browser })
                : null
            }
          />
        ) : (
          <div className="space-y-6 animate-in fade-in duration-300">
            {result.engineInfo?.id === 'browser' ? (
              <div className="px-3.5 py-2 rounded-xl bg-amber-950/35 border border-amber-600/60 text-xs flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 min-w-0">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  <p className="text-amber-200 font-medium">{startedAt !== null ? stageText : error ?? t('web.app.browser_active')}</p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    if (startedAt !== null) handleCancel();
                    else handleFileSelected(lastFileRef.current!.file, lastFileRef.current!.name, { reanalysis: true, ops: [] });
                  }}
                  className="text-[12px] font-semibold text-amber-300 hover:text-amber-200 underline underline-offset-2 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 rounded"
                >
                  {t(startedAt !== null ? 'web.common.cancel' : 'web.app.browser_redo')}
                </button>
              </div>
            ) : result.selectedModel === 'md_beat_this' && (
              <div className="px-3.5 py-2 rounded-xl bg-amber-950/35 border border-amber-600/60 text-xs flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 min-w-0">
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  <p className="text-amber-200 font-medium truncate">
                    {result.engineInfo?.id === 'librosa'
                      ? t('web.app.md_fallback', { engine: result.engine ?? '' })
                      : t('web.app.md_active')}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setShowMdSetupModal(true)}
                  className="inline-flex items-center gap-1 text-[12px] font-semibold text-amber-300 hover:text-amber-200 underline underline-offset-2 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 rounded"
                >
                  <Settings className="w-3 h-3" />
                  <span>{t('web.app.setup')}</span>
                </button>
              </div>
            )}

            {offer && (
              <div className="px-3.5 py-2 rounded-xl bg-cyan-950/35 border border-cyan-700/60 text-xs flex items-center justify-between gap-3">
                <p className="text-cyan-200 font-medium">
                  {t(offer.engine === result.engineInfo?.id ? 'web.work.offer' : 'web.work.other_model', {
                    date: new Date(offer.savedAt).toLocaleString(lang, { dateStyle: 'medium', timeStyle: 'short' }),
                    model: offer.engine,
                    ops: offer.ops.length,
                    cues: offer.cues.length,
                  })}
                </p>
                <div className="flex gap-2 shrink-0">
                  {offer.engine === result.engineInfo?.id && (
                    <button
                      type="button"
                      disabled={startedAt !== null}
                      onClick={handleTakeWork}
                      className="px-2.5 py-1 rounded-md bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold cursor-pointer disabled:opacity-50"
                    >
                      {t('web.work.take')}
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={startedAt !== null}
                    onClick={handleDiscardWork}
                    className="px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 cursor-pointer disabled:opacity-50"
                  >
                    {t('web.work.discard')}
                  </button>
                </div>
              </div>
            )}

            {!hasTempo(result.beats) && (
              <div role="status" className="px-3.5 py-2 rounded-xl bg-amber-950/35 border border-amber-600/60 text-xs flex items-center gap-2">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                <p className="text-amber-200 font-medium">{t('web.metrics.no_beats')}</p>
              </div>
            )}

            {/* 1. Metrics & Key Stats */}
            <MetricsCards
              result={result}
              smoothBars={smoothBars}
              protect={protect}
              busyText={startedAt !== null ? stageText : null}
              onCancel={handleCancel}
              error={error}
              onChangeSmoothing={(smooth, value) => {
                // the same file once more with other smoothing; one analysis at a time
                if (lastFileRef.current && startedAt === null) {
                  handleFileSelected(lastFileRef.current.file, lastFileRef.current.name, {
                    smooth,
                    protect: value,
                    reanalysis: true,
                    model: result.selectedModel ?? selectedModel,
                  });
                }
              }}
            />

            {/* panels below the number tiles: foldable, order by drag (grip) – own view per user */}
            {layout.order.map((id) => {
              const common = {
                id,
                collapsed: isCollapsed(id),
                onToggle: () => toggleCollapsed(id),
                drag: panelDrag,
              };
              switch (id) {
                case 'waveform':
                  return (
                    <PanelShell
                      key={id}
                      {...common}
                      title={t('web.wave.title')}
                      icon={<AudioLines className="text-cyan-400" />}
                      help={
                        <DiagramInfoTooltip
                          buttonLabel={t('web.wave.help_label')}
                          help={{
                            title: t('web.wave.title'),
                            summary: t('web.wave.help_summary'),
                            items: [
                              { color: 'rose', text: t('web.wave.help_item1') },
                              { color: 'amber', text: t('web.wave.help_item2') },
                              { color: 'cyan', text: t('web.wave.help_item3') },
                            ],
                            actionTip: t('web.wave.help_tip'),
                          }}
                        />
                      }
                    >
                      <WaveformBeatVisualizer
                        result={result}
                        audioBuffer={audioBuffer}
                        cues={cues}
                        loopRange={loopRange}
                        onViewChange={handleViewChange}
                        followPlayhead={loopMode !== 'view'}
                        currentTime={currentTime}
                        onSeek={handleSeek}
                        activeBeat={activeBeat}
                        onEditBeat={(op) => handleApplyOps([op])}
                        onPlayFrom={handlePlayFrom}
                      />
                    </PanelShell>
                  );
                case 'player':
                  return (
                    <PanelShell
                      key={id}
                      {...common}
                      title={t('web.layout.player')}
                      icon={<PlayCircle className="text-indigo-400" />}
                      help={
                        <DiagramInfoTooltip
                          buttonLabel={t('web.player.keys_title')}
                          help={{
                            title: t('web.player.keys_title'),
                            summary: t('web.player.keys_summary'),
                            items: [
                              { color: 'indigo', text: t('web.player.keys_play') },
                              { color: 'cyan', text: t('web.player.keys_step') },
                              { color: 'yellow', text: t('web.player.keys_cue') },
                              { color: 'amber', text: t('web.player.keys_undo') },
                            ],
                            actionTip: t('web.player.keys_tip'),
                          }}
                        />
                      }
                    >
                      <PlayerControls
                        isPlaying={isPlaying}
                        currentTime={currentTime}
                        duration={result.metadata.duration}
                        activeBeat={activeBeat}
                        playbackSpeed={playbackSpeed}
                        metronomeEnabled={metronomeEnabled}
                        metronomeVolume={metronomeVolume}
                        globalBpm={hasTempo(result.beats) ? result.globalBpm : null}
                        onPlay={handlePlay}
                        onPause={handlePause}
                        onSeek={handleSeek}
                        onSetPlaybackSpeed={handleSetSpeed}
                        onToggleMetronome={handleToggleMetronome}
                        onSetMetronomeVolume={handleSetMetronomeVolume}
                        musicVolume={musicVolume}
                        onSetMusicVolume={handleSetMusicVolume}
                        songMuted={songMuted}
                        onToggleSongMuted={handleToggleSongMuted}
                        loopMode={loopMode}
                        onCycleLoop={handleCycleLoop}
                      />
                    </PanelShell>
                  );
                case 'structure':
                  return (
                    <PanelShell
                      key={id}
                      {...common}
                      title={t('web.structure.title')}
                      icon={<Activity className="text-emerald-400" />}
                      extra={
                        <span className="text-[12px] text-slate-400 truncate hidden sm:inline">
                          {t('web.structure.subtitle')}
                        </span>
                      }
                    >
                      <StructureLivePanel
                        result={result}
                        structure={structure}
                        currentTime={currentTime}
                        isPlaying={isPlaying}
                        onSeek={handleSeek}
                        liveSource={liveSource}
                        cues={cues}
                        onAddCue={handleAddCue}
                        onRemoveCue={(i) => setCueMarks((prev) => prev.filter((m) => !cues[i].marks.includes(m)))}
                        onClearCues={handleClearCues}
                      />
                    </PanelShell>
                  );
                case 'evidence':
                  return (
                    <PanelShell
                      key={id}
                      {...common}
                      title={t('web.evidence.title')}
                      icon={<Layers className="text-emerald-400" />}
                      extra={
                        <span className="text-[12px] text-slate-400 truncate hidden sm:inline">
                          {t('web.evidence.subtitle')}
                        </span>
                      }
                    >
                      <BeatEvidenceLab
                        result={result}
                        audioBuffer={audioBuffer}
                        currentTime={currentTime}
                        viewRange={viewRange}
                        onSeek={handleSeek}
                        onApplyOps={handleApplyOps}
                        onUndoGrid={handleUndoGrid}
                        onResetGrid={handleResetGrid}
                        canUndoGrid={gridOps.length > 0}
                        canResetGrid={gridOps.length > 0}
                        correctionCount={gridOps.length}
                      />
                    </PanelShell>
                  );
                case 'tempo':
                  return (
                    <PanelShell
                      key={id}
                      {...common}
                      title={t('web.tempo.title')}
                      icon={<TrendingUp className="text-indigo-400" />}
                      extra={<TempoRangeLabel result={result} />}
                    >
                      <TempoPanel result={result} currentTime={currentTime} onSeek={handleSeek} />
                    </PanelShell>
                  );
                case 'table':
                  return (
                    <PanelShell key={id} {...common} title={t('web.layout.table')} icon={<ListOrdered className="text-cyan-400" />}>
                      <BeatTable
                        result={result}
                        currentTime={currentTime}
                        onPlayFrom={handlePlayFrom}
                        onUpdateBeats={handleUpdateBeats}
                        onEditBeat={(op) => handleApplyOps([op])}
                        onUndoGrid={handleUndoGrid}
                        onResetGrid={handleResetGrid}
                        correctionCount={gridOps.length}
                      />
                    </PanelShell>
                  );
                default:
                  return null;
              }
            })}

            {!isDefaultLayout(layout) && (
              <div className="flex justify-end -mt-2">
                <button
                  type="button"
                  onClick={() => updateLayout(() => defaultLayout())}
                  title={t('web.layout.reset_tip')}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[12px] text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
                >
                  <RotateCcw className="w-3 h-3" />
                  {t('web.layout.reset')}
                </button>
              </div>
            )}
          </div>
        )}
      </main>

      <FileDrop
        hint={song ? t('web.drop.saved') : null}
        onFile={(file) => handleFileSelected(file, file.name)}
        onRefused={(file) => setNotice({ text: t('web.drop.no_audio', { file }) })}
      />

      {/* Footer */}
      <footer className="border-t border-slate-800/80 bg-slate-950/80 py-4 px-6 text-center text-xs text-slate-500">
        <p>
          BeatAnalyzer • {t('web.app.footer_inspired')}{' '}
          <a
            href="https://github.com/CPJKU/beat_this"
            target="_blank"
            rel="noopener noreferrer"
            className="text-cyan-400 hover:underline font-medium"
          >
            CPJKU/beat_this
          </a>{' '}
          (Johannes Kepler Universität Linz) • {t('web.app.footer_formats')}
        </p>
      </footer>

      {notice && (
        <div
          role="status"
          className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 max-w-[90vw] px-4 py-2.5 rounded-xl bg-slate-800 border border-slate-600 shadow-2xl text-sm text-slate-100 flex items-center gap-4"
        >
          <span>{notice.text}</span>
          {notice.undo && (
            <button
              type="button"
              onClick={() => {
                notice.undo!();
                setNotice(null);
              }}
              className="shrink-0 font-semibold text-cyan-300 hover:text-cyan-200 cursor-pointer"
            >
              {t('web.work.undo')}
            </button>
          )}
        </div>
      )}

      {/* Modals */}
      {showExportModal && result && (
        <ExportModal result={result} markerExtras={markerExtras} onClose={() => setShowExportModal(false)} />
      )}

      {showModelInfoModal && (
        <ModelInfoModal onClose={() => setShowModelInfoModal(false)} />
      )}

      {showLocalSetupModal && (
        <LocalSetupModal
          backendHealth={backendHealth ?? null}
          onHealthUpdated={setBackendHealth}
          onClose={() => setShowLocalSetupModal(false)}
        />
      )}

      {showMdSetupModal && (
        <NonCommercialNoticeModal
          backendHealth={backendHealth ?? null}
          isInstalled={Boolean(backendHealth?.md_beat_this_installed)}
          alreadyConfirmed={mdConfirmedInSession}
          onConfirm={() => {
            setMdConfirmedInSession(true);
            setSelectedModel('md_beat_this');
            setShowMdSetupModal(false);
          }}
          onCancel={() => {
            setShowMdSetupModal(false);
          }}
        />
      )}
    </div>
  );
}
