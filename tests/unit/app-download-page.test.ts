import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

// Device detection itself is covered in app-promo.test.ts.
test('the app page has one prominent CTA per store and hides only the opposite mobile CTA', () => {
  const page = readFileSync('src/pages/app.astro', 'utf8');
  const buttons = readFileSync('src/components/AppStoreButtons.astro', 'utf8');
  const layout = readFileSync('src/layouts/Base.astro', 'utf8');
  const css = readFileSync('public/styles/global.css', 'utf8');
  assert.ok(page.includes('<AppStoreButtons'));
  assert.ok(buttons.includes('IOS_STORE_URL'));
  assert.ok(buttons.includes('androidStoreUrl(placement)'));
  assert.ok(layout.includes("{ label: 'Ứng dụng', path: 'app/' }"));
  assert.match(css, /html\[data-app-platform="ios"\] \.app-store-link--android/);
  assert.match(css, /html\[data-app-platform="android"\] \.app-store-link--ios/);
});
