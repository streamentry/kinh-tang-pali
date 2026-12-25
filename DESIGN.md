# Thiết kế Kinh Tạng Pāli Việt

Chuẩn giao diện của repository, lập ngày 2026-10-10. Đọc tài liệu này trước khi sửa
trang, component, CSS, điều hướng hoặc hành vi đọc. Chuẩn dịch và provenance trong
`skill/translation.md` cùng các invariants của `AGENTS.md` luôn có ưu tiên cao hơn
một lựa chọn trình bày.

## 1. Mục đích và hướng thiết kế

Đây là thư viện kinh văn và công cụ đối chiếu, phục vụ người đọc lâu, người tra cứu
thuật ngữ và người kiểm chứng bản dịch. Giao diện cần thanh nhã, tinh tế và khiêm
tốn: dễ vào bài, đọc được lâu, biết rõ mình đang đọc bản nào. Kinh văn là trung tâm.
Không dùng hiệu ứng hoặc hình ảnh để tạo cảm giác uy quyền tâm linh.

Ngôn ngữ thị giác: thư viện biên tập đương đại; chữ serif có nhịp thoáng, điều hướng
sans nhỏ gọn, nền sáng hơi xanh, nét phân cách mảnh, xanh lá trầm cho hành động.
Nét đẹp đến từ tỷ lệ chữ, khoảng trắng và sự nhất quán, không từ trang trí.

- `DESIGN_VARIANCE: 3`: bố cục ổn định; trang chủ có phân cấp ưu tiên Trung Bộ.
- `MOTION_INTENSITY: 1`: chỉ phản hồi tương tác; không có chuyển động tự chạy.
- `VISUAL_DENSITY: 4`: mục lục gọn; kinh văn thoáng; metadata có thể mở khi cần.
- Một theme sáng cho toàn site. Chưa triển khai dark mode; không đưa từng khối tối
  vào trang sáng, không tự đảo màu theo hệ điều hành khi chưa kiểm tra đủ mọi lớp.
- Không thêm ảnh hay họa tiết thiêng chỉ để làm đầy bố cục. Ngoại lệ đã được người
  biên tập yêu cầu ngày 2026-10-10: ảnh Samadhi Buddha (Anuradhapura, Sri Lanka) trong
  hero và tranh Thầy Minh Tuệ ở mục tri ân. Giữ nguyên hình, không tạo hào quang,
  không ghép hình hay diễn giải hình tượng thành chứng cứ về quả vị. Lời tri ân giữ
  nguyên giọng người biên tập và nằm trước phần nguồn.
- Ngoại lệ thứ hai, do người biên tập yêu cầu: **mỗi bài Trường Bộ và Trung Bộ có một ảnh bìa
  riêng** (186 bài), và các bộ Tăng Chi Bộ, Tương Ưng Bộ, Tiểu Bộ cũng có ảnh bìa WebP từ
  Wikimedia Commons (cho phép các bài gần hoặc liên quan trong cùng bộ dùng chung ảnh). Quy tắc ở §6.1.

## 2. Cơ sở kỹ thuật đang áp dụng trong năm 2026

Không có một “chuẩn thẩm mỹ 2026” duy nhất. Đây là hệ thiết kế riêng của dự án,
không phải bản triển khai Material, Fluent, Liquid Glass hay một chứng nhận WCAG.
Nền tảng có thể kiểm chứng:

- [DTCG Format 2025.10](https://www.w3.org/community/reports/design-tokens/CG-FINAL-format-20251028/):
  định dạng token ổn định của W3C Community Group; **không phải W3C Recommendation**.
  Dự án dùng `$type` / `$value`, màu `srgb`, dimension và font family theo định dạng đó.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): lấy AA làm mục tiêu tiếp cận,
  kiểm contrast, bàn phím, zoom, reflow và trạng thái có tên. Không tuyên bố toàn bộ
  site đạt chứng nhận chỉ từ unit tests hoặc một lần chụp màn hình.
- [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html),
  [Target size minimum](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html),
  [Focus not obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html).
  Điều khiển độc lập của dự án dùng chiều cao ít nhất 44px; đây là lựa chọn rộng hơn
  mức tối thiểu 24px của 2.5.8, không phải mô tả sai ngưỡng AA.

Giữ Astro và CSS thuần. Không thêm framework UI, thư viện animation hoặc runtime
client để đạt một hiệu ứng vốn làm được bằng HTML/CSS. Progressive enhancement:
kinh văn, nguồn, giấy phép và lịch sử chất lượng có mặt trong HTML trước JavaScript.

## 3. Nguồn chuẩn và cách thay đổi

| Tệp | Trách nhiệm |
| --- | --- |
| `source/design-tokens.json` | Giá trị chuẩn duy nhất của màu, khoảng cách, radius, font, measure, duration |
| `source/brand-mark.json` | Asset hình Buddha đã sinh, SHA-256, token màu và tỷ lệ dùng cho logo / favicon |
| `source/brand-mark-buddha.png` | Hình silhouette trong suốt, nguồn chung cho web và app |
| `scripts/brand-assets.mjs` | Sinh SVG, ICO, PNG và Apple touch icon; kiểm nguồn / hash raster |
| `public/logo-mark.png` | Bản 512px trong suốt dùng ở header và footer |
| `src/components/BrandMark.astro` | Dấu chung trong header và footer, đường dẫn theo base của site |
| `scripts/design-tokens.mjs` | Sinh CSS và kiểm sự đồng nhất với registry |
| `public/styles/tokens.css` | CSS sinh tự động; không chỉnh tay |
| `public/styles/fonts.css` | Font tự lưu trữ và unicode range |
| `public/styles/global.css` | Reset, shell, component, responsive, reduced motion và print |
| `src/layouts/Base.astro` | Điều hướng, skip link, metadata và footer chung |
| `source/visual-assets.json` | Nguồn, tác giả, điều khoản và SHA-256 từng hình trang chủ |
| `src/assets/home/` | Bản hình gốc đã kiểm tra, tối ưu WebP responsive qua `HomeImage.astro` |
| `source/sutta-covers.json` | Ảnh bìa bài kinh: tệp Commons, tác giả, giấy phép, SHA-1 bản gốc, SHA-256 bản lưu, chú thích, alt, điểm lấy nét |
| `scripts/sutta-covers.mjs` | Tải ảnh bìa, đối chiếu lại giấy phép và SHA-1 với Commons, sinh WebP 1600px; `--check` chạy trong `design:check` |
| `scripts/generate-cover-previews.mjs` | Tạo preview JPEG/WebP responsive từ ảnh bìa đã kiểm; sinh trong thư mục public bị ignore và chặn vượt ngân sách |
| `scripts/check-cover-preview-build.mjs` | Xác minh mọi preview được đóng gói, đúng SHA, không kèm ảnh nguồn, và nằm trong ngân sách |
| `src/assets/covers/` | Bản WebP đã kiểm của từng ảnh bìa (tối đa 1600px); chỉ dùng làm nguồn build, không bundle bản gốc vào Pages |
| `src/components/SuttaMasthead.astro` | Ảnh bìa, tiêu đề, tên Pāli, dòng thông tin của trang đọc |
| `src/components/SuttaNeighbours.astro` | Bài trước / bài tiếp ở cuối trang đọc, kèm ảnh bìa thu nhỏ |
| `public/fonts/` | WOFF2 cùng giấy phép SIL OFL và provenance phiên bản |

Sửa registry → `npm run design:generate` → `npm run design:check`.
CI kiểm generated CSS khớp byte-for-byte. Mọi component dùng semantic token;
không viết hex, font stack hoặc palette riêng vào style cục bộ. Không chồng một
stylesheet “v2 overrides” lên kiểu cũ. Sửa component tại nguồn chung.
Logo là silhouette Đức Phật ngồi thiền do ImageGen tạo riêng cho dự án. Đây là dấu
nhận diện hiện đại, không phải ảnh lịch sử, biểu tượng cổ hay dấu chứng nhận. Giữ
hình đơn sắc theo token accent trên nền giấy; không thêm hào quang, chữ, texture hoặc
chi tiết nghi lễ. Tên đầy đủ vẫn dùng chữ Noto Serif thật, giữ đủ dấu Việt/Pāli.
Favicon dùng cùng hình trên nền giấy; có SVG, ICO 16/32px, PNG 32px và Apple touch
icon 180px. `design:generate` sinh cả token lẫn bộ nhận diện; `design:check` kiểm
asset nguồn, hash và mọi raster theo registry.
Chi tiết cách dùng tại [`docs/brand.md`](docs/brand.md).

## 4. Token và màu

| Token | Giá trị | Vai trò |
| --- | --- | --- |
| `--paper` | `#f9faf7` | Nền site |
| `--surface` | `#ffffff` | Input, bảng, vùng cần nền riêng |
| `--surface-soft` | `#f0f3ed` | Tóm tắt và phản hồi hover nhẹ |
| `--ink` | `#26352d` | Chữ kinh và tiêu đề |
| `--muted` | `#59675e` | Chữ phụ vẫn phải đọc được |
| `--line` | `#d8dfd6` | Phân cách cấu trúc; không dùng làm viền duy nhất của input |
| `--control-border` | `#849488` | Viền điều khiển có contrast riêng |
| `--accent` | `#355c46` | Liên kết, hành động, focus |
| `--accent-hover` | `#254733` | Hover hành động chính |
| `--accent-soft` | `#e7eee5` | Trung Bộ ưu tiên và bản của dự án |
| `--warning` | `#735521` | Draft, gap, chưa nghe duyệt |
| `--warning-soft` | `#f5efe2` | Nền cảnh báo |
| `--reference` | `#56636b` | Chữ bản tham khảo |
| `--reference-soft` | `#edf0f2` | Nhãn tham khảo |

Màu trạng thái là ngữ nghĩa, không phải accent trang trí thứ hai. Không giảm opacity
của văn bản thiết yếu. Nhãn chữ phải giải thích trạng thái; màu không tự mang nghĩa.
Contrast chữ thường tối thiểu 4.5:1; viền input và focus 3:1 trên nền kề. Viền phân
cách thuần trang trí không mang yêu cầu contrast của một điều khiển.

## 5. Typography

**Noto Serif** dùng cho tiêu đề, kinh văn, Pāli và bản Việt nguyên bài. Bộ chữ hỗ trợ
Vietnamese và Latin extended, gồm dấu Pāli; giọng nghiêm túc của một ấn bản, không
mô phỏng thư pháp. **Be Vietnam Pro** dùng cho điều hướng, thao tác, nguồn và metadata.
`ui-monospace` chỉ dành cho UID, hash và code.

Font tự lưu trữ từ Fontsource 5.3.0, dùng `font-display: swap`; không gọi Google Fonts
khi người đọc tải trang. Chỉ tải subset có ký tự được dùng. Font giữ giấy phép SIL
OFL riêng; không thuộc CC0 của bản dịch. Xem `public/fonts/README.md` và hai notice OFL.

| Thành phần | Size | Line-height | Weight |
| --- | --- | --- | --- |
| Trang chủ H1 | 2.5–3.65rem fluid | 1.3 | serif 400 |
| H1 trang khác | 2.25–3.75rem fluid | 1.3 | serif 400 |
| H2 | 1.5–2.1rem | 1.4 | serif 400 |
| Kinh văn, chế độ Chỉ Việt | 1.1875rem desktop, 1.125rem phone | 1.95 | serif 400 |
| Các cột đối chiếu | 1.0625rem | 1.9 | serif 400 |
| Giao diện và chú giải | .8125–1rem | 1.7–1.85 | sans 400 / 600 |
| Nhãn rất ngắn, metadata | .625–.75rem | ≥1.6 | sans 400 / 600 |

Không dùng chữ nhỏ cho chỉ dẫn dài hoặc kinh văn. Không letter-spacing âm vào body
hoặc cắt dấu tiếng Việt bằng line-height quá sát. Không in hoa cả câu; eyebrow ngắn
được phép. Không đặt font-size theo `vw` đơn thuần: dùng `clamp` có sàn `rem`.
Chiều rộng đọc Việt tối đa `--reading-measure: 43rem`; lede khoảng 62ch.

## 6. Bố cục, khoảng cách và hình khối

- Measure site: 76rem; padding hai bên 1.25–3rem. Trang tìm kiếm hẹp hơn (62rem).
- Thang khoảng cách: .25, .5, .75, 1, 1.5, 2, 3, 4, 6rem.
- Radius: .25rem cho điều khiển / nhãn; .5rem cho nhóm chức năng. Không pill tùy tiện.
- Không shadow và gradient trang trí. Nền đặc giữ contrast ổn định.
- Homepage: hero chữ và ảnh Phật cạnh nhau trên desktop, xếp dọc trên mobile
  → thư viện năm bộ → tri ân kèm tranh do người biên tập chọn →
  nguồn / phương pháp → danh sách công cụ mở theo yêu cầu → minh bạch / liên hệ.
- Trung Bộ xuất hiện đầu tiên và có nền ưu tiên nhẹ; bốn bộ còn lại là directory
  hai cột desktop, một cột mobile. Số liệu lấy từ `collectionProgress`, không viết tay.
- Footer chia liên kết hữu ích và attribution thành hai lớp dễ đọc; giữ nội dung
  nguồn / dịch giả / giấy phép thật, không bỏ sự thật để có footer ngắn.

### Hình ảnh đã được chọn

Ảnh Phật là tượng Samadhi tại Anuradhapura, Sri Lanka, thuộc bối cảnh Phật giáo
Sri Lanka; dùng để đáp ứng lựa chọn Theravāda của người biên tập. Tượng là hình
thể hiện Đức Phật ngồi thiền, không phải chân dung lịch sử chính xác. Tông đá nâu
vàng và lá xanh hòa với nền giấy nâu của tranh Minh Tuệ và accent xanh của site.
Nguồn kiểm chứng hiện vật: [Sri Lanka Tourism](https://srilanka.travel/buddhist-places/attractions.php).
Ảnh do Price Zero chụp, [trang tệp và CC0 của tác giả](https://commons.wikimedia.org/wiki/File:Samadhi_Statue_Anuradhapura.jpg).

Tranh Minh Tuệ lấy từ đúng URL người biên tập cung cấp, trang nguồn
[Bán Tranh](https://bantranh.com/pd/thay-thich-minh-tue/). Tác giả và giấy phép chưa
xác minh được: ghi `NOASSERTION`, không nhận đây là ảnh CC0 của dự án. Không đọc
chữ ký rồi đoán tên tác giả. Việc ghi nguồn không chuyển tác quyền cho website.

Hai hình giữ đủ khung gốc, có alt, kích thước và caption nguồn; không crop mất
chữ ký, không phủ text lên hình, không dùng filter để giả màu tác phẩm. Hero tải
ảnh ưu tiên; hình tri ân lazy-load. Astro sinh WebP 400/800px tại build để tránh
hotlink và ảnh gốc nhiều megabyte trên điện thoại. Nguồn/điều khoản của hình vẫn
độc lập với giấy phép code, bản dịch và font; trang Nguồn phải đọc từ registry.

### 6.1 Ảnh bìa bài kinh (DN, MN, SN, AN, KN)

Mục đích: cho mỗi bài một gương mặt riêng, giúp người đọc nhận ra bài và bối cảnh, với
không khí tĩnh lặng, trang nghiêm — có định có tuệ — chứ không phải trang trí.

- **Nguồn duy nhất là Wikimedia Commons**, chỉ nhận phạm vi công cộng, CC0, CC BY, CC BY-SA.
  Loại NC, ND, GFDL đơn lẻ, giấy phép không rõ, ảnh có hình mờ hay chữ, ảnh do AI tạo.
  Mọi giấy phép CC BY* phải có tác giả. Ở DN và MN mỗi tệp Commons dùng cho đúng một bài;
  ở AN, SN và KN các bài gần hoặc liên quan trong cùng phẩm/nhóm có thể dùng chung một ảnh
  và cùng bản lưu WebP. Không dùng lại ảnh giữa các bộ kinh khác nhau.
- **Ưu tiên**: phù điêu, bích họa cổ đúng tích của bài (Bharhut, Sāñcī, Gandhāra, Amarāvatī,
  Ajanta, Borobudur…), rồi ảnh thánh tích đúng nơi bài kinh được thuyết (Linh Thứu, Kỳ-đà Lâm,
  Câu-thi-na, Vương Xá…), rồi hình ảnh đúng ví dụ hay chủ đề của bài. Giọng Theravāda:
  không dùng biểu tượng riêng của Đại thừa / Kim cương thừa, không kitsch, không đám đông du
  khách, không cận mặt người tại gia nhận diện được.
- Chú thích chỉ nói điều trang Commons xác nhận; không gán một phù điêu cho một tích khi nguồn
  không nói vậy. Ảnh là minh họa, không phải chứng cứ lịch sử về sự kiện trong kinh.
- Bản lưu trong repo là WebP rộng tối đa 1600px, làm từ bản gốc đã đối chiếu SHA-1 của
  Commons. Không chỉnh màu, không filter, không ghép, không phủ chữ lên ảnh. Ảnh được cắt khung
  rộng bằng `object-fit` với điểm lấy nét `focus`; bản gốc đủ khung vẫn mở được từ chú thích.
- Tác giả và giấy phép in ngay dưới ảnh, và trang Nguồn liệt kê đủ từ registry.
- Bố cục: ảnh 21:9 trên desktop, 16:9 dưới 1100px, 3:2 tràn lề trên điện thoại. Trang đọc và
  `og:image` dùng chung preview JPEG 480/960px; mục lục dùng WebP 144/240px.
  Chiều rộng và quality nằm trong `source/sutta-covers.json`. Preview được tạo từ ảnh nguồn đã kiểm
  ở build time; Pages chỉ chứa preview, không chứa toàn bộ ảnh nguồn 1600px.
  Trên màn rộng,
  thẻ tiêu đề nền giấy chồng lên mép dưới ảnh — lớp chồng thay cho shadow hay gradient; chữ
  luôn nằm trên nền giấy nên contrast không phụ thuộc ảnh. Ảnh bìa tải ưu tiên (LCP),
  ảnh thu nhỏ ở mục lục và bài liền kề lazy-load. Ảnh bìa cũng là `og:image` của trang.
- Thêm/đổi ảnh: sửa registry → `npm run covers:fetch` → `npm run design:check` và
  `tests/unit/sutta-covers.test.ts`.

## 7. Component và trạng thái

**Điều hướng.** Logo chữ về trang chủ; links chính có `aria-current="page"` khi khớp
trang. Skip link đến `#main-content`; mỗi trang có một main focusable. Không giấu
links cần thiết vào menu chỉ dùng JavaScript. Header không sticky; toolbar reader
mới sticky trên desktop.

**Button / input.** Cao ≥44px, font kế thừa, góc .25rem. Một primary xanh trầm cho
hành động chính. Hành động phụ có thể là link; không biến mọi link thành button.
Mọi trạng thái hover, active, focus phải nhìn thấy; focus 2px với offset 4px. Không
outline:none cho điều khiển. Trường tìm kiếm có label thật, không chỉ placeholder.

**Disclosure.** Dùng `details/summary` native cho nguồn, toàn văn và lịch sử đánh giá.
Không triển khai accordion bằng div. Collapsed không đồng nghĩa dữ liệu bị bỏ khỏi
HTML. Nhóm công cụ trên homepage mặc định gọn; người đọc vẫn mở được toàn bộ credit.

**Mục lục.** UID nhỏ, tên bài serif, trạng thái nhãn chữ. Trên điện thoại, trạng thái
xuống hàng dưới tên; UID không đẩy tên ra khỏi màn hình. Hit area là cả hàng.

**Bảng.** Bảng nguồn / rubric dài đặt trong vùng scroll có tên và `tabindex="0"`,
để bàn phím có thể cuộn ngang mà không gây overflow toàn trang. Giữ `th` và scope.
Không đổi dữ liệu thành ảnh hoặc cắt nội dung ở mobile.

**Tìm kiếm.** Giữ cả bốn bản trong index và bộ lọc; loading, không có kết quả, chọn
rỗng và lỗi đều có status `aria-live`. Thông báo cho người đọc bằng tiếng Việt;
không hướng người đọc chạy lệnh build. Không bịa kết quả hoặc thống kê.

**Gợi ý tải ứng dụng.** Mục đích: người đọc biết có app và tới đúng cửa hàng của máy mình trong
một chạm. Liên kết đọc từ `apps/mobile/app-identity.json`, không gõ tay vào trang.

| Người đọc | Thấy gì |
| --- | --- |
| iPhone / iPad, Safari | Smart App Banner của Apple (`apple-itunes-app`), mở đúng bài nếu đã cài app |
| iPhone / iPad, trình duyệt khác; Android | `AppBanner`: một dải gọn trên header, một nút đúng cửa hàng |
| Máy tính | Cả hai cửa hàng và mã QR tới `/app/` |
| Trong app của dự án | Không hiện gợi ý nào |

`AppInvite` đặt ở chỗ nghỉ tự nhiên: sau thư viện trên trang chủ, sau bài trước / bài tiếp ở trang
kinh, cuối trang Audio. Không dùng popup, lớp phủ, dải dính hay lời thúc ép; không che kinh văn.
Dải trên header quyết định trước lần vẽ đầu (`src/lib/app-promo/head.js`) nên không đẩy bố cục;
đóng thì ẩn 30 ngày, đã bấm tải thì ẩn 180 ngày. Chỉ nêu tính năng app thật sự có.
Link Google Play mang `referrer` theo vị trí để Play Console so sánh lượt cài; site không ghi thêm dữ liệu.

**Audio.** Cùng palette / radius / control height. Nhãn đang chờ nghe duyệt còn rõ.
Giữ native player fallback, playback controls, profile và dữ liệu audio đã duyệt.
Thiết kế không cấp phép đổi giọng, nhịp, model, nội dung hay trạng thái nghe duyệt.

## 8. Reader: invariants thiết kế

Đây là contract nội dung, không được hy sinh để “đẹp”:

1. Pāli là authority; English và Việt hiện hành là reference; Việt 2026 là bản dự án.
   Legend có nhãn chữ, attribution, coverage và lý do vắng. Gap và bản vắng là hai việc khác nhau.
2. Giữ nguyên UID, segment ID, anchors, `data-column`, `data-pagefind-*`, nhãn nguồn
   của bản lấp English và mọi trạng thái. Không chỉnh text translation khi redesign.
3. Chỉ Việt mặc định khi có bản Việt dự án: một cột Việt có measure đọc; các bản khác
   vẫn trong DOM. Bài chưa có bản Việt dự án mở ở mode Bốn bản để Pāli vẫn đọc được.
4. Đối chiếu: các lớp xếp theo từng segment, không căn lại HTML nguyên bài.
5. Bốn bản desktop dùng grid theo `data-open-columns`; dưới 1100px chọn một bản bằng
   tabs, dưới 760px UID nằm trên nội dung. Nếu chưa có JS, nội dung vẫn đọc được.
6. Selector `data-closed` với `.segments` phải thắng các mode rules ở mọi breakpoint;
   bản thiếu cả bài không được hiện lại thành cột giả có nội dung.
7. Việt hiện hành nguyên bài luôn ở mục Tra cứu toàn văn **sau** bảng segment.
   Không đưa lên đầu, không chia đoạn tự động, không đưa vào cột.
8. Summary có nền / nhãn riêng; không dùng typography để làm nó giống kinh văn.
9. Chế độ Chỉ Việt đọc như sách: các segment chảy thành đoạn văn theo số hiệu SuttaCentral
   (`<phần>.<câu>`; khối `0` là đề kinh, số tận cùng `.0` / `.0.n` là tiêu đề mục). Mỗi segment
   vẫn là một phần tử riêng với id và anchor; số mục hiện ở lề trái, `:target` được tô nền.
   Chú thích của bản dịch thành sidenote đánh số ở lề phải từ 1280px, chen dưới câu khi hẹp hơn.
   Chú thích dài hiện tối đa 120 ký tự theo grapheme, ưu tiên hết từ, kết thúc bằng `...`;
   dùng `details/summary` với “Xem thêm” / “Thu gọn” để đọc đầy đủ bằng cảm ứng, chuột
   hoặc bàn phím, kể cả khi tắt JavaScript. Chú thích ngắn hiện đủ; bản in hiện toàn bộ.
   Khối kinh văn phải chứa đủ chiều cao của mọi chú thích ở lề; Tra cứu toàn văn,
   điều hướng bài trước / bài tiếp và các phần sau luôn bắt đầu dưới chú thích cuối,
   cả khi thu gọn lẫn mở đầy đủ. Không cắt hay che chú thích để tránh chồng lấn.
   Cỡ chữ kinh văn chỉnh được (90–135%), lưu trong trình duyệt người đọc; không có JS thì
   nhóm điều khiển này ẩn. Thanh tiến độ đọc 2px dùng CSS scroll-driven animation, tự tắt
   khi trình duyệt không hỗ trợ hoặc khi giảm chuyển động.
10. Bốn bản desktop có hàng tên cột dính dưới toolbar; hàng segment được tô nền khi hover.
11. Print bỏ shell và controls, ghi nhãn các bản. Sách/EPUB vẫn do pipeline riêng tạo
   và chỉ lấy Pāli + Việt dự án; CSS không thay contract xuất bản.

## 9. Responsive, chuyển động và kiểm chứng

Breakpoint chính 760px cho shell / list / reading; 1100px cho bốn cột đối chiếu.
Dùng `minmax(0, 1fr)`, overflow-wrap cho UID và nguồn dài; không che lỗi overflow bằng
`body { overflow-x: hidden }`. Tại 320px và zoom 200%, shell và kinh văn reflow;
chỉ bảng dữ liệu dài có scroll ngang trong container.

Không auto-reveal, parallax, con trỏ custom, chuyển động lặp, scroll hijack hay blur
sau kinh văn. Transition trạng thái 160ms; `prefers-reduced-motion` loại bỏ chuyển
động. `forced-colors` giữ border của control. Focus không bị toolbar che; toolbar
không sticky trên phone.

Trước khi hoàn tất:

```bash
npm run design:check
npm run validate
npm test
npm run check
npm run build
npm run seo:check
```

Kiểm tra browser thực tế ở 1440px, 1024px, 390px và 320px: trang chủ, mục lục, tìm
kiếm (có / rỗng / lỗi hoặc chưa chọn), trang nguồn, trang chất lượng, MN1 có audio,
và một bài chỉ có Pāli hoặc chưa có bản dự án. Thử cả ba mode và tab, mở legend,
whole-text lookup và rubric, keyboard focus / skip link, font dấu Việt/Pāli,
reduced motion và vùng scroll bảng. Chụp desktop / mobile làm bằng chứng review.
Unit test contrast/token không thay thế kiểm tra browser hay semantic audit bản dịch.

Sau push: chờ CI của đúng head, tạo PR, merge khi được người dùng yêu cầu và đọc lại
remote main. Ghi rõ local, CI và live deployment là ba lớp chứng cứ khác nhau.

## 10. Ứng dụng Expo

Ứng dụng trong `apps/mobile/` có reader native tối giản để kinh văn đọc được ngoại
tuyến. Website Astro và `src/lib/canon/composeDocument()` vẫn là nguồn chuẩn duy nhất;
`npm run mobile:database` sinh JSON theo đúng UID, segment ID, provenance, credit,
trạng thái và gap mà web reader dùng. App lưu JSON này trong binary, rồi mở một
tài liệu từng lúc. Đây là cách trình bày native của cùng dữ liệu, không phải một
bản dịch hay một kho biên tập thứ hai.

Gói chỉ mang JSON và metadata cần để đọc/tìm; không mang ảnh, MP3 hoặc bản Việt tham
khảo có quyền phân phối `NOASSERTION`. English Sujato chỉ được đưa vào vì Bilara
`LICENSE.md` ở commit đã pin ghi CC0, với blob được ghim riêng trong lock. Audio vẫn
phát từ URL đã đăng và cần Internet. Không đưa nội dung English/Vietnamese khác vào
gói nếu lock không có căn cứ quyền phù hợp.

Màu native đọc trực tiếp `source/design-tokens.json`; icon ứng dụng sinh từ silhouette
trong `source/brand-mark-buddha.png` và thông số trong `source/brand-mark.json`.
Phần điều hướng native dùng font hệ thống để hỗ trợ cỡ
chữ và accessibility của thiết bị; kinh văn dùng serif hệ thống. Giữ vùng chạm ít
nhất 44 điểm, safe area, nhãn VoiceOver / TalkBack, nền sáng, tương phản, nhãn rõ
cho từng lớp và phân biệt kinh văn với tóm tắt/diễn giải. Không thêm streak, điểm
thưởng hoặc thông báo thúc ép đọc. Tìm kiếm ngoại tuyến tra mọi lớp văn bản được
phép đưa vào gói; lớp chưa có quyền phân phối giữ nhãn rõ và không chứa chữ.

Tiến độ là vị trí để tiếp tục, không gọi đó là thước đo hiểu kinh hay tu tập.
Reader native phải giữ attribution, nhãn bản lấp English, trạng thái bản Việt và
trạng thái audio chờ nghe duyệt. Kiểm tra native trên thiết bị riêng với kiểm tra
browser; export bundle không thay cho phép thử khóa màn hình và gián đoạn âm thanh.
Khi đang đọc, dùng app bar cho tiêu đề và nút quay lại, ẩn thanh tab đáy, không lặp
tiêu đề ở đầu kinh văn. Giữ lớp đang đọc, credit, chỉnh cỡ chữ và nút nghe dễ tới;
thu gọn ghi chú dài để đoạn kinh nằm gần đầu màn hình.
