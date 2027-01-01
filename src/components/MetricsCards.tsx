import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AnalysisResult } from '../types/analyzer';
import { Gauge, Clock, Radio, Music, Zap, Disc3 } from 'lucide-react';
import { useI18n } from '../i18n';
import { hasTempo, hasTempoDrift, intervalJitterMs } from '../utils/beatStats';
import { toProtect, toSlider } from '../utils/prefs';
import { ValueTooltip } from './DiagramInfoTooltip';

interface MetricsCardsProps {
  result: AnalysisResult;
  smoothBars: boolean;
  /** "Schutz klarer 1": a downbeat beat_this hears at least this sure stays a "1" (0.5 ... 1) */
  protect: number;
  /** progress of a running re-analysis, null when idle */
  busyText: string | null;
  onCancel: () => void;
  /** error of the last analysis, shown under the box */
  error: string | null;
  /** new smoothing from the "Glätten" slider: off, or on with the protection of clear "1"s (0.5 ... 1) */
  onChangeSmoothing: (smooth: boolean, protect: number) => void;
}

const COMMIT_MS = 300; // the slider rests this long before the bars are computed again

export const MetricsCards: React.FC<MetricsCardsProps> = ({ result, smoothBars, protect, busyText, onCancel, error, onChangeSmoothing }) => {
  const { t, num, pctValue, meter } = useI18n();
  // same text as the slider in the Resolve window (plugin.smooth_tip)
  const SMOOTH_HELP = t('plugin.smooth_tip');
  const canSmooth = result.activationSource === 'beat_this' || result.activationSource === 'md_beat_this';
  const busy = busyText !== null;
  // slider value while moving; computed again once it rests (mouse released, no key for COMMIT_MS)
  const applied = smoothBars ? Math.max(1, toSlider(protect)) : 0;
  const [slider, setSlider] = useState<number>(applied);
  const [dragging, setDragging] = useState<boolean>(false);
  const sliderRef = useRef<HTMLInputElement>(null);
  const refocus = useRef<boolean>(false);
  const sliderOff = !canSmooth || busy;
  useEffect(() => setSlider(applied), [applied, result]);
  useEffect(() => {
    if (!busy) setSlider(applied); // failed or cancelled: show the value the beats were computed with
  }, [busy]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    // released outside the slider: the window still gets the pointerup
    const up = () => setDragging(false);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
    return () => {
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
    };
  }, []);
  useEffect(() => {
    if (dragging || sliderOff || slider === applied) return;
    const t = setTimeout(() => {
      refocus.current = document.activeElement === sliderRef.current;
      onChangeSmoothing(slider > 0, slider > 0 ? toProtect(slider) : protect);
    }, COMMIT_MS);
    return () => clearTimeout(t);
  }, [slider, dragging, sliderOff, applied]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    // disabled during the recomputation drops the focus: give it back for the arrow keys
    if (!busy && refocus.current) {
      refocus.current = false;
      sliderRef.current?.focus();
    }
  }, [busy]);
  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    const ms = Math.floor((seconds % 1) * 10);
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}.${ms}`;
  };

  const getTempoCategory = (bpm: number): string => {
    const key =
      bpm < 60 ? 'largo' : bpm < 76 ? 'adagio' : bpm < 108 ? 'andante' : bpm < 120 ? 'moderato'
      : bpm < 156 ? 'allegro' : bpm < 176 ? 'vivace' : 'presto';
    return t(`web.metrics.tempo_${key}`);
  };

  const meterText = meter(`${result.timeSignature.numerator}/${result.timeSignature.denominator}`);

  const jitter = useMemo(() => intervalJitterMs(result.beats), [result.beats]);
  const jitterText = jitter === 0 ? t('web.metrics.jitter_even') : t('web.metrics.jitter', { ms: num(jitter ?? 0, 1) });
  const drift = useMemo(() => hasTempoDrift(result), [result]);
  const beatGapMs = Math.round(60000 / result.globalBpm);
  const tempo = useMemo(() => hasTempo(result.beats), [result.beats]);   // without: "–" instead of the placeholders

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
      {/* 1. Global BPM */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-cyan-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-cyan-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Gauge className="w-3.5 h-3.5 text-cyan-400" />
          <ValueTooltip title={t('web.metrics.tempo')} body={t('web.metrics.tip_bpm')}>
            <span>{t('web.metrics.tempo')}</span>
          </ValueTooltip>
        </div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
            {tempo ? num(result.globalBpm, 1) : '–'}
          </span>
          <span className="text-xs font-semibold text-cyan-400">BPM</span>
        </div>
        <div className="text-[12px] text-slate-400 mt-1 leading-snug line-clamp-2">
          {tempo && getTempoCategory(result.globalBpm)}
        </div>
      </div>

      {/* 2. Taktart / Time Signature */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-purple-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-purple-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Music className="w-3.5 h-3.5 text-purple-400" />
          <ValueTooltip title={t('web.metrics.meter')} body={t('web.metrics.tip_meter')}>
            <span>{t('web.metrics.meter')}</span>
          </ValueTooltip>
        </div>
        <div className="flex flex-wrap items-baseline gap-x-1.5 gap-y-1">
          {/* a longer time signature (Turkish 4/4'lük) one size smaller, so the box fits next to it */}
          <span
            className={`${meterText.length > 5 ? 'text-2xl' : 'text-2xl lg:text-3xl'} font-extrabold text-white tracking-tight whitespace-nowrap`}
          >
            {tempo ? meterText : '–'}
          </span>
          {/* one line, so it sits on the same baseline as the time signature (test 0.2.7: Turkish wrapped) */}
          {tempo && <span className="text-[12px] font-bold px-1.5 py-0.5 rounded bg-purple-950 text-purple-300 border border-purple-800/60 whitespace-nowrap shrink-0">
            {result.timeSignature.barShare === null ? '–' : t('web.metrics.bar_share', { share: pctValue(result.timeSignature.barShare) })}
          </span>}
        </div>
        {/* only with smoothing; without it nothing (test 0.2.9: the time signature stood here a second time).
            Always two lines high, so the tile does not change its height while the slider is moved */}
        {canSmooth && (
        <div className="text-[12px] text-slate-400 mt-1 leading-snug min-h-[2lh]">
          {result.barSmoothing?.applied
            ? (
              <>
                <span className="block">{t('web.metrics.changed_beats', { n: result.barSmoothing.changedBeats })}</span>
                <span className="block">{t('web.metrics.reanchors', { n: result.barSmoothing.reanchors })}</span>
              </>
            )
            : t('web.metrics.not_smoothed')}
        </div>
        )}
        {canSmooth && (
          <label
            className={`mt-2 block text-[12px] ${sliderOff ? 'text-slate-600' : 'text-slate-300'}`}
            title={SMOOTH_HELP}
          >
            <span className="flex items-baseline justify-between gap-2">
              <span>{t('plugin.smooth_label')}</span>
              <span className="whitespace-nowrap tabular-nums">{slider === 0 ? t('plugin.smooth_off') : pctValue(slider)}</span>
            </span>
            <input
              type="range"
              min={0}
              max={100}
              step={1}
              value={slider}
              disabled={sliderOff}
              aria-label={t('plugin.smooth_label')}
              className="mt-1 block w-full min-w-0 accent-purple-500"
              ref={sliderRef}
              onChange={(e) => setSlider(Number(e.target.value))}
              onPointerDown={() => setDragging(true)}
            />
          </label>
        )}
        {/* progress or error of a new smoothing: one line of fixed height, the full text in the tooltip; a browser result
            has its own bar for it */}
        {canSmooth && (
        <div
          className={`text-[12px] mt-1 h-[1lh] flex gap-1.5 ${busy ? 'text-purple-300' : 'text-rose-400'}`}
          title={busy ? busyText ?? '' : error ? t('web.metrics.reanalysis_failed', { message: error }) : ''}
        >
          <span className="truncate">{busy ? busyText : error ? t('web.metrics.reanalysis_failed', { message: error }) : ''}</span>
          {busy && (
            <button type="button" onClick={onCancel} className="shrink-0 underline hover:text-white cursor-pointer">
              {t('web.common.cancel')}
            </button>
          )}
        </div>
        )}
      </div>

      {/* 3. Bars */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-rose-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-rose-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Disc3 className="w-3.5 h-3.5 text-rose-400" />
          <ValueTooltip title={t('web.metrics.bars')} body={t('web.metrics.tip_bars')}>
            <span>{t('web.metrics.bars')}</span>
          </ValueTooltip>
        </div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
            {result.totalBars}
          </span>
          <span className="text-xs font-semibold text-rose-400">{t('web.metrics.bars_unit')}</span>
        </div>
        <div className="text-[12px] text-slate-400 mt-1 leading-snug line-clamp-2">
          {t('web.metrics.beats_total', { n: result.totalBeats })}
        </div>
      </div>

      {/* 4. Tempo stability */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-emerald-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-emerald-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Zap className="w-3.5 h-3.5 text-emerald-400" />
          <ValueTooltip title={t('web.metrics.stability')} body={t('web.metrics.tip_stability')}>
            <span>{t('web.metrics.stability')}</span>
          </ValueTooltip>
        </div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
            {tempo ? pctValue(result.tempoStability) : '–'}
          </span>
        </div>
        <div className="text-[12px] text-slate-400 mt-1 leading-snug line-clamp-2">
          {!tempo
            ? null
            : drift
            ? t('web.metrics.stability_varies')
            : result.tempoStability > 92
            ? t('web.metrics.stability_click')
            : t('web.metrics.stability_groove')}
        </div>
      </div>

      {/* 5. Beat-Intervall (IBI) */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-amber-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-amber-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Clock className="w-3.5 h-3.5 text-amber-400" />
          <ValueTooltip title={t('web.metrics.interval')} body={t('web.metrics.tip_ibi')}>
            <span>{t('web.metrics.interval')}</span>
          </ValueTooltip>
        </div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
            {tempo ? beatGapMs : '–'}
          </span>
          <span className="text-xs font-semibold text-amber-400">ms</span>
        </div>
        <div className="text-[12px] text-slate-400 mt-1 leading-snug line-clamp-2">
          {jitter !== null ? (
            <ValueTooltip title={jitterText} body={t('web.metrics.jitter_tip')}>
              <span>{jitterText}</span>
            </ValueTooltip>
          ) : null}
        </div>
      </div>

      {/* 6. Audiodatei & Format */}
      <div className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 shadow-sm relative overflow-hidden group hover:border-sky-500/50 transition-all">
        <div className="absolute top-0 right-0 w-16 h-16 bg-sky-500/10 rounded-full blur-xl -mr-4 -mt-4"></div>
        <div className="flex items-center gap-1.5 text-slate-400 text-xs font-medium mb-1">
          <Radio className="w-3.5 h-3.5 text-sky-400" />
          <ValueTooltip title={t('web.metrics.audio')} body={t('web.metrics.tip_audio')}>
            <span>{t('web.metrics.audio')}</span>
          </ValueTooltip>
        </div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-xl lg:text-2xl font-extrabold text-white tracking-tight">
            {formatTime(result.metadata.duration)}
          </span>
        </div>
        <div className="text-[12px] text-slate-400 mt-1 leading-snug line-clamp-2">
          {result.metadata.format} • {num(result.metadata.sampleRate / 1000, 1)} kHz
        </div>
      </div>
    </div>
  );
};
