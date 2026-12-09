import assert from 'node:assert/strict';
import test from 'node:test';
import {
  breadcrumbSchema, clampDescription, DESCRIPTION_MAX, isoDuration, leadSentence, pageTitle, SITE_NAME, siteSchema, TITLE_SUFFIX,
  suttaDescription, suttaSchema, suttaTitle, uidLabel,
} from '../../src/lib/seo';
import { faqSchema, homeFaq } from '../../src/lib/home-faq';

const base = {
  uid: 'mn1', viTitle: 'Kinh Pháp Môn Căn Bản', paliTitle: 'Mūlapariyāyasutta',
  collectionVi: 'Kinh Trung Bộ', collectionPali: 'Majjhima Nikāya',
  summary: 'Đức Phật phân tích cách tri giác sinh khởi. Câu thứ hai không được dùng.',
  hasProjectTranslation: true, hasAudio: true,
};

test('uid labels separate the collection prefix from the number', () => {
  assert.equal(uidLabel('mn1'), 'MN 1');
  assert.equal(uidLabel('an1.1-10'), 'AN 1.1-10');
  assert.equal(uidLabel('dhp1-20'), 'DHP 1-20');
});

test('descriptions never exceed the snippet length and cut at a word', () => {
  const long = 'kinh Phật '.repeat(60);
  const out = clampDescription(long);
  assert.ok([...out].length <= DESCRIPTION_MAX, String([...out].length));
  assert.ok(out.endsWith('…'));
  assert.ok(!/\s…$/.test(out));
  assert.equal(clampDescription('  ngắn   gọn '), 'ngắn gọn');
});

test('sutta title and description carry the keywords a reader searches for', () => {
  assert.equal(suttaTitle(base), 'Kinh Pháp Môn Căn Bản (MN 1) · Kinh Trung Bộ · Nghe Kinh Phật - Kinh Nikaya');
  const description = suttaDescription(base);
  assert.match(description, /Mūlapariyāyasutta/);
  assert.match(description, /Nghe kinh/);
  assert.match(description, /Pāli/);
  assert.ok([...description].length <= DESCRIPTION_MAX);
  // Internal status codes are not search copy.
  assert.doesNotMatch(suttaDescription({ ...base, summary: undefined }), /draft|published|not-started/);
  assert.doesNotMatch(suttaDescription({ ...base, hasAudio: false }), /Nghe/);
});

test('lead sentence stops at the first full stop', () => {
  assert.equal(leadSentence(base.summary), 'Đức Phật phân tích cách tri giác sinh khởi.');
  assert.equal(leadSentence(undefined), '');
});

test('the project licence and editor apply only to the project translation', () => {
  const input = { ...base, url: 'https://x/mn1/', collectionUrl: 'https://x/mn/', projectLicenseSpdx: 'CC0-1.0' };
  const own = suttaSchema(input);
  assert.equal(own.license, 'https://spdx.org/licenses/CC0-1.0.html');
  assert.deepEqual(own.editor, { '@type': 'Person', name: 'Lê Việt Hồng (Cư Sĩ Chánh Niệm)' });
  const reference = suttaSchema({ ...input, hasProjectTranslation: false });
  assert.equal(reference.license, undefined);
  assert.equal(reference.editor, undefined);
  assert.equal('translator' in own, false, 'no translator claim: reference translators are credited per text on the page');
});

test('audio is described only when the page has a player', () => {
  const withAudio = suttaSchema({ ...base, url: 'u', collectionUrl: 'c', audio: { url: 'https://a/mn1.mp3', durationSeconds: 1234 } });
  assert.deepEqual((withAudio.audio as { duration: string }).duration, 'PT20M34S');
  assert.equal(suttaSchema({ ...base, url: 'u', collectionUrl: 'c' }).audio, undefined);
  assert.equal(isoDuration(0), 'PT0S');
  assert.equal(isoDuration(3600), 'PT1H');
});

test('breadcrumbs are numbered from one in order', () => {
  const crumbs = breadcrumbSchema([{ name: 'A', url: 'a' }, { name: 'B', url: 'b' }]);
  assert.deepEqual(crumbs.itemListElement.map(item => item.position), [1, 2]);
});

test('site entity is stable across pages', () => {
  const site = siteSchema('https://x/', 'https://x/logo.png');
  assert.equal(site['@id'], 'https://x/#website');
});

test('homepage FAQ takes counts and licence from facts and mirrors them in JSON-LD', () => {
  const faq = homeFaq({
    collections: [{ titleVi: 'Kinh Trung Bộ', titlePali: 'Majjhima Nikāya', texts: 152 }, { titleVi: 'Kinh Tiểu Bộ', titlePali: 'Khuddaka Nikāya', texts: 2000 }],
    projectLicenseSpdx: 'CC0-1.0',
  });
  assert.match(faq[0].answer, /2\.152 mục đọc/);
  assert.ok(faq.some(entry => entry.answer.includes('CC0-1.0')));
  const schema = faqSchema(faq);
  assert.equal(schema.mainEntity.length, faq.length);
  assert.equal(schema.mainEntity[0].acceptedAnswer.text, faq[0].answer);
});

test('page titles end in the one suffix the app and native bridge strip', () => {
  assert.equal(pageTitle('Tìm kiếm'), `Tìm kiếm · ${TITLE_SUFFIX}`);
  const strip = (title: string) => title.replace(/ · (?:Kinh Tạng Pāli Việt|Nghe Kinh Phật - Kinh Nikaya)$/, '');
  assert.equal(strip(suttaTitle(base)), 'Kinh Pháp Môn Căn Bản (MN 1) · Kinh Trung Bộ');
  assert.ok(SITE_NAME.startsWith(TITLE_SUFFIX), 'site name and app name lead with the same phrase');
});
