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
import { CueMark, StructureLivePanel } from './components/StructureLivePanel';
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
import { hasTempoDrift } from './utils/beatStats';
import { barFeatures, computeSongStructure, nearestBeatIndex } from './utils/songStructure';
import { isTextField } from './utils/keyboard';
import { BeatTable } from './components/BeatTable';
import { applyGridOps, GridOp, opsFromBeatEdit } from './utils/beatTransforms';
import { ExportModal } from './components/ExportModal';
import { ModelInfoModal } from './components/ModelInfoModal';
import { LocalSetupModal } from './components/LocalSetupModal';
import { NonCommercialNoticeModal } from './components/NonCommercialNoticeModal';

export default function App() {
  const { t } = useI18n();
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
  const [smoothBars, setSmoothBars] = useState<boolean>(true);
  const [protect, setProtect] = useState<number>(0.95); // protection of clear "1"s; 0.95 = "Glätten" 90 %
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
  const [playbackSpeed, setPlaybackSpeed] = useState<PlaybackSpeed>(1.0);
  const [metronomeEnabled, setMetronomeEnabled] = useState<boolean>(true);
  const [metronomeVolume, setMetronomeVolume] = useState<number>(0.65);
  const [musicVolume, setMusicVolume] = useState<number>(1.0);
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

  // cue marks set while listening (key M), on the nearest beat; cleared with a new song
  const [cues, setCues] = useState<CueMark[]>([]);

  // Modals
  const [showExportModal, setShowExportModal] = useState<boolean>(false);
  const [showModelInfoModal, setShowModelInfoModal] = useState<boolean>(false);
  const [showLocalSetupModal, setShowLocalSetupModal] = useState<boolean>(false);

  // Audio player ref
  const playerRef = useRef<BeatPlayer | null>(null);

  useEffect(() => {
    const player = new BeatPlayer();
    playerRef.current = player;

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
  }, []);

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
    const smooth = opts.smooth ?? true;
    const protectValue = opts.protect ?? 0.95;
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

      const { result: analysisResult, audioBuffer } = await analyzeAudioFile(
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

  // double-click on the blue frame: play the section in view from its start (test 0.6.0, point 12)
  const handlePlayFrom = useCallback(
    (time: number) => {
      if (!playerRef.current || !result) return;
      playerRef.current.play(time);
      setIsPlaying(true);
      setCurrentTime(time);
    },
    [result]
  );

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
  const handleResetGrid = useCallback(() => commitGrid([]), [commitGrid]);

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
  const handleAddCue = useCallback((downbeatOnly: boolean) => {
    const r = resultRef.current;
    if (!r) return;
    const time = playerRef.current?.getCurrentTime() ?? 0;
    const i = nearestBeatIndex(r.beats, time, downbeatOnly);
    if (i < 0) return;
    const at = r.beats[i].time;
    setCues((prev) => (prev.some((c) => Math.abs(c.time - at) < 0.001) ? prev : [...prev, { time: at }].sort((a, b) => a.time - b.time)));
  }, []);
  // a grid correction moves the beats: cues follow to the nearest beat of the new grid
  useEffect(() => {
    if (!result) return;
    setCues((prev) => {
      if (prev.length === 0) return prev;
      const moved = prev.map((c) => {
        const i = nearestBeatIndex(result.beats, c.time);
        return i >= 0 ? { time: result.beats[i].time } : c;
      });
      const unique = moved.filter((c, k) => moved.findIndex((d) => Math.abs(d.time - c.time) < 0.001) === k);
      return unique.length === prev.length && unique.every((c, k) => c.time === prev[k].time) ? prev : unique;
    });
  }, [result]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (isTextField(e.target)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.code === 'Space' && resultRef.current) {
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
  }, [handleAddCue, handlePause, handlePlay, isPlaying]);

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
    setCues([]);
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
        onReset={handleReset}
        onOpenExport={() => setShowExportModal(true)}
        onOpenModelInfo={() => setShowModelInfoModal(true)}
        onOpenLocalSetup={() => setShowLocalSetupModal(true)}
      />

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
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
                  className="text-[11px] font-semibold text-amber-300 hover:text-amber-200 underline underline-offset-2 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 rounded"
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
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-300 hover:text-amber-200 underline underline-offset-2 whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 rounded"
                >
                  <Settings className="w-3 h-3" />
                  <span>{t('web.app.setup')}</span>
                </button>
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
                    <PanelShell key={id} {...common} title={t('web.layout.player')} icon={<PlayCircle className="text-indigo-400" />}>
                      <PlayerControls
                        isPlaying={isPlaying}
                        currentTime={currentTime}
                        duration={result.metadata.duration}
                        activeBeat={activeBeat}
                        playbackSpeed={playbackSpeed}
                        metronomeEnabled={metronomeEnabled}
                        metronomeVolume={metronomeVolume}
                        globalBpm={result.globalBpm}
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
                        <span className="text-[11px] text-slate-500 truncate hidden sm:inline">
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
                        onRemoveCue={(i) => setCues((prev) => prev.filter((_, k) => k !== i))}
                        onClearCues={() => setCues([])}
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
                        <span className="text-[11px] text-slate-500 truncate hidden sm:inline">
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
                        onSeek={handleSeek}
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
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
                >
                  <RotateCcw className="w-3 h-3" />
                  {t('web.layout.reset')}
                </button>
              </div>
            )}
          </div>
        )}
      </main>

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
          onHealthUpdated={setBackendHealth}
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
