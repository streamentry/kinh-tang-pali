#!/usr/bin/env node
/**
 * Create the only cover files shipped by the static site. The checked source WebPs stay in
 * src/assets/covers for provenance, but the Astro bundle must not include those originals.
 */
import { createHash } from 'node:crypto';
import {
  existsSync, lstatSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, statSync, writeFileSync,
} from 'node:fs';
import { isAbsolute, join, relative, resolve, sep } from 'node:path';
import sharp from 'sharp';

const ROOT = process.cwd();
const REGISTRY_PATH = join(ROOT, 'source/sutta-covers.json');
const SOURCE_ROOT = resolve(ROOT, 'src/assets/covers');
const OUTPUT_ROOT = resolve(ROOT, 'public/_generated/covers');
const MANIFEST_PATH = resolve(ROOT, '.cache/cover-preview-manifest.json');
const GENERATOR_ID = 'sutta-cover-previews-v1';
const SAFE_OUTPUT = /^[a-f0-9]{64}-v\d+-\d+-q\d+\.(?:jpg|webp)$/;

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const registry = JSON.parse(readFileSync(REGISTRY_PATH, 'utf8'));
const config = registry.buildPreviews;
if (!config || config.version !== 1 || config.mastheadFormat !== 'jpeg' || config.thumbnailFormat !== 'webp') {
  throw new Error('Missing or unsupported buildPreviews configuration in source/sutta-covers.json.');
}

function readPreviousManifest() {
  if (!existsSync(MANIFEST_PATH)) return undefined;
  const manifest = JSON.parse(readFileSync(MANIFEST_PATH, 'utf8'));
  if (!Array.isArray(manifest.outputs)) throw new Error('Invalid cover preview manifest; preserve it and inspect before rebuilding.');
  return manifest;
}

function ensureOutputDirectory() {
  const publicGenerated = resolve(ROOT, 'public/_generated');
  if (existsSync(publicGenerated) && lstatSync(publicGenerated).isSymbolicLink()) {
    throw new Error('public/_generated is a symlink; refusing to write cover previews outside the repository.');
  }
  if (existsSync(OUTPUT_ROOT) && lstatSync(OUTPUT_ROOT).isSymbolicLink()) {
    throw new Error('public/_generated/covers is a symlink; refusing to overwrite an external directory.');
  }
  mkdirSync(OUTPUT_ROOT, { recursive: true });
}

function outputName(sha256, width, quality, format) {
  const extension = format === 'jpeg' ? 'jpg' : 'webp';
  return `${sha256}-v${config.version}-${width}-q${quality}.${extension}`;
}

function expectedVariants(cover) {
  const variants = new Map();
  for (const [requestedWidths, quality, format] of [
    [config.mastheadWidths, config.mastheadQuality, config.mastheadFormat],
    [config.thumbnailWidths, config.thumbnailQuality, config.thumbnailFormat],
  ]) {
    for (const requestedWidth of requestedWidths) {
      const width = Math.min(requestedWidth, cover.assetWidth);
      variants.set(`${width}:${quality}:${format}`, { width, quality, format, name: outputName(cover.sha256, width, quality, format) });
    }
  }
  return [...variants.values()].sort((a, b) => a.width - b.width || a.quality - b.quality);
}

const previous = readPreviousManifest();
const previousByName = new Map((previous?.outputs ?? []).map((item) => [item.name, item]));
const coversBySha = new Map();
for (const cover of registry.covers) {
  if (!cover.sha256 || !cover.assetWidth || !cover.assetHeight || !cover.asset) {
    throw new Error(`${cover.uid}: cover record lacks a checked asset identity or dimensions.`);
  }
  const source = resolve(ROOT, cover.asset);
  const sourceRelative = relative(SOURCE_ROOT, source);
  if (!sourceRelative || sourceRelative.startsWith(`..${sep}`) || sourceRelative === '..' || isAbsolute(sourceRelative)) {
    throw new Error(`${cover.uid}: source asset escapes src/assets/covers.`);
  }
  const existing = coversBySha.get(cover.sha256);
  if (existing && (existing.assetWidth !== cover.assetWidth || existing.assetHeight !== cover.assetHeight)) {
    throw new Error(`${cover.uid}: repeated source SHA has conflicting dimensions.`);
  }
  if (existing) existing.sourceAssets.push(cover.asset);
  else coversBySha.set(cover.sha256, { ...cover, sourceAssets: [cover.asset] });
}

ensureOutputDirectory();
const dirNames = readdirSync(OUTPUT_ROOT);
const unknownNames = dirNames.filter((name) => name !== '.manifest.json' && !SAFE_OUTPUT.test(name));
if (unknownNames.length) throw new Error(`Unexpected files in generated cover directory: ${unknownNames.slice(0, 5).join(', ')}`);
if (dirNames.includes('.manifest.json')) rmSync(join(OUTPUT_ROOT, '.manifest.json'));

let cursor = 0;
let reused = 0;
let generated = 0;
const outputRecords = [];
const uniqueCovers = [...coversBySha.values()];
const workerCount = Math.min(4, uniqueCovers.length);

async function worker() {
  while (cursor < uniqueCovers.length) {
    const cover = uniqueCovers[cursor++];
    const source = resolve(ROOT, cover.asset);
    const input = readFileSync(source);
    if (hash(input) !== cover.sha256) throw new Error(`${cover.uid}: source WebP SHA-256 differs from the registry.`);
    for (const sourceAsset of cover.sourceAssets.slice(1)) {
      const duplicate = readFileSync(resolve(ROOT, sourceAsset));
      if (hash(duplicate) !== cover.sha256) throw new Error(`${cover.uid}: duplicate source asset SHA-256 differs from the registry.`);
    }
    const metadata = await sharp(input, { limitInputPixels: false }).metadata();
    if (metadata.width !== cover.assetWidth || metadata.height !== cover.assetHeight) {
      throw new Error(`${cover.uid}: source WebP dimensions differ from the registry.`);
    }

    for (const variant of expectedVariants(cover)) {
      const target = join(OUTPUT_ROOT, variant.name);
      const old = previousByName.get(variant.name);
      let record;
      if (old && existsSync(target) && statSync(target).size === old.bytes) {
        const bytes = readFileSync(target);
        if (hash(bytes) === old.sha256) {
          record = old;
          reused += 1;
        }
      }
      if (!record) {
        const pipeline = sharp(input, { limitInputPixels: false })
          .rotate()
          .resize({ width: variant.width, withoutEnlargement: true });
        const bytes = variant.format === 'jpeg'
          ? await pipeline.jpeg({ quality: variant.quality, mozjpeg: true }).toBuffer()
          : await pipeline.webp({ quality: variant.quality, effort: 6 }).toBuffer();
        const temporary = `${target}.${process.pid}.tmp`;
        writeFileSync(temporary, bytes);
        renameSync(temporary, target);
        record = { name: variant.name, bytes: bytes.length, sha256: hash(bytes) };
        generated += 1;
      }
      outputRecords.push(record);
    }
  }
}

await Promise.all(Array.from({ length: workerCount }, () => worker()));

const sortedOutputs = outputRecords.sort((a, b) => a.name.localeCompare(b.name));
const outputBytes = sortedOutputs.reduce((sum, item) => sum + item.bytes, 0);
if (outputBytes > config.maxOutputBytes) {
  throw new Error(`Cover previews exceed the ${config.maxOutputBytes}-byte budget (${outputBytes} bytes).`);
}

const outputNames = new Set(sortedOutputs.map((item) => item.name));
for (const name of dirNames) {
  if (name !== '.manifest.json' && SAFE_OUTPUT.test(name) && !outputNames.has(name)) rmSync(join(OUTPUT_ROOT, name));
}
const manifest = {
  schema: 1,
  generator: GENERATOR_ID,
  source_assets: new Set(uniqueCovers.flatMap((cover) => cover.sourceAssets)).size,
  outputs: sortedOutputs,
  output_bytes: outputBytes,
  settings: config,
};
mkdirSync(resolve(ROOT, '.cache'), { recursive: true });
writeFileSync(MANIFEST_PATH, `${JSON.stringify(manifest, null, 2)}\n`);
console.log(`cover previews: ${manifest.source_assets} source paths, ${uniqueCovers.length} unique images, ${sortedOutputs.length} files, ${(outputBytes / 1e6).toFixed(1)} MB (${generated} generated, ${reused} reused)`);
