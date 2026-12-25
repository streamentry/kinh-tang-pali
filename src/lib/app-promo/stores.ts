/**
 * The published iOS and Android apps, read from `apps/mobile/app-identity.json` so the site and the
 * store tooling share one record.
 */
import identity from '../../../apps/mobile/app-identity.json';

export type AppPlacement = 'banner' | 'app-page' | 'home' | 'sutta' | 'audio';

export const APP_NAME = identity.homeScreenNames.vi;
export const IOS_STORE_URL = identity.storeUrls.ios;

const appleId = /\/id(\d{6,12})$/.exec(new URL(IOS_STORE_URL).pathname)?.[1];
if (!appleId) throw new Error(`app-identity.json storeUrls.ios has no App Store id: ${IOS_STORE_URL}`);
export const APP_STORE_ID = appleId;

/** Play Console reports installs by this referrer, so placements can be compared without tracking readers on the site. */
export function androidStoreUrl(placement: AppPlacement): string {
  const url = new URL(identity.storeUrls.android);
  url.searchParams.set('referrer', new URLSearchParams({
    utm_source: 'website', utm_medium: placement, utm_campaign: 'app-install',
  }).toString());
  return url.href;
}

/** The production app's URL scheme (`scheme` in apps/mobile/app.config.ts). */
const APP_SCHEME = 'kinhtangpali';

/**
 * Safari's Smart App Banner. On a sutta page `app-argument` opens that sutta in the installed app; the
 * app's link parser (`apps/mobile/src/app-links.ts`) knows no other pages, so those just open the app.
 */
export function smartAppBanner(pagePath: string): string {
  const sutta = /\/sutta\/(dn|mn|sn|an|kn)\/([a-z][a-z0-9.-]*)\/$/.exec(pagePath);
  return `app-id=${APP_STORE_ID}${sutta ? `, app-argument=${APP_SCHEME}://sutta/${sutta[1]}/${sutta[2]}/` : ''}`;
}

/** schema.org MobileApplication nodes, one per platform, for the download page. */
export function mobileAppSchema(description: string) {
  return ([['iOS', IOS_STORE_URL], ['Android', identity.storeUrls.android]] as const).map(([operatingSystem, url]) => ({
    '@type': 'MobileApplication', '@id': `${url}#app`, name: identity.storeListings.vi.title, description, url, installUrl: url,
    operatingSystem, applicationCategory: 'BookApplication', inLanguage: ['vi', 'en'],
    offers: { '@type': 'Offer', price: '0', priceCurrency: 'VND' },
  }));
}
