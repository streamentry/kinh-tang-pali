import { useCallback, useEffect, useRef, useState } from 'react';
import { Asset } from 'expo-asset';
import * as FileSystem from 'expo-file-system/legacy';
import { subscribe, unzip } from 'react-native-zip-archive';
import identity from '../app-identity.json';
import type { CollectionCode } from '../../../src/lib/canon/types';
import {
  searchOfflineCatalog,
  type OfflineAudioTrack,
  type OfflineCatalog,
  type OfflineCatalogItem,
  type OfflineDatabaseManifest,
  type OfflineSearchIndex,
  type OfflineTextDocument,
} from './offline-database-core';

const DATABASE_ASSET = require('../assets/offline/text-database.zip');
const DATABASE_FORMAT = 'kinh-tang-pali-mobile-text-database';
const documentDirectory = () => {
  if (!FileSystem.documentDirectory) throw new Error('Không mở được vùng lưu JSON ngoại tuyến trên thiết bị.');
  return FileSystem.documentDirectory;
};
const activePath = () => `${documentDirectory()}offline-text-database/`;
const stagingPath = () => `${documentDirectory()}offline-text-database-staging/`;

export type OfflineDatabaseState =
  | { status: 'preparing'; progress: number }
  | { status: 'ready'; database: OfflineTextDatabase }
  | { status: 'error'; message: string; retry(): void };

export class OfflineTextDatabase {
  readonly root: string;
  readonly manifest: OfflineDatabaseManifest;
  private catalogCache: OfflineCatalog | null = null;
  private searchCache: OfflineSearchIndex | null = null;
  private readonly documentCache = new Map<string, OfflineTextDocument>();
  private readonly audioCache = new Map<CollectionCode, OfflineAudioTrack[]>();

  private constructor(root: string, manifest: OfflineDatabaseManifest) {
    this.root = root;
    this.manifest = manifest;
  }

  static async install(onProgress: (progress: number) => void): Promise<OfflineTextDatabase> {
    const active = activePath();
    const activeManifestPath = `${active}manifest.json`;
    if (await FileSystem.getInfoAsync(activeManifestPath).then(info => info.exists).catch(() => false)) {
      try {
        const manifest = JSON.parse(await FileSystem.readAsStringAsync(activeManifestPath)) as OfflineDatabaseManifest;
        if (manifest.format === DATABASE_FORMAT && manifest.schemaVersion === 1
          && manifest.appVersion === identity.version && manifest.collectionCount === 5) {
          await OfflineTextDatabase.verifyFiles(active, manifest);
          onProgress(1);
          return new OfflineTextDatabase(active, manifest);
        }
      } catch { /* Reinstall from the bundled archive if a local file is incomplete. */ }
    }

    const staging = stagingPath();
    await FileSystem.deleteAsync(staging, { idempotent: true });
    await FileSystem.makeDirectoryAsync(staging, { intermediates: true });
    const asset = Asset.fromModule(DATABASE_ASSET);
    await asset.downloadAsync();
    if (!asset.localUri) throw new Error('The offline text database is missing from this app build.');
    const progress = subscribe(({ progress: value }) => onProgress(Math.max(0, Math.min(1, value))));
    try {
      await unzip(asset.localUri, staging);
    } finally {
      progress.remove();
      await FileSystem.deleteAsync(asset.localUri, { idempotent: true }).catch(() => {});
    }

    const manifest = JSON.parse(await FileSystem.readAsStringAsync(`${staging}manifest.json`)) as OfflineDatabaseManifest;
    if (manifest.format !== DATABASE_FORMAT || manifest.schemaVersion !== 1
      || manifest.appVersion !== identity.version || manifest.collectionCount !== 5
      || !Number.isSafeInteger(manifest.documentCount) || manifest.documentCount < 1) {
      await FileSystem.deleteAsync(staging, { idempotent: true });
      throw new Error('The bundled text database does not match this app version. Reinstall the app update.');
    }
    await OfflineTextDatabase.verifyFiles(staging, manifest);
    await FileSystem.deleteAsync(active, { idempotent: true });
    await FileSystem.moveAsync({ from: staging, to: active });
    onProgress(1);
    return new OfflineTextDatabase(active, manifest);
  }

  private static async verifyFiles(root: string, manifest: OfflineDatabaseManifest) {
    const required = [
      'catalog.json', 'search-index.json', 'texts/mn/mn1.json', 'audio/mn.json',
    ];
    for (const relative of required) {
      const info = await FileSystem.getInfoAsync(`${root}${relative}`);
      if (!info.exists || info.isDirectory) throw new Error(`Offline text database is incomplete (${relative}).`);
    }
    const catalog = JSON.parse(await FileSystem.readAsStringAsync(`${root}catalog.json`)) as OfflineCatalog;
    const count = catalog.collections.reduce((sum, collection) => sum + collection.documents.length, 0);
    if (catalog.schemaVersion !== 1 || catalog.collections.length !== 5 || count !== manifest.documentCount) {
      throw new Error('Offline text catalog count does not match its manifest.');
    }
  }

  async getCatalog(): Promise<OfflineCatalog> {
    this.catalogCache ??= JSON.parse(await FileSystem.readAsStringAsync(`${this.root}catalog.json`)) as OfflineCatalog;
    return this.catalogCache;
  }

  async getDocument(collection: CollectionCode, uid: string): Promise<OfflineTextDocument> {
    const key = `${collection}/${uid}`;
    const cached = this.documentCache.get(key);
    if (cached) return cached;
    if (!/^[a-z][a-z0-9.-]*$/.test(uid)) throw new Error('Invalid sutta ID.');
    const raw = await FileSystem.readAsStringAsync(`${this.root}texts/${collection}/${uid}.json`);
    const doc = JSON.parse(raw) as OfflineTextDocument;
    if (doc.uid !== uid || doc.collection !== collection || !Array.isArray(doc.segments)) {
      throw new Error('The offline text file is invalid.');
    }
    if (this.documentCache.size >= 4) this.documentCache.delete(this.documentCache.keys().next().value!);
    this.documentCache.set(key, doc);
    return doc;
  }

  async getAudioPlaylist(collection: CollectionCode): Promise<OfflineAudioTrack[]> {
    const cached = this.audioCache.get(collection);
    if (cached) return cached;
    const raw = await FileSystem.readAsStringAsync(`${this.root}audio/${collection}.json`);
    const tracks = JSON.parse(raw) as OfflineAudioTrack[];
    this.audioCache.set(collection, tracks);
    return tracks;
  }

  async search(query: string, limit = 100): Promise<OfflineCatalogItem[]> {
    if (!this.searchCache) {
      this.searchCache = JSON.parse(await FileSystem.readAsStringAsync(`${this.root}search-index.json`)) as OfflineSearchIndex;
    }
    return searchOfflineCatalog(query, await this.getCatalog(), this.searchCache, limit);
  }
}

let installation: Promise<OfflineTextDatabase> | null = null;
function installOnce(onProgress: (progress: number) => void): Promise<OfflineTextDatabase> {
  if (!installation) {
    installation = OfflineTextDatabase.install(onProgress).catch(error => {
      installation = null;
      throw error;
    });
  }
  return installation;
}

export function useOfflineTextDatabase() {
  const [state, setState] = useState<OfflineDatabaseState>({ status: 'preparing', progress: 0 });
  const [attempt, setAttempt] = useState(0);
  const lastPercent = useRef(-1);
  const retry = useCallback(() => {
    installation = null;
    lastPercent.current = -1;
    setState({ status: 'preparing', progress: 0 });
    setAttempt(value => value + 1);
  }, []);

  useEffect(() => {
    let current = true;
    void installOnce(progress => {
      const percent = Math.round(progress * 100);
      if (current && percent !== lastPercent.current) {
        lastPercent.current = percent;
        setState({ status: 'preparing', progress });
      }
    }).then(database => {
      if (current) setState({ status: 'ready', database });
    }).catch(error => {
      if (current) setState({
        status: 'error',
        message: error instanceof Error ? error.message : 'Chưa mở được thư viện ngoại tuyến.',
        retry,
      });
    });
    return () => { current = false; };
  }, [attempt, retry]);

  return state;
}
