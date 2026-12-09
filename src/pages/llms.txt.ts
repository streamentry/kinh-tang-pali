/**
 * `llms.txt` (https://llmstxt.org): a plain-markdown map of the site for answer engines.
 * Built from the catalogue and the lock on every build, so counts and the licence cannot drift.
 * It names no tools (those live in `source/tooling.yaml` and the credits page) and states
 * per-text attribution rather than crediting one translator for a whole collection.
 */
import type { APIRoute } from 'astro';
import { COLLECTIONS, loadCatalog, projectContentLicense } from '../lib/canon/load';
import { withBase } from '../lib/url';
import { BRAND, SITE_EDITOR, SITE_NAME } from '../lib/seo';

export const GET: APIRoute = ({ site }) => {
  const url = (path: string) => new URL(withBase(path), site).href;
  const collections = COLLECTIONS.map((item) =>
    `- [${item.titleVi} (${item.titlePali})](${url(`sutta/${item.code}/`)}): ${loadCatalog(item.code).texts.length} mục đọc. ${item.description}`);
  const body = `# ${SITE_NAME}

> ${BRAND}: thư viện Kinh tạng Pāli (năm bộ Nikāya) tiếng Việt: đọc và nghe kinh Phật, đối chiếu từng đoạn (segment) với nguyên bản Pāli, bản tiếng Anh SuttaCentral và bản Việt hiện hành. Dự án và biên tập: ${SITE_EDITOR}.

- Nguồn chuẩn (authority) là Pāli Mahāsaṅgīti do SuttaCentral phân phối, ghim theo commit.
- Bản Việt mới của dự án được dịch lại từ Pāli; mỗi bài ghi trạng thái biên tập (draft / review / published) và lịch sử chấm chất lượng.
- Bản tham khảo được ghi đúng dịch giả theo từng bài (ví dụ Hòa thượng Thích Minh Châu, Bhikkhu Indacanda, Bhikkhu Sujato), không gộp một tên cho cả bộ.
- Bản dịch mới của dự án: ${projectContentLicense().spdx}. Bản tham khảo giữ điều khoản riêng; xem ${url('notice.txt')}.
- Mỗi bài có URL ổn định theo UID SuttaCentral: ${url('sutta/')}<bộ>/<uid>/ (ví dụ ${url('sutta/mn/mn1/')}). Khi trích dẫn, ghi UID và tên bài.

## Năm bộ Nikāya

${collections.join('\n')}

## Trang tham chiếu

- [Nguồn, giấy phép và ghi công](${url('credits/')}): edition đã ghim, dịch giả và điều khoản từng lớp.
- [Rubric và lịch sử đánh giá](${url('quality/')}): cách chấm và trạng thái từng bài.
- [NOTICE](${url('notice.txt')}): giấy phép dạng văn bản thuần.
- [Sitemap](${url('sitemap.xml')})
`;
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
