const EXTENSIONS = ['.mp3', '.wav', '.flac', '.aac', '.m4a', '.ogg', '.opus'];

/** for the file dialog */
export const AUDIO_ACCEPT = [...EXTENSIONS, 'audio/*'].join(',');

/** The first file of a drop with sound, by type or by extension; a video works too when the browser can decode it. */
export function pickAudioFile(files: ArrayLike<File>): File | null {
  return (
    Array.from(files).find(
      (f) => /^(audio|video)\//.test(f.type) || EXTENSIONS.some((ext) => f.name.toLowerCase().endsWith(ext))
    ) ?? null
  );
}
