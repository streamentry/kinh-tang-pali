import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import test from 'node:test';
import identity from '../../apps/mobile/app-identity.json' with { type: 'json' };
import { CLICKED_DAYS, DISMISS_DAYS, hideBannerUntil } from '../../src/lib/app-promo/banner';
import { androidStoreUrl, APP_STORE_ID, mobileAppSchema, smartAppBanner } from '../../src/lib/app-promo/stores';
import { resolveReadingAppLink } from '../../apps/mobile/src/app-links';
import { COMPANION_USER_AGENT } from '../../src/lib/native/protocol';

const headScript = readFileSync('src/lib/app-promo/head.js', 'utf8');
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko)';
const UA = {
  iosSafari: `${IPHONE} Version/18.0 Mobile/15E148 Safari/604.1`,
  iosChrome: `${IPHONE} CriOS/131.0.0.0 Mobile/15E148 Safari/604.1`,
  iosFacebook: `${IPHONE} Mobile/15E148 [FBAN/FBIOS;FBAV/490.0]`,
  ipadSafari: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15',
  android: 'Mozilla/5.0 (Linux; Android 15; Pixel 9) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
  windows: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
};

function run(userAgent: string, { maxTouchPoints = 0, hiddenUntil = null as string | null, blocked = false } = {}) {
  const dataset: Record<string, string> = {};
  runInNewContext(headScript, {
    navigator: { userAgent, maxTouchPoints },
    document: { documentElement: { dataset } },
    localStorage: { getItem: () => { if (blocked) throw new Error('SecurityError'); return hiddenUntil; } },
    Date, Number,
  });
  return dataset;
}

test('each device is offered its own store', () => {
  assert.equal(run(UA.iosSafari).appPlatform, 'ios');
  assert.equal(run(UA.iosChrome).appPlatform, 'ios');
  assert.equal(run(UA.ipadSafari, { maxTouchPoints: 5 }).appPlatform, 'ios');
  assert.equal(run(UA.android).appPlatform, 'android');
  assert.equal(run(UA.windows).appPlatform, 'other');
  assert.equal(run(UA.ipadSafari).appPlatform, 'other', 'a Mac without touch is a computer');
});

test('our banner shows on Android and non-Safari iOS, never on top of Apple\'s banner or on a computer', () => {
  for (const ua of [UA.android, UA.iosChrome, UA.iosFacebook]) assert.equal(run(ua).appBanner, 'show', ua);
  assert.equal(run(UA.iosSafari).appBanner, undefined);
  assert.equal(run(UA.ipadSafari, { maxTouchPoints: 5 }).appBanner, undefined);
  assert.equal(run(UA.windows).appBanner, undefined);
});

test('inside the companion app no prompt is shown', () => {
  const inside = run(`${UA.android} ${COMPANION_USER_AGENT}`);
  assert.equal(inside.appHost, 'native');
  assert.equal(inside.appBanner, undefined);
});

test('a closed banner stays closed until its date, and blocked storage does not break the page', () => {
  assert.equal(run(UA.android, { hiddenUntil: String(Date.now() + 60_000) }).appBanner, undefined);
  assert.equal(run(UA.android, { hiddenUntil: String(Date.now() - 60_000) }).appBanner, 'show');
  assert.equal(run(UA.android, { hiddenUntil: 'garbage' }).appBanner, 'show');
  assert.equal(run(UA.android, { blocked: true }).appBanner, 'show');
});

test('the date written on close is the one the head script reads', () => {
  const saved = new Map<string, string>();
  hideBannerUntil(DISMISS_DAYS, { setItem: (key, value) => { saved.set(key, value); } }, 0);
  const [[key, value]] = [...saved];
  assert.equal(value, String(DISMISS_DAYS * 86_400_000));
  assert.ok(headScript.includes(`'${key}'`));
  assert.ok(CLICKED_DAYS > DISMISS_DAYS);
  assert.doesNotThrow(() => hideBannerUntil(1, { setItem: () => { throw new Error('QuotaExceeded'); } }));
});

test('store links keep the published ids and tell Play Console where the install came from', () => {
  assert.equal(APP_STORE_ID, '6841761612');
  const url = new URL(androidStoreUrl('sutta'));
  assert.equal(url.searchParams.get('id'), 'io.github.streamentry.kinhtangpali');
  assert.equal(url.searchParams.get('referrer'), 'utm_source=website&utm_medium=sutta&utm_campaign=app-install');
  assert.deepEqual(mobileAppSchema('Mô tả').map(node => node.operatingSystem), ['iOS', 'Android']);
});

test('Safari\'s banner opens the same sutta through the app\'s own link parser', () => {
  const banner = smartAppBanner('/kinh-tang-pali/sutta/an/an1.1/');
  const argument = /^app-id=6841761612, app-argument=(\S+)$/.exec(banner)?.[1];
  assert.equal(resolveReadingAppLink(argument!, identity.urls.marketing, 'kinhtangpali'), `${identity.urls.marketing}sutta/an/an1.1/`);
  for (const path of ['/kinh-tang-pali/', '/kinh-tang-pali/sutta/mn/', '/kinh-tang-pali/audio/']) {
    assert.equal(smartAppBanner(path), 'app-id=6841761612', path);
  }
});

test('prompts sit on the home, sutta and audio pages, and are hidden in the app and in print', () => {
  for (const page of ['src/pages/index.astro', 'src/pages/audio.astro', 'src/pages/sutta/[collection]/[uid].astro']) {
    assert.match(readFileSync(page, 'utf8'), /<AppInvite placement="/, page);
  }
  const css = readFileSync('public/styles/global.css', 'utf8');
  assert.match(css, /html\[data-app-host="native"\] \[data-app-promo\] \{ display: none !important; \}/);
  assert.match(css, /@media print \{[\s\S]*\[data-app-promo\] \{ display: none !important; \}/);
});

test('the QR file was made for the download page of this site', () => {
  // The SVG records the URL it encodes; its modules were decoded back to that URL when it was generated.
  const page = new URL('app/', identity.urls.marketing).href;
  assert.ok(readFileSync('public/app-qr.svg', 'utf8').includes(`<!-- ${page} -->`));
});
