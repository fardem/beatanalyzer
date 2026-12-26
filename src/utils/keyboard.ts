const NOT_TEXT = ['range', 'checkbox', 'radio', 'button', 'submit', 'reset', 'file', 'color', 'image'];

/** True while the user types there: then no key of the page may act. Sliders, checkboxes and buttons are no text fields. */
export function isTextField(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (!el) return false;
  if (el.tagName === 'INPUT') return !NOT_TEXT.includes((el as HTMLInputElement).type);
  return el.tagName === 'TEXTAREA' || el.isContentEditable === true;
}

export const isDialogOpen = (): boolean => document.querySelector('dialog[open]') !== null;

/** No key of the page while the user types or a dialog is open. */
export const shortcutsOff = (target: EventTarget | null): boolean => isTextField(target) || isDialogOpen();

/** Arrow left / right: one beat back or forward, with Shift from "1" to "1". Sliders, radio buttons and lists keep them. */
export function stepKey(e: KeyboardEvent): { dir: -1 | 1; downbeat: boolean } | null {
  if (e.ctrlKey || e.metaKey || e.altKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return null;
  const el = e.target as HTMLInputElement | null;
  if (el?.tagName === 'SELECT' || (el?.tagName === 'INPUT' && (el.type === 'range' || el.type === 'radio'))) return null;
  return { dir: e.key === 'ArrowLeft' ? -1 : 1, downbeat: e.shiftKey };
}

/** Ctrl+Z (Mac: Cmd+Z), by the letter: Z and Y are swapped on a German keyboard. */
export const isUndoKey = (e: KeyboardEvent): boolean =>
  (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'z';
