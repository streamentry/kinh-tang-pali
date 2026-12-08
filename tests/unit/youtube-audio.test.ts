import test from 'node:test';
import assert from 'node:assert/strict';
import {
  latestYoutubePublicationIndex,
  youtubeAudioLinksForSutta,
  type YoutubePublicationIndex,
} from '../../src/lib/canon/youtube-audio';

test('per-sutta YouTube links include only reconciled, public, playable editions in reader order', () => {
  const links = youtubeAudioLinksForSutta('dn', 'dn1');
  assert.deepEqual(links.map((link) => link.edition), [
    'original', 'children', 'adults', 'older-adults', 'english-standard',
  ]);
  assert.ok(links.every((link) => /^https:\/\/www\.youtube\.com\/watch\?v=[A-Za-z0-9_-]{11}$/.test(link.videoUrl)));
  for (const link of links) {
    const source = latestYoutubePublicationIndex.items.find((item) => item.collection === 'dn'
      && item.uid === 'dn1' && item.edition === link.edition);
    assert.equal(link.audioReviewStatus, source?.audio_review_status);
  }
});

test('a reconciled index with no published edition shows no external video links', () => {
  const emptyIndex: YoutubePublicationIndex = {
    channel_id: 'UC6CbNyyPUk8qxAKAVaFVoQA',
    published_tracks: 0,
    items: [],
    api_reconciliation: { status: 'pass', videos_checked: 0, playlist_items_checked: 0 },
  };
  assert.deepEqual(youtubeAudioLinksForSutta('mn', 'mn1', emptyIndex), []);
});

test('an unreconciled or partial index fails closed', () => {
  const index = {
    ...latestYoutubePublicationIndex,
    api_reconciliation: {
      ...latestYoutubePublicationIndex.api_reconciliation,
      status: 'pending',
    },
  } as YoutubePublicationIndex;
  assert.deepEqual(youtubeAudioLinksForSutta('dn', 'dn1', index), []);
});
