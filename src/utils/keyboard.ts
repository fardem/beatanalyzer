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
