import { useEffect, useState } from 'react';
import { trackKey, type NativeTrack } from '../../../src/lib/native/protocol';
import type { PlaybackStatus } from './playback-core';
import type { SavedListening } from './storage-core';

/** Saved records refresh on events; the recording in the player moves on between
 * them. Show its current position so lists never contradict the player. Until it
 * has loaded, the saved place is the one a press would resume. */
export function withLivePosition(
  listenings: SavedListening[], track: NativeTrack | null,
  status: Pick<PlaybackStatus, 'position' | 'completed' | 'loading' | 'error'>,
): SavedListening[] {
  if (!track || status.loading || status.error) return listenings;
  const key = trackKey(track);
  return listenings.map(item => trackKey(item.track) === key
    ? { ...item, position: status.position, completed: status.completed } : item);
}

/** The recording to offer after a restart. Once anything has been loaded in this
 * session the player speaks for itself, and Stop must not bring the bar back. */
export function useLastPlayed(track: NativeTrack | null, listenings: SavedListening[]): SavedListening | null {
  const [loaded, setLoaded] = useState(false);
  useEffect(() => { if (track) setLoaded(true); }, [track]);
  return track || loaded ? null : listenings[0] ?? null;
}
