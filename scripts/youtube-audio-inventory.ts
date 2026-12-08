/** Inventory the current reader's audio and retain the registered byte identities. */
import { existsSync, readFileSync } from 'node:fs';
import { loadAudio, loadEnglishAudioVersion } from '../src/lib/canon/audio';
import { loadEnglishAudioApprovalManifest } from '../src/lib/canon/english-audio-authorization';
import { composeDocument } from '../src/lib/canon/document';
import { COLLECTIONS, loadCatalog } from '../src/lib/canon/load';
import covers from '../source/sutta-covers.json';
import { parse as parseYaml } from 'yaml';

type Part = { url: string; bytes: number; sha256: string; duration_seconds: number };
type Asset = Part & {
  parts?: Part[];
  explanation_tracks?: Record<string, Asset>;
  segment_sources?: { source: string }[];
  source_sha256?: string;
  source_commit?: string;
  content_hash?: string;
  narration_profile_id?: string;
  narration_profile_sha256?: string;
  transcript_policy?: string;
  audience_variant?: string;
  selected_review_id?: string;
  review_date?: string;
  english_project_meta_sha256?: string;
  source_dependencies?: { path: string; sha256: string }[];
};

const coverByUid = new Map(covers.covers.map(cover => [cover.uid, cover]));
const read = (path: string): Asset | null => existsSync(path)
  ? JSON.parse(readFileSync(path, 'utf8')) as Asset : null;
const englishTitleFor = (collection: string, uid: string): string | null => {
  const path = `content/meta/en/${collection}/${uid}.yaml`;
  if (!existsSync(path)) return null;
  const meta = parseYaml(readFileSync(path, 'utf8')) as { englishTitle?: unknown } | null;
  return typeof meta?.englishTitle === 'string' && meta.englishTitle.trim()
    ? meta.englishTitle.trim() : null;
};
const approval = loadEnglishAudioApprovalManifest(process.cwd());
const tracks = [];
const holds = [];
for (const collection of COLLECTIONS) {
  for (const [index, item] of loadCatalog(collection.code).texts.entries()) {
    const uid = item.uid;
    const vi = read(`content/audio/${uid}.json`);
    const en = read(`content/audio/en/${collection.code}/${uid}.json`);
    const document = composeDocument(collection.code, uid);
    const audio = loadAudio(document, approval);
    const versions = audio?.versions ?? (en ? [loadEnglishAudioVersion(document, approval)].filter(Boolean) : []);
    const visible = new Set<string>(versions.flatMap(version => {
      const id = version?.id;
      return typeof id === 'string' ? [id] : [];
    }));
    const registrations = new Map(Object.entries(vi?.explanation_tracks ?? {}));
    if (vi) registrations.set('original', vi);
    if (en) registrations.set('english-standard', en);
    for (const [edition, asset] of registrations) {
      const language = edition === 'english-standard' ? 'en' : 'vi';
      const key = `${collection.code}/${uid}/${edition}`;
      if (!visible.has(edition)) {
        holds.push({ key, reason: 'Registration unavailable in the current reader' });
        continue;
      }
      const parts = (asset.parts ?? [asset]).map(({ url, bytes, sha256, duration_seconds }) =>
        ({ url, bytes, sha256, duration_seconds }));
      if (!parts.length || parts.some(part => !Number.isSafeInteger(part.bytes) || part.bytes <= 0
        || !/^[0-9a-f]{64}$/.test(part.sha256) || !part.url.startsWith('https://')
        || !Number.isFinite(part.duration_seconds) || part.duration_seconds <= 0)) {
        holds.push({ key, reason: 'Invalid registered part identity' });
        continue;
      }
      const cover = coverByUid.get(uid) ?? null;
      if (cover && cover.collection !== collection.code) throw new Error(`Cover collection differs for ${uid}`);
      const englishTitle = language === 'en' ? englishTitleFor(collection.code, uid) : null;
      const sourceIdentity = Object.fromEntries(Object.entries({
        source_sha256: asset.source_sha256,
        source_commit: asset.source_commit,
        content_hash: asset.content_hash,
        narration_profile_id: asset.narration_profile_id,
        narration_profile_sha256: asset.narration_profile_sha256,
        transcript_policy: asset.transcript_policy,
        audience_variant: asset.audience_variant,
        selected_review_id: asset.selected_review_id,
        review_date: asset.review_date,
        english_project_meta_sha256: asset.english_project_meta_sha256,
        source_dependencies: asset.source_dependencies,
      }).filter(([, value]) => value !== undefined));
      tracks.push({
        key, uid, collection: collection.code, order: index + 1, edition, language,
        title: language === 'vi' ? document.viTitle : englishTitle || document.paliTitle || uid.toUpperCase(),
        titleSource: language === 'en' ? (englishTitle ? 'english-editorial-metadata' : 'pali-title-fallback') : 'vietnamese-project-metadata',
        collectionTitle: language === 'vi' ? collection.titleVi : collection.titlePali,
        suttaUrl: `https://streamentry.github.io/kinh-tang-pali/sutta/${collection.code}/${uid}/`,
        sourceKinds: language === 'en' ? [...new Set(en?.segment_sources?.map(row => row.source) ?? [])] : ['vietnamese-project'],
        reviewStatus: versions.find(version => version?.id === edition)?.review_status,
        cover, parts, sourceIdentity,
      });
    }
  }
}
process.stdout.write(JSON.stringify({ schema: 1, tracks, holds }) + '\n');
