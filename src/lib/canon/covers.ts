/**
 * Per-sutta cover images, read from `source/sutta-covers.json`.
 *
 * The registry is the only place a cover is named: the page, the collection index and the
 * credits page all read from here, so an image can never appear without its author and
 * terms. Files are the verified derivatives written by `scripts/sutta-covers.mjs`.
 */
import registry from '../../../source/sutta-covers.json';

export interface SuttaCover {
  uid: string;
  collection: string;
  file: string;
  sourcePage: string;
  author: string | null;
  credit?: string | null;
  license: string;
  licenseShortName?: string;
  licenseUrl: string | null;
  titleVi: string;
  altVi: string;
  whyVi?: string;
  focus?: string;
  asset: string;
  assetWidth: number;
  assetHeight: number;
  sha256: string;
}

const covers = registry.covers as SuttaCover[];
const coverByUid = new Map<string, SuttaCover>(covers.map((entry) => [entry.uid, entry]));
const previewConfig = registry.buildPreviews as {
  version: number;
  mastheadFormat: 'jpeg';
  thumbnailFormat: 'webp';
  mastheadWidths: number[];
  mastheadQuality: number;
  thumbnailWidths: number[];
  thumbnailQuality: number;
  maxOutputBytes: number;
};

export const COVER_MASTHEAD_WIDTHS = previewConfig.mastheadWidths;
export const COVER_MASTHEAD_QUALITY = previewConfig.mastheadQuality;
export const COVER_MASTHEAD_FORMAT = previewConfig.mastheadFormat;
export const COVER_THUMBNAIL_WIDTHS = previewConfig.thumbnailWidths;
export const COVER_THUMBNAIL_QUALITY = previewConfig.thumbnailQuality;
export const COVER_THUMBNAIL_FORMAT = previewConfig.thumbnailFormat;

export interface CoverPreviewCandidate {
  width: number;
  path: string;
}

export function coverPreviewPath(cover: SuttaCover, requestedWidth: number, quality: number, format: 'jpeg' | 'webp'): string {
  const width = Math.min(requestedWidth, cover.assetWidth);
  const extension = format === 'jpeg' ? 'jpg' : 'webp';
  return `_generated/covers/${cover.sha256}-v${previewConfig.version}-${width}-q${quality}.${extension}`;
}

export function coverPreviewCandidates(
  cover: SuttaCover,
  requestedWidths: readonly number[],
  quality: number,
  format: 'jpeg' | 'webp',
): CoverPreviewCandidate[] {
  const widths = [...new Set(requestedWidths.map((width) => Math.min(width, cover.assetWidth)))].sort((a, b) => a - b);
  return widths.map((width) => ({ width, path: coverPreviewPath(cover, width, quality, format) }));
}

export const coverCollections: readonly string[] = registry.collections;
export const coverDerivativeNote: string = registry.derivative.note;

export function allCovers(): readonly SuttaCover[] {
  return covers;
}

/** The provenance record for a cover. Build previews live under ignored public output. */
export function coverFor(uid: string): SuttaCover | undefined {
  return coverByUid.get(uid);
}

/** Human licence label: public-domain marks read as words, CC ids as their usual spelling. */
export function licenceLabel(cover: Pick<SuttaCover, 'license' | 'licenseShortName'>): string {
  if (cover.license === 'PD') return 'Phạm vi công cộng';
  if (cover.license === 'CC0-1.0') return 'CC0';
  return cover.licenseShortName ?? cover.license.replace(/^CC-BY-SA-/, 'CC BY-SA ').replace(/^CC-BY-/, 'CC BY ');
}
