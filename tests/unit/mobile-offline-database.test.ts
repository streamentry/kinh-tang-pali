import assert from 'node:assert/strict';
import test from 'node:test';
import {
  prepareOfflineDocument, searchOfflineCatalog, tokenizeSearchText,
  type OfflineCatalog, type OfflineSearchIndex,
} from '../../apps/mobile/src/offline-database-core';
import type { CanonDocument } from '../../src/lib/canon/types';

const catalog: OfflineCatalog = {
  schemaVersion: 1,
  sourceCommit: 'pinned',
  documentCount: 3,
  segmentCount: 4,
  collections: [
    { code: 'mn', titleVi: 'Kinh Trung Bộ', titlePali: 'Majjhima Nikāya', documents: [
      { id: 0, collection: 'mn', uid: 'mn1', order: 1, title: 'Kinh Pháp Môn Căn Bản', status: 'published', segmentCount: 2, hasProjectData: true, audioAvailable: true },
      { id: 1, collection: 'mn', uid: 'mn2', order: 2, title: 'Tất Cả Lậu Hoặc', status: 'review', segmentCount: 1, hasProjectData: true, audioAvailable: false },
    ] },
    { code: 'dn', titleVi: 'Kinh Trường Bộ', titlePali: 'Dīgha Nikāya', documents: [
      { id: 2, collection: 'dn', uid: 'dn1', order: 1, title: 'Kinh Phạm Võng', status: 'draft', segmentCount: 1, hasProjectData: false, audioAvailable: false },
    ] },
    { code: 'sn', titleVi: 'Kinh Tương Ưng', titlePali: 'Saṁyutta Nikāya', documents: [] },
    { code: 'an', titleVi: 'Kinh Tăng Chi', titlePali: 'Aṅguttara Nikāya', documents: [] },
    { code: 'kn', titleVi: 'Kinh Tiểu Bộ', titlePali: 'Khuddaka Nikāya', documents: [] },
  ],
};
const index: OfflineSearchIndex = {
  schemaVersion: 1,
  terms: { sammaditthi: [0], samma: [0], ditthi: [0], lậu: [1], hoac: [1], brahma: [2], net: [2] },
};

test('offline search normalizes Vietnamese and Pāli diacritics', () => {
  assert.deepEqual(tokenizeSearchText('Sammādiṭṭhi và chánh kiến'), ['sammaditthi', 'va', 'chanh', 'kien']);
  assert.deepEqual(searchOfflineCatalog('sammādiṭṭhi', catalog, index).map(item => item.uid), ['mn1']);
});

test('offline search requires every query term and preserves catalog identity', () => {
  assert.deepEqual(searchOfflineCatalog('samma ditthi', catalog, index).map(item => item.uid), ['mn1']);
  assert.deepEqual(searchOfflineCatalog('samma brahma', catalog, index), []);
  assert.equal(searchOfflineCatalog('brahmā', catalog, index)[0]?.collection, 'dn');
  assert.deepEqual(searchOfflineCatalog('', catalog, index), []);
});

test('offline JSON omits a third-party text whose redistribution license is unasserted', () => {
  const document: CanonDocument = {
    uid: 'dhp1', collection: 'kn', sourceKey: 'dhp1-20', canonicalOrder: 1,
    viTitle: 'Kinh Pháp Cú', status: 'published', hasProjectData: true, commit: 'pinned',
    layers: [
      { id: 'pali', title: 'Pāli', standing: 'authority', language: 'pi', role: 'authority', reason: 'none', withText: 1, total: 1, sourceLayers: ['pali'], license: { group: 'public-domain', spdx: 'NOASSERTION', holder: '—', attributionRequired: false } },
      { id: 'english', title: 'English', standing: 'reference', language: 'en', role: 'reference', reason: 'none', withText: 1, total: 1, sourceLayers: ['english-sujato'], license: { group: 'third-party', spdx: 'CC0-1.0', holder: 'Bhikkhu Sujato', attributionRequired: false } },
      { id: 'viCurrent', title: 'Việt hiện hành', standing: 'reference', language: 'vi', role: 'reference', reason: 'none', withText: 1, total: 1, sourceLayers: ['vietnamese-current'], license: { group: 'third-party', spdx: 'NOASSERTION', holder: 'Translator', attributionRequired: true } },
      { id: 'vi', title: 'Việt 2026', standing: 'project', language: 'vi', role: 'project', reason: 'none', withText: 1, total: 1, sourceLayers: ['vietnamese-project'], status: 'published', license: { group: 'suttacentral', spdx: 'CC0-1.0', holder: 'Project', attributionRequired: false } },
    ],
    segments: [{ id: 'dhp1:1.1', pali: 'Manopubbaṅgamā dhammā', en: 'Mind precedes all things.', viCurrent: 'Third-party text', vi: 'Ý dẫn đầu các pháp.', enFrom: 'english-sujato', absence: { en: 'none', viCurrent: 'none', vi: 'none' } }],
  };
  const prepared = prepareOfflineDocument(document);
  assert.equal(prepared.excludedViCurrentSegments, 1);
  assert.equal(prepared.document.segments[0].viCurrent, undefined);
  assert.equal(prepared.document.segments[0].absence.viCurrent, 'none');
  assert.equal(prepared.document.layers.find(layer => layer.id === 'viCurrent')?.withText, 0);
  assert.equal(prepared.document.offlineExcludedLayers?.viCurrent, 'rights-not-asserted');
});
