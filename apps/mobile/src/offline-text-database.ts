import identity from '../app-identity.json';
import type { CollectionCode } from '../../../src/lib/canon/types';
import {
  loadOfflineAudioPlaylist,
  loadOfflineDocument,
  loadOfflineSearchIndex,
  offlineCatalog as bundledCatalog,
  offlineManifest as bundledManifest,
} from './offline-database.generated';
import {
  searchOfflineCatalog,
  type OfflineAudioTrack,
  type OfflineCatalog,
  type OfflineCatalogItem,
  type OfflineDatabaseManifest,
  type OfflineSearchIndex,
  type OfflineTextDocument,
} from './offline-database-core';

const manifest = bundledManifest as OfflineDatabaseManifest;
const catalog = bundledCatalog as OfflineCatalog;
const actualDocumentCount = catalog.collections.reduce((count, collection) => count + collection.documents.length, 0);
if (manifest.format !== 'kinh-tang-pali-mobile-text-database'
  || manifest.schemaVersion !== 1 || manifest.appVersion !== identity.version
  || manifest.collectionCount !== 5 || catalog.schemaVersion !== 1
  || catalog.collections.length !== 5 || catalog.documentCount !== manifest.documentCount
  || actualDocumentCount !== manifest.documentCount) {
  throw new Error('The offline JSON reader does not match this app build. Reinstall the latest app version.');
}

export type OfflineDatabaseState = { status: 'ready'; database: OfflineTextDatabase };

/** Content is compiled into the app as static JSON modules; opening the reader
 * never downloads, copies, or unpacks a database. Individual suttas and the
 * search index are loaded from the bundle only when requested. */
export class OfflineTextDatabase {
  readonly manifest = manifest;
  private searchCache: OfflineSearchIndex | null = null;
  private readonly documentCache = new Map<string, OfflineTextDocument>();
  private readonly audioCache = new Map<CollectionCode, OfflineAudioTrack[]>();

  async getCatalog(): Promise<OfflineCatalog> {
    return catalog;
  }

  async getDocument(collection: CollectionCode, uid: string): Promise<OfflineTextDocument> {
    if (!/^[a-z][a-z0-9.-]*$/.test(uid)) throw new Error('Invalid sutta ID.');
    const key = `${collection}/${uid}`;
    const cached = this.documentCache.get(key);
    if (cached) return cached;
    const doc = loadOfflineDocument(key) as OfflineTextDocument | undefined;
    if (!doc || doc.uid !== uid || doc.collection !== collection || !Array.isArray(doc.segments)) {
      throw new Error(`Bài kinh ${uid} không có trong thư viện ngoại tuyến của ứng dụng.`);
    }
    if (this.documentCache.size >= 4) this.documentCache.delete(this.documentCache.keys().next().value!);
    this.documentCache.set(key, doc);
    return doc;
  }

  async getAudioPlaylist(collection: CollectionCode): Promise<OfflineAudioTrack[]> {
    const cached = this.audioCache.get(collection);
    if (cached) return cached;
    const tracks = loadOfflineAudioPlaylist(collection) as OfflineAudioTrack[] | undefined;
    if (!Array.isArray(tracks)) throw new Error(`Danh sách audio ${collection.toUpperCase()} chưa có trong ứng dụng.`);
    this.audioCache.set(collection, tracks);
    return tracks;
  }

  async search(query: string, limit = 100): Promise<OfflineCatalogItem[]> {
    this.searchCache ??= loadOfflineSearchIndex() as OfflineSearchIndex;
    return searchOfflineCatalog(query, catalog, this.searchCache, limit);
  }
}

const database = new OfflineTextDatabase();
const ready: OfflineDatabaseState = { status: 'ready', database };

export function useOfflineTextDatabase(): OfflineDatabaseState {
  return ready;
}
