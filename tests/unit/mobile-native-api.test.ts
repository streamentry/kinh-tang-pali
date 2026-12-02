import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

// These two facts come from the native libraries, not from our logic, so no unit test of
// playback-core or reader-session can see them. Both shipped broken in build 1.
const source = (path: string): string => readFileSync(new URL(`../../apps/mobile/src/${path}`, import.meta.url), 'utf8');

test('the single-file player changes speed through setPlaybackRate, not the property', () => {
  // expo-audio on iOS declares AudioPlayer.playbackRate without a setter (AudioModule.swift),
  // so `player.playbackRate = rate` threw and every single-file reading failed to start.
  // AudioPlaylist does have a setter on both platforms.
  const playback = source('usePlayback.ts');
  assert.ok(!/\bplayer\.playbackRate\s*=/.test(playback), 'assigning player.playbackRate throws on iOS');
  assert.ok(playback.includes('player.setPlaybackRate(rate)'));
});

test('Android loadStart for the document already open does not start a new reader session', () => {
  // react-native-webview emits loadStart from doUpdateVisitedHistory on Android: after commit
  // and on every hash or history change. Treating that as a new document retired the session
  // and rejected the page's own ready, so the bridge never connected.
  const reader = source('ReaderView.tsx');
  const guard = reader.indexOf("Platform.OS === 'android' && bridge.isCurrentDocument(event.nativeEvent.url) && !reloadRequested.current) return;");
  assert.ok(guard > 0, 'beginLoad must ignore Android history updates of the current document');
  assert.ok(guard < reader.indexOf('bridge.navigate(event.nativeEvent.url)'), 'the guard must run before navigate');
  // Reloads this view asks for are real new documents and must still go through.
  assert.match(reader, /const reloadPage = \(\) => \{ reloadRequested\.current = true; web\.current\?\.reload\(\); \};/);
  assert.ok(!/[^.]web\.current\?\.reload\(\)/.test(reader.replace('web.current?.reload(); };', '')), 'every reload goes through reloadPage');
});
