import React, { useEffect, useState } from 'react';
import { ArrowUpCircle, Loader2 } from 'lucide-react';
import { applyUpdate, checkUpdate, UpdateInfo } from '../utils/localBackend';
import { updateNotice } from '../utils/updateNotice';
import { useI18n } from '../i18n';

declare const __APP_VERSION__: string;

interface UpdateBadgeProps {
  running?: string;          // version of the server that answers; undefined: none
  onAskServer: () => void;   // ask again for that version
}

/** Version in the header; with the local server it checks GitHub for a newer release and installs it. */
export const UpdateBadge: React.FC<UpdateBadgeProps> = ({ running, onAskServer }) => {
  const { t } = useI18n();
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [clicked, setClicked] = useState(false);   // "Update" was clicked and nothing was newer
  const [error, setError] = useState<string | null>(null);

  // again when another version answers: the server was restarted while this page stayed open
  useEffect(() => {
    setInfo(null);
    setClicked(false);
    setError(null);
    if (!running) return;
    let old = false;
    checkUpdate().then((i) => !old && setInfo(i)).catch(() => {});
    return () => { old = true; };
  }, [running]);

  const runUpdate = async () => {
    if (!info?.latest) return;
    if (!window.confirm(t('web.update.confirm', { version: info.latest ?? '' }))) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const r = await applyUpdate();
      if (!r) setError(t('web.error.no_server'));
      else {
        setClicked(!r.updated);
        setInfo({ ...info, available: false, current: r.version, packages: r.packages });
        onAskServer();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const notice = updateNotice(info, running, clicked);
  const message = error ?? (notice && t(...notice));

  return (
    <div className="flex items-center gap-2">
      <span className="text-[12px] font-mono text-slate-400" title={info?.error || undefined}>
        v{running || info?.current || __APP_VERSION__}
      </span>
      {info?.available && (
        <button
          onClick={runUpdate}
          disabled={busy}
          className="flex items-center gap-1 px-2 py-0.5 rounded-md text-[12px] font-semibold text-emerald-300 bg-emerald-950/60 border border-emerald-800 hover:bg-emerald-900/60 disabled:opacity-60 cursor-pointer"
          title={t('web.update.tip')}
        >
          {busy ? <Loader2 className="w-3 h-3 animate-spin" /> : <ArrowUpCircle className="w-3 h-3" />}
          <span>{busy ? t('web.update.running') : t('web.update.button', { version: info.latest ?? '' })}</span>
        </button>
      )}
      {message && (
        <span role="status" className="text-[12px] text-amber-300 max-w-xs">
          {message}
        </span>
      )}
    </div>
  );
};
