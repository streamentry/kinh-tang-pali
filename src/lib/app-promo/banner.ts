/** Dismissal for the mobile app banner. Whether it shows at all is decided in `head.js` before first paint. */
const HIDDEN_UNTIL_KEY = 'app-banner-hidden-until';
const DAY_MS = 86_400_000;
/** Closing it means "not now"; tapping through usually means the app is installed. */
export const DISMISS_DAYS = 30;
export const CLICKED_DAYS = 180;

export function hideBannerUntil(days: number, storage: Pick<Storage, 'setItem'>, now = Date.now()): void {
  try { storage.setItem(HIDDEN_UNTIL_KEY, String(now + days * DAY_MS)); }
  catch { /* Private mode or blocked storage: it is still closed for this page. */ }
}

export function installAppBanner(): void {
  const banner = document.querySelector<HTMLElement>('[data-app-banner-bar]');
  if (!banner) return;
  // Reading `localStorage` itself can throw when storage is blocked, so go through a method.
  const storage = { setItem: (key: string, value: string) => localStorage.setItem(key, value) };
  banner.querySelector('[data-app-banner-close]')?.addEventListener('click', () => {
    hideBannerUntil(DISMISS_DAYS, storage);
    delete document.documentElement.dataset.appBanner;
    document.getElementById('main-content')?.focus({ preventScroll: true });
  });
  for (const link of banner.querySelectorAll('a')) {
    link.addEventListener('click', () => hideBannerUntil(CLICKED_DAYS, storage));
  }
}
