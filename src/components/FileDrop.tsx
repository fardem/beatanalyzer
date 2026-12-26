import React, { useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { pickAudioFile } from '../utils/audioFile';
import { isDialogOpen } from '../utils/keyboard';

interface FileDropProps {
  hint: string | null;
  onFile: (file: File) => void;
  onRefused: (name: string) => void;
}

/** Takes a song dropped anywhere in the window; without it the browser opens the file in a new tab. */
export const FileDrop: React.FC<FileDropProps> = (props) => {
  const { t } = useI18n();
  const [over, setOver] = useState(false);
  const propsRef = useRef(props);
  propsRef.current = props;

  useEffect(() => {
    const hasFiles = (e: DragEvent) => e.dataTransfer?.types.includes('Files') ?? false; // not the cards of the page
    const onOver = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      if (isDialogOpen()) e.dataTransfer!.dropEffect = 'none';
      else setOver(true);
    };
    const onLeave = (e: DragEvent) => {
      if (e.relatedTarget === null) setOver(false); // out of the window, not from element to element
    };
    const onDrop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      setOver(false);
      if (isDialogOpen()) return;
      const files = e.dataTransfer!.files;
      const song = pickAudioFile(files);
      if (song) propsRef.current.onFile(song);
      else propsRef.current.onRefused(files[0]?.name ?? '');
    };
    window.addEventListener('dragover', onOver);
    window.addEventListener('dragleave', onLeave);
    window.addEventListener('drop', onDrop);
    return () => {
      window.removeEventListener('dragover', onOver);
      window.removeEventListener('dragleave', onLeave);
      window.removeEventListener('drop', onDrop);
    };
  }, []);

  if (!over) return null;
  return (
    <div className="fixed inset-0 z-50 pointer-events-none bg-slate-950/80 p-6">
      <div className="h-full rounded-3xl border-4 border-dashed border-cyan-400 flex flex-col items-center justify-center gap-2 text-center">
        <p className="text-2xl font-bold text-white">{t('web.drop.title')}</p>
        {props.hint && <p className="text-sm text-slate-300">{props.hint}</p>}
      </div>
    </div>
  );
};
