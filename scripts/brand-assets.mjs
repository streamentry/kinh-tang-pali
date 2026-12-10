import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

// One transparent ImageGen illustration feeds the web logo, favicons, and app.
const mark = JSON.parse(readFileSync('source/brand-mark.json', 'utf8'));
const tokens = JSON.parse(readFileSync('source/design-tokens.json', 'utf8'));
const source = readFileSync(mark.source);
const hash = data => createHash('sha256').update(data).digest('hex');
const sourceSha256 = hash(source);
if (sourceSha256 !== mark.sourceSha256) throw new Error('Buddha mark source changed. Update its SHA-256 in source/brand-mark.json.');
const colour = name => {
  const token = tokens[name];
  if (token?.$type !== 'color' || token.$value.colorSpace !== 'srgb' || token.$value.alpha !== 1) throw new Error(`Invalid brand colour: ${name}`);
  return '#' + token.$value.components.map(value => Math.round(value * 255).toString(16).padStart(2, '0')).join('');
};
const svg = content => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${mark.viewBox}">${content}</svg>\n`;
const image = (data, scale) => {
  const size = 64 * scale;
  const offset = (64 - size) / 2;
  return `<image href="data:image/png;base64,${data.toString('base64')}" x="${offset}" y="${offset}" width="${size}" height="${size}" preserveAspectRatio="xMidYMid meet"/>`;
};
const vectorAssets = logoMark => {
  const faviconMark = readFileSync('public/favicon-mark.png');
  return {
    faviconMark,
    logo: svg(image(logoMark, mark.webScale)),
    favicon: svg(`<rect width="64" height="64" fill="${colour(mark.iconBackground)}"/>${image(faviconMark, mark.faviconScale)}`),
    touchIcon: svg(`<rect width="64" height="64" fill="${colour(mark.iconBackground)}"/>${image(logoMark, 1)}`),
  };
};

if (process.argv.includes('--check')) {
  const logoMark = readFileSync('public/logo-mark.png');
  const { faviconMark, logo, favicon } = vectorAssets(logoMark);
  for (const [file, content] of Object.entries({ 'public/logo.svg': logo, 'public/favicon.svg': favicon })) {
    if (readFileSync(file, 'utf8') !== content) throw new Error(`${file} differs from the brand/token registries. Run npm run design:generate.`);
  }
  const raster = JSON.parse(readFileSync('source/brand-raster.lock.json', 'utf8'));
  const sourceHashes = {
    sourceSha256,
    logoMarkSha256: hash(logoMark),
    faviconMarkSha256: hash(faviconMark),
    logoSvgSha256: hash(logo),
    faviconSvgSha256: hash(favicon),
  };
  for (const [key, digest] of Object.entries(sourceHashes)) {
    if (raster[key] !== digest) throw new Error(`Brand source changed: ${key}. Run npm run design:generate.`);
  }
  for (const [file, digest] of Object.entries(raster.files)) {
    if (hash(readFileSync(file)) !== digest) throw new Error(`Brand raster changed: ${file}`);
  }
  console.log('Buddha logo and favicon assets match the image and design registries.');
} else {
  // Sharp is already part of the Astro image pipeline. The large source is kept
  // intact; web outputs use small transparent derivatives for fast page loads.
  const { default: sharp } = await import('sharp');
  const logoMark = await sharp(source).resize(512, 512).png().toBuffer();
  const faviconMark = await sharp(source).resize(64, 64).png().toBuffer();
  writeFileSync('public/logo-mark.png', logoMark);
  writeFileSync('public/favicon-mark.png', faviconMark);
  const vectors = vectorAssets(logoMark);
  writeFileSync('public/logo.svg', vectors.logo);
  writeFileSync('public/favicon.svg', vectors.favicon);
  const small = await sharp(Buffer.from(vectors.favicon)).resize(16, 16).png().toBuffer();
  const medium = await sharp(Buffer.from(vectors.favicon)).resize(32, 32).png().toBuffer();
  const touch = await sharp(Buffer.from(vectors.touchIcon)).resize(180, 180).png().toBuffer();
  const frames = [small, medium];
  const sizes = [16, 32];
  const header = Buffer.alloc(6 + 16 * frames.length);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(frames.length, 4);
  let offset = header.length;
  for (const [index, frame] of frames.entries()) {
    const entry = 6 + 16 * index;
    header[entry] = sizes[index]; header[entry + 1] = sizes[index];
    header.writeUInt16LE(1, entry + 4); header.writeUInt16LE(32, entry + 6);
    header.writeUInt32LE(frame.length, entry + 8); header.writeUInt32LE(offset, entry + 12);
    offset += frame.length;
  }
  const rasters = {
    'public/favicon.ico': Buffer.concat([header, ...frames]),
    'public/favicon-32.png': medium,
    'public/apple-touch-icon.png': touch,
  };
  for (const [file, data] of Object.entries(rasters)) writeFileSync(file, data);
  const sourceHashes = {
    sourceSha256,
    logoMarkSha256: hash(logoMark),
    faviconMarkSha256: hash(faviconMark),
    logoSvgSha256: hash(vectors.logo),
    faviconSvgSha256: hash(vectors.favicon),
  };
  const files = {
    'public/logo-mark.png': logoMark,
    'public/favicon-mark.png': faviconMark,
    ...rasters,
  };
  writeFileSync('source/brand-raster.lock.json', JSON.stringify({
    ...sourceHashes,
    files: Object.fromEntries(Object.entries(files).map(([file, data]) => [file, hash(data)])),
  }, null, 2) + '\n');
  console.log('Generated the compact Buddha logo, favicon, ICO, PNG and Apple touch icon.');
}
