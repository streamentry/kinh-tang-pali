/**
 * Search (SEO) and answer-engine (GEO) metadata. Pure helpers so the wording, the length
 * limits and the JSON-LD shape are unit-tested instead of living inline in page markup.
 *
 * Nothing here may claim more than the page shows: no translator credit beyond what
 * `credits/` states, no tool names (those come from `source/tooling.yaml`), and the
 * project's own licence only for the project's own translation.
 */

/** The site name engines show (WebSite schema, og:site_name, homepage title); set by the editor 2026-12-09. */
export const SITE_NAME = 'Nghe Kinh Phật - Kinh Nikaya - Nghe Phật Pháp - Phật Giáo Nguyên Thuỷ';
/** Suffix of every other page title: the app's store name, short enough not to bury the page's own name. */
export const TITLE_SUFFIX = 'Nghe Kinh Phật - Kinh Nikaya';
/** The visible brand in the header and footer, and the project's name in credits and licences. */
export const BRAND = 'Kinh Tạng Pāli Việt';
/** `Page · Suffix`, the one shape the app and the native bridge strip back to the page name. */
export const pageTitle = (...parts: string[]): string => [...parts, TITLE_SUFFIX].join(' · ');
export const SITE_EDITOR = 'Lê Việt Hồng (Cư Sĩ Chánh Niệm)';
/** Google shows ~155–160 characters of a meta description; past that it truncates. */
export const DESCRIPTION_MAX = 160;

const segmenter = new Intl.Segmenter('vi', { granularity: 'grapheme' });
const graphemes = (text: string) => [...segmenter.segment(text)].map(part => part.segment);

/** Collapse whitespace and cut at a word boundary so the result fits `max` graphemes. */
export function clampDescription(text: string, max = DESCRIPTION_MAX): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  const chars = graphemes(clean);
  if (chars.length <= max) return clean;
  const cut = chars.slice(0, max - 1).join('');
  const atWord = cut.replace(/[\s,;:·–—-]+\S*$/u, '');
  return `${(atWord.length >= max * 0.6 ? atWord : cut).replace(/[\s,;:.·–—-]+$/u, '')}…`;
}

/** `mn1` → `MN 1`, `an1.1-10` → `AN 1.1-10`, `dhp1-20` → `DHP 1-20`. */
export function uidLabel(uid: string): string {
  const match = /^([a-z-]+?)(\d.*)$/i.exec(uid);
  return match ? `${match[1].toUpperCase()} ${match[2]}` : uid.toUpperCase();
}

/** First sentence of a summary, without markdown emphasis, for use inside a description. */
export function leadSentence(summary: string | undefined): string {
  if (!summary) return '';
  const text = summary.replace(/[*_`#>]/g, '').replace(/\s+/g, ' ').trim();
  const end = text.search(/[.!?…](\s|$)/u);
  return end === -1 ? text : text.slice(0, end + 1);
}

export interface SuttaSeoInput {
  uid: string;
  viTitle: string;
  paliTitle?: string;
  collectionVi: string;
  collectionPali: string;
  summary?: string;
  hasProjectTranslation: boolean;
  hasAudio: boolean;
}

export function suttaTitle(input: Pick<SuttaSeoInput, 'uid' | 'viTitle' | 'collectionVi'>): string {
  return pageTitle(`${input.viTitle} (${uidLabel(input.uid)})`, input.collectionVi);
}

export function suttaDescription(input: SuttaSeoInput): string {
  const pali = input.paliTitle && input.paliTitle !== input.viTitle ? ` (${input.paliTitle})` : '';
  const head = `${input.viTitle}${pali}, ${uidLabel(input.uid)}, ${input.collectionVi} – ${input.collectionPali}.`;
  const lead = leadSentence(input.summary);
  const offer = [
    input.hasAudio ? 'Nghe kinh và đọc' : 'Đọc',
    input.hasProjectTranslation ? 'bản dịch Việt mới,' : 'kinh văn',
    'đối chiếu Pāli từng đoạn.',
  ].join(' ');
  return clampDescription([head, offer, lead].filter(Boolean).join(' '));
}

export interface Crumb { name: string; url: string }

export function breadcrumbSchema(crumbs: Crumb[]) {
  return {
    '@type': 'BreadcrumbList',
    itemListElement: crumbs.map((crumb, index) => ({
      '@type': 'ListItem', position: index + 1, name: crumb.name, item: crumb.url,
    })),
  };
}

export interface SuttaSchemaInput extends SuttaSeoInput {
  url: string;
  collectionUrl: string;
  /** SPDX id of the project's content licence; only applied to the project's own translation. */
  projectLicenseSpdx?: string;
  audio?: { url: string; durationSeconds: number };
  image?: string;
}

const spdxUrl = (spdx: string) => `https://spdx.org/licenses/${spdx}.html`;

/** ISO-8601 duration for schema.org, e.g. 1234 s → `PT20M34S`. */
export function isoDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
  return `PT${h ? `${h}H` : ''}${m ? `${m}M` : ''}${s || (!h && !m) ? `${s}S` : ''}`;
}

/**
 * The sutta as a CreativeWork: the Vietnamese page is a translation of a Pāli text that is
 * part of a Nikāya. The editor is credited as editor, never as translator of reference layers.
 */
export function suttaSchema(input: SuttaSchemaInput) {
  const work: Record<string, unknown> = {
    '@type': 'CreativeWork',
    '@id': `${input.url}#kinh`,
    name: input.viTitle,
    alternateName: [input.paliTitle, uidLabel(input.uid)].filter(Boolean),
    url: input.url,
    inLanguage: 'vi',
    genre: 'Kinh Phật',
    about: { '@type': 'Thing', name: 'Phật giáo Nguyên thủy (Theravāda)' },
    isPartOf: { '@type': 'CreativeWorkSeries', name: `${input.collectionVi} (${input.collectionPali})`, url: input.collectionUrl },
    translationOfWork: { '@type': 'CreativeWork', name: input.paliTitle ?? uidLabel(input.uid), inLanguage: 'pi' },
  };
  if (input.summary) work.abstract = leadSentence(input.summary);
  if (input.image) work.image = input.image;
  if (input.hasProjectTranslation) {
    work.editor = { '@type': 'Person', name: SITE_EDITOR };
    if (input.projectLicenseSpdx) work.license = spdxUrl(input.projectLicenseSpdx);
  }
  if (input.audio) {
    work.audio = {
      '@type': 'AudioObject',
      name: `Nghe kinh: ${input.viTitle}`,
      contentUrl: input.audio.url,
      encodingFormat: 'audio/mpeg',
      inLanguage: 'vi',
      duration: isoDuration(input.audio.durationSeconds),
    };
  }
  return work;
}

/** Site-wide graph nodes, emitted on every page so engines can tie pages to one entity. */
export function siteSchema(homeUrl: string, logoUrl: string) {
  return {
    '@type': 'WebSite',
    '@id': `${homeUrl}#website`,
    url: homeUrl,
    name: SITE_NAME,
    alternateName: [TITLE_SUFFIX, BRAND, 'Kinh Tạng Pali Việt', 'Pali Canon in Vietnamese'],
    description: 'Thư viện Kinh tạng Pāli (năm bộ Nikāya) tiếng Việt: đọc và nghe kinh Phật, đối chiếu từng đoạn với nguyên bản Pāli.',
    inLanguage: 'vi',
    image: logoUrl,
    publisher: { '@type': 'Person', name: SITE_EDITOR },
  };
}
