// Inlined in <head> by Base.astro so the right store is known before first paint (no layout shift).
// Plain browser script: no imports. Tested in tests/unit/app-promo.test.ts.
(() => {
  const root = document.documentElement;
  const userAgent = navigator.userAgent || '';
  const isIPadOS = /Macintosh/i.test(userAgent) && navigator.maxTouchPoints > 1;
  const isIOS = /iPhone|iPad|iPod/i.test(userAgent) || isIPadOS;
  const isAndroid = !isIOS && /Android/i.test(userAgent);
  root.dataset.appPlatform = isIOS ? 'ios' : isAndroid ? 'android' : 'other';

  // Inside our own app (COMPANION_USER_AGENT) every prompt is hidden: the reader already has it.
  if (/(?:^|\s)KinhTangPali\//.test(userAgent)) {
    root.dataset.appHost = 'native';
    return;
  }
  if (!isIOS && !isAndroid) return;

  // Safari draws Apple's own Smart App Banner from the apple-itunes-app meta tag; do not stack a second one.
  // Other iOS browsers and in-app web views (Facebook, Zalo…) ignore that tag, so they get ours.
  const isIOSSafari = isIOS && /Version\/[\d.]+.*Safari\//.test(userAgent)
    && !/CriOS|FxiOS|EdgiOS|OPiOS|OPT\/|GSA\/|DuckDuckGo|YaBrowser|coc_coc|FBAN|FBAV|Zalo/i.test(userAgent);
  if (isIOSSafari) return;

  try {
    if (Number(localStorage.getItem('app-banner-hidden-until')) > Date.now()) return;
  } catch { /* Storage blocked: showing the banner is still fine. */ }
  root.dataset.appBanner = 'show';
})();
