import type { CanonDocument, CanonLayerId, CanonSegment, CollectionCode } from '../../../src/lib/canon/types';
import type { AudioPart, AudioVersionPlayerData } from '../../../src/lib/audio/types';

export interface OfflineAudioTrack {
  uid: string;
  title: string;
  order: number;
  url: string;
  duration_seconds: number;
  scripture_start_seconds: number;
  review_status: 'pending' | 'approved';
  parts?: AudioPart[];
  versions: AudioVersionPlayerData[];
}

export interface OfflineCatalogItem {
  id: number;
  collection: CollectionCode;
  uid: string;
  order: number;
  title: string;
  status: string;
  segmentCount: number;
  hasProjectData: boolean;
  audioAvailable: boolean;
}

export interface OfflineCollection {
  code: CollectionCode;
  titleVi: string;
  titlePali: string;
  documents: OfflineCatalogItem[];
}

export interface OfflineCatalog {
  schemaVersion: 1;
  sourceCommit: string;
  documentCount: number;
  segmentCount: number;
  collections: OfflineCollection[];
}

export interface OfflineDatabaseManifest {
  format: 'kinh-tang-pali-mobile-text-database';
  schemaVersion: 1;
  appVersion: string;
  sourceCommit: string;
  contentSha256: string;
  documentCount: number;
  segmentCount: number;
  collectionCount: number;
  fileCount: number;
  searchTerms: number;
  onlineOnly: string[];
  excluded: {
    images: boolean;
    audioFiles: boolean;
    unassertedReferenceTranslations: {
      layer: string;
      documents: number;
      segments: number;
      reason: string;
    };
    legacyFullTextTranslations: string;
  };
}

export type OfflineTextDocument = Omit<CanonDocument, 'segments'> & {
  segments: CanonSegment[];
  offlineExcludedLayers?: Partial<Record<CanonLayerId, 'rights-not-asserted'>>;
};
export type OfflineSearchIndex = { schemaVersion: 1; terms: Record<string, number[]> };

export function prepareOfflineDocument(document: CanonDocument): { document: OfflineTextDocument; excludedViCurrentSegments: number } {
  const currentVi = document.layers.find(layer => layer.id === 'viCurrent');
  if (!currentVi?.withText || currentVi.license?.group !== 'third-party' || currentVi.license.spdx !== 'NOASSERTION') {
    return { document, excludedViCurrentSegments: 0 };
  }
  return {
    document: {
      ...document,
      segments: document.segments.map(segment => ({ ...segment, viCurrent: undefined })),
      layers: document.layers.map(layer => layer.id === 'viCurrent' ? { ...layer, withText: 0 } : layer),
      offlineExcludedLayers: { viCurrent: 'rights-not-asserted' },
    },
    excludedViCurrentSegments: currentVi.withText,
  };
}

export function normalizeSearchToken(value: string): string {
  return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
}

export function tokenizeSearchText(value: string): string[] {
  return [...normalizeSearchToken(value).matchAll(/[\p{L}\p{N}]+/gu)]
    .map(match => match[0])
    .filter(token => token.length >= 2);
}

/** Return matching rows in corpus order; every query word must occur in a text. */
export function searchOfflineCatalog(
  query: string,
  catalog: OfflineCatalog,
  index: OfflineSearchIndex,
  limit = 100,
): OfflineCatalogItem[] {
  const tokens = [...new Set(tokenizeSearchText(query))];
  if (!tokens.length) return [];
  const matches = tokens.map(token => index.terms[token] ?? []);
  if (matches.some(ids => ids.length === 0)) return [];
  const smallest = [...matches].sort((a, b) => a.length - b.length)[0];
  const sets = matches.filter(ids => ids !== smallest).map(ids => new Set(ids));
  const wanted = new Set<number>();
  for (const id of smallest) if (sets.every(set => set.has(id))) wanted.add(id);
  const rows = catalog.collections.flatMap(collection => collection.documents)
    .filter(item => wanted.has(item.id))
    .sort((a, b) => a.id - b.id);
  return rows.slice(0, Math.max(1, limit));
}
