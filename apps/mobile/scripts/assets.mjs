import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import path from 'node:path';

const root = fileURLToPath(new URL('../../..', import.meta.url));
const app = fileURLToPath(new URL('..', import.meta.url));
const mark = JSON.parse(readFileSync(path.join(root, 'source/brand-mark.json'), 'utf8'));
const tokens = JSON.parse(readFileSync(path.join(root, 'source/design-tokens.json'), 'utf8'));
const source = readFileSync(path.join(root, mark.source));
const hash = value => createHash('sha256').update(value).digest('hex');
const sourceSha256 = hash(source);
if (sourceSha256 !== mark.sourceSha256) throw new Error('Buddha mark source hash differs from source/brand-mark.json.');
const color = key => '#' + tokens[key].$value.components.map(n => Math.round(n * 255).toString(16).padStart(2, '0')).join('');
const specSha256 = hash(JSON.stringify({ mark, foreground: tokens[mark.foreground], background: tokens[mark.iconBackground] }));
const dataUri = `data:image/png;base64,${source.toString('base64')}`;
const svg = (background, scale) => {
  const size = 64 * scale;
  const offset = (64 - size) / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">${background ? `<rect width="64" height="64" fill="${background}"/>` : ''}<image href="${dataUri}" x="${offset}" y="${offset}" width="${size}" height="${size}" preserveAspectRatio="xMidYMid meet"/></svg>`;
};
const sources = {
  'icon.png': [svg(color(mark.iconBackground), mark.appIconScale), 1024],
  'adaptive-icon.png': [svg(null, mark.adaptiveIconScale), 1024],
  'splash-icon.png': [svg(null, mark.splashScale), 256],
};
const directory = path.join(app, 'assets');
if (process.argv.includes('--check')) {
  const lock = JSON.parse(readFileSync(path.join(directory, 'brand.lock.json'), 'utf8'));
  if (lock.sourceSha256 !== sourceSha256 || lock.specSha256 !== specSha256) {
    throw new Error('Mobile brand source or sizing differs from the generated asset lock. Run npm run assets in apps/mobile.');
  }
  for (const [name, [sourceSvg]] of Object.entries(sources)) {
    if (lock.files?.[name]?.source !== hash(sourceSvg) || lock.files?.[name]?.file !== hash(readFileSync(path.join(directory, name)))) {
      throw new Error(`Stale mobile brand asset: ${name}. Run npm run assets in apps/mobile after npm ci at the repository root.`);
    }
  }
  console.log('Mobile app icons match the generated Buddha mark and design tokens.');
} else {
  const { default: sharp } = await import('sharp');
  mkdirSync(directory, { recursive: true });
  const lock = { sourceSha256, specSha256, files: {} };
  for (const [name, [sourceSvg, size]] of Object.entries(sources)) {
    const image = await sharp(Buffer.from(sourceSvg)).resize(size, size).png().toBuffer();
    writeFileSync(path.join(directory, name), image);
    lock.files[name] = { source: hash(sourceSvg), file: hash(image) };
  }
  writeFileSync(path.join(directory, 'brand.lock.json'), JSON.stringify(lock, null, 2) + '\n');
  console.log('Generated app icons from the Buddha mark used by the website.');
}
