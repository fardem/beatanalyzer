/** What the header says about the update: a text key and its values, or null. info: the answer of the update check
 * (version of the files on disk); running: version of the server that answers. An update only takes effect with the next
 * start, also when the page was reloaded in between. clicked: "Update" was clicked and nothing was newer. */
export function updateNotice(
  info: { current: string; packages?: boolean } | null,   // packages false: pip failed (an older server does not say)
  running?: string,
  clicked = false
): [string, { version: string }] | null {
  if (!info || !running) return null;
  const version = { version: info.current };
  if (info.current !== running) return [info.packages === false ? 'web.update.packages' : 'web.update.restart', version];
  return clicked ? ['web.update.current', version] : null;
}
