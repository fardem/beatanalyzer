/** Text key of what the header says about the update, or null. installed: version of the files on disk; running: of the
 * server. An update only takes effect with the next start, also when the page was reloaded in between.
 * clicked: "Update" was clicked and nothing was newer. */
export function updateNotice(installed: string | undefined, running: string | undefined, clicked: boolean): string | null {
  if (!installed || !running) return null;
  if (installed !== running) return 'web.update.restart';
  return clicked ? 'web.update.current' : null;
}
