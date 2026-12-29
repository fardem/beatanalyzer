export interface UpdateResult {
  updated: boolean;
  version: string;
  packages?: boolean;   // false: pip failed (an older server does not say)
}

/**
 * What the header says about the update, as text keys. installed: version of the files on disk, running: version of the
 * server that answers. An update only takes effect with the next start, also when the page was reloaded in between.
 */
export function updateNotice(installed?: string, running?: string, result?: UpdateResult): [string, { version: string }?][] {
  const out: [string, { version: string }?][] = [];
  if (installed && running && installed !== running) out.push(['web.update.restart', { version: installed }]);
  else if (result && !result.updated) out.push(['web.update.current', { version: result.version }]);
  if (result?.packages === false) out.push(['web.update.packages']);
  return out;
}
