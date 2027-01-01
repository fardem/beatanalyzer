import React, { useEffect, useRef, useState } from 'react';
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

  // the last version that answered: the hint stays while the black window is closed, as it asks for
  const known = useRef<string | undefined>(undefined);
  if (running) known.current = running;
  const version = known.current;

  // again when another version answers: the server was restarted while this page stayed open
  useEffect(() => {
    setInfo(null);
    setClicked(false);
    setError(null);
    if (!version) return;
    let old = false;
    let timer: number | undefined;
    const ask = () =>
      checkUpdate().then((i) => {
        if (old) return;
        setInfo(i);
        if (i?.busy) timer = window.setTimeout(ask, 3000);   // clicked before a reload, or in another tab
      }).catch(() => {});
    ask();
    return () => {
      old = true;
      window.clearTimeout(timer);
    };
  }, [version]);

  const runUpdate = async () => {
    if (!info?.latest) return;
    if (!window.confirm(t('web.update.confirm', { version: info.latest ?? '' }))) {
      return;
    }
    setBusy(true);
    setError(null);
    setInfo({ ...info, packagesFailed: false });
    try {
      const r = await applyUpdate();
      if (!r) setError(t('web.error.no_server'));
      else {
        setClicked(!r.updated);
        setInfo({ ...info, available: false, current: r.version, packagesFailed: false });
        onAskServer();
      }
    } catch (err) {
      const { code, message: text } = err as { code?: string; message: string };
      if (code === 'packages') setInfo({ ...info, packagesFailed: true });
      else setError(code === 'busy' ? t('web.update.busy') : text);
    } finally {
      setBusy(false);
    }
  };

  const notice = updateNotice(info?.current, version, clicked);
  const message =
    error ??
    (info?.packagesFailed && info.latest
      ? t('web.update.packages', { version: info.latest })
      : notice && t(notice, { version: info?.current ?? '' }));
  const updating = busy || Boolean(info?.busy);

  return (
    <div className="flex items-center gap-2">
      <span className="text-[12px] font-mono text-slate-400" title={info?.error || undefined}>
        v{version || __APP_VERSION__}
      </span>
      {info && (info.available || updating) && (
        <button
          onClick={runUpdate}
          disabled={updating}
          className="flex items-center gap-1 px-2 py-0.5 rounded-md text-[12px] font-semibold text-emerald-300 bg-emerald-950/60 border border-emerald-800 hover:bg-emerald-900/60 disabled:opacity-60 cursor-pointer"
          title={t('web.update.tip')}
        >
          {updating ? <Loader2 className="w-3 h-3 animate-spin" /> : <ArrowUpCircle className="w-3 h-3" />}
          <span>{updating ? t('web.update.running') : t('web.update.button', { version: info.latest ?? '' })}</span>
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
