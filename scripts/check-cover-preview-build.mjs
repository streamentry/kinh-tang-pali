#!/usr/bin/env node
/** Verify the Pages build uses only the checked preview set, never raw cover source files. */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';

const ROOT = process.cwd();
const REGISTRY = JSON.parse(readFileSync(join(ROOT, 'source/sutta-covers.json'), 'utf8'));
const MANIFEST_PATH = join(ROOT, '.cache/cover-preview-manifest.json');
const DIST = resolve(ROOT, 'dist');
const PREVIEW_DIR = join(DIST, '_generated/covers');
const ASTRO_DIR = join(DIST, '_astro');
const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');

if (!existsSync(MANIFEST_PATH) || !existsSync(PREVIEW_DIR) || !existsSync(ASTRO_DIR)) {
  throw new Error('Build output or cover preview manifest is missing; run npm run build first.');
}

const manifest = JSON.parse(readFileSync(MANIFEST_PATH, 'utf8'));
if (manifest.generator !== 'sutta-cover-previews-v1' || !Array.isArray(manifest.outputs)) {
  throw new Error('Cover preview manifest is missing or has an unsupported generator version.');
}
const expected = new Set();
let bytesTotal = 0;
for (const output of manifest.outputs) {
  if (!/^[a-f0-9]{64}-v\d+-\d+-q\d+\.(?:jpg|webp)$/.test(output.name)) {
    throw new Error(`Unexpected preview filename in manifest: ${output.name}`);
  }
  const path = join(PREVIEW_DIR, output.name);
  if (!existsSync(path)) throw new Error(`Pages build is missing cover preview ${output.name}.`);
  const bytes = readFileSync(path);
  if (bytes.length !== output.bytes || hash(bytes) !== output.sha256) {
    throw new Error(`Pages cover preview identity differs from the manifest: ${output.name}.`);
  }
  expected.add(output.name);
  bytesTotal += bytes.length;
}

const builtNames = readdirSync(PREVIEW_DIR).filter((name) => name.endsWith('.jpg') || name.endsWith('.webp'));
if (builtNames.length !== expected.size || builtNames.some((name) => !expected.has(name))) {
  throw new Error(`Pages cover preview file set differs: expected ${expected.size}, found ${builtNames.length}.`);
}

const sourceNames = new Set(REGISTRY.covers.map((cover) => basename(cover.asset)));
const rawCoverFiles = readdirSync(ASTRO_DIR).filter((name) => name.endsWith('.webp')
  && sourceNames.has(name.replace(/\.[^.]+\.webp$/, '.webp')));
if (rawCoverFiles.length) {
  throw new Error(`Pages artifact still contains ${rawCoverFiles.length} raw source cover files; first: ${rawCoverFiles[0]}.`);
}

const configuredBudget = REGISTRY.buildPreviews.maxOutputBytes;
if (bytesTotal > configuredBudget) throw new Error(`Cover output is ${bytesTotal} bytes, above ${configuredBudget}.`);
console.log(`cover build: ${expected.size} exact preview files, ${(bytesTotal / 1e6).toFixed(1)} MB; no raw source covers in dist/_astro`);
