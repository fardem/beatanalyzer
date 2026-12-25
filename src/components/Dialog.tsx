import React, { useLayoutEffect, useRef } from 'react';

interface DialogProps {
  label: string;
  /** width, height and border */
  className: string;
  onClose: () => void;
  children: React.ReactNode;
}

/** Frame of every dialog: the native <dialog> closes with Escape, keeps the focus inside and gives it back afterwards. */
export const Dialog: React.FC<DialogProps> = ({ label, className, onClose, children }) => {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {   // layout: close() must run while the element is still in the page, or the focus is lost
    const dialog = ref.current!;
    dialog.showModal();
    dialog.focus();   // not the first button (the X): Space or Enter would close the dialog at once
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} tabIndex={-1} aria-label={label} onClose={onClose}
      className={`m-auto w-[calc(100%-2rem)] rounded-2xl bg-slate-900 text-slate-100 border shadow-2xl overflow-hidden flex flex-col outline-none backdrop:bg-slate-950/80 backdrop:backdrop-blur-sm ${className}`}>
      {children}
    </dialog>
  );
};
