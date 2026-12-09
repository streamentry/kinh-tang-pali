import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

export interface YoutubePublicationItem {
  collection: string;
  uid: string;
  edition: string;
  edition_label: string;
  language: string;
  video_id: string;
  video_url: string;
  sutta_url: string;
  processing_status: string;
  video_visibility: string;
  playlist_visibility: string;
  thumbnail_verified: boolean;
  local_render_removed: boolean;
  audio_review_status: string;
}

export interface YoutubePublicationIndex {
  channel_id: string;
  published_tracks: number;
  items: YoutubePublicationItem[];
  api_reconciliation: {
    status: string;
    videos_checked: number;
    playlist_items_checked: number;
  };
}

export interface YoutubeAudioLink {
  edition: string;
  editionLabel: string;
  language: string;
  videoId: string;
  videoUrl: string;
  audioReviewStatus: string;
}

const CHANNEL_ID = 'UC6CbNyyPUk8qxAKAVaFVoQA';
const INDEX_PATTERN = /^youtube-audio-publication-index-\d{4}-\d{2}\.json$/;
const EDITION_ORDER = new Map([
  ['original', 0],
  ['children', 1],
  ['adults', 2],
  ['older-adults', 3],
  ['english-standard', 4],
]);
const docsDirectory = fileURLToPath(new URL('../../../docs/', import.meta.url));

function readLatestPublicationIndex(): YoutubePublicationIndex {
  const filename = readdirSync(docsDirectory)
    .filter((candidate) => INDEX_PATTERN.test(candidate))
    .sort()
    .at(-1);
  if (!filename) throw new Error('No dated YouTube publication index exists in docs/.');
  const path = join(docsDirectory, filename);
  const index = JSON.parse(readFileSync(path, 'utf8')) as YoutubePublicationIndex;
  const count = index.items?.length;
  if (index.channel_id !== CHANNEL_ID
      || index.api_reconciliation?.status !== 'pass'
      || index.published_tracks !== count
      || index.api_reconciliation.videos_checked !== count
      || index.api_reconciliation.playlist_items_checked !== count) {
    throw new Error('The latest YouTube publication index lacks a complete successful API reconciliation.');
  }
  return index;
}

export const latestYoutubePublicationIndex = readLatestPublicationIndex();

function isPublicVerifiedVideo(item: YoutubePublicationItem): boolean {
  if (!/^[A-Za-z0-9_-]{11}$/.test(item.video_id)) return false;
  const expectedSuttaPath = '/sutta/' + item.collection + '/' + item.uid + '/';
  const expectedSuttaUrl = 'https://streamentry.github.io/kinh-tang-pali' + expectedSuttaPath;
  return item.video_url === 'https://www.youtube.com/watch?v=' + item.video_id
    && item.sutta_url === expectedSuttaUrl
    && item.processing_status === 'succeeded'
    && item.video_visibility === 'public'
    && item.playlist_visibility === 'public'
    && item.thumbnail_verified === true
    && item.local_render_removed === true
    && typeof item.edition_label === 'string'
    && item.edition_label.length > 0
    && (item.language === 'en' || item.language === 'vi');
}

export function youtubeAudioLinksForSutta(
  collection: string,
  uid: string,
  index: YoutubePublicationIndex = latestYoutubePublicationIndex,
): YoutubeAudioLink[] {
  if (index.channel_id !== CHANNEL_ID
      || index.api_reconciliation?.status !== 'pass'
      || index.published_tracks !== index.items.length
      || index.api_reconciliation.videos_checked !== index.items.length
      || index.api_reconciliation.playlist_items_checked !== index.items.length) return [];

  return index.items
    .filter((item) => item.collection === collection && item.uid === uid && isPublicVerifiedVideo(item))
    .sort((a, b) => (EDITION_ORDER.get(a.edition) ?? 99) - (EDITION_ORDER.get(b.edition) ?? 99)
      || a.edition_label.localeCompare(b.edition_label))
    .map((item) => ({
      edition: item.edition,
      editionLabel: item.edition_label,
      language: item.language,
      videoId: item.video_id,
      videoUrl: item.video_url,
      audioReviewStatus: item.audio_review_status,
    }));
}
