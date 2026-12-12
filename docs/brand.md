# Dấu nhận diện Kinh Tạng Pāli Việt

Logo là silhouette Đức Phật ngồi thiền, được tạo riêng cho dự án bằng ImageGen. Đây
là hình minh họa hiện đại, không phải chân dung lịch sử, biểu tượng cổ hay dấu chứng
nhận cho một truyền thống. Hình dùng để nhận ra thư viện, không tạo uy quyền tâm linh.

## Asset chuẩn

- `source/brand-mark-buddha.png`: hình PNG trong suốt 1254 × 1254.
- SHA-256: `089f9f6c7af54421c45c0b4c42892837bad3015f6221c9e7e2b1386eb82c1e8c`.
- `source/brand-mark.json`: tên asset, hash, token màu và tỷ lệ cho từng kích thước.
- Màu silhouette là token `accent`; nền app icon và favicon là token `paper`.

Không thêm chữ, hào quang, hoa sen, bánh xe, texture hoặc bóng đổ. Giữ tỷ lệ vuông
và khoảng thở của hình; không kéo méo. Tên website vẫn là chữ Noto Serif thật, không
nhúng chữ vào logo.

## Dùng trên web và app

- Header và footer dùng `public/logo-mark.png`, nền trong suốt; `public/logo.svg` cũng
  được giữ làm logo nhúng độc lập.
- Favicon SVG/ICO/PNG và Apple touch icon dùng cùng silhouette trên nền giấy.
- App icon iOS/Google Play có nền giấy; Android adaptive icon giữ nền trong suốt để
  hệ điều hành áp mask.
- Splash screen dùng silhouette trong suốt trên nền giấy.
- Đồ họa Google Play lấy icon từ `apps/mobile/assets/icon.png`; không vẽ lại dấu.

## Sinh và kiểm tra

```bash
npm run design:generate
npm run design:check
cd apps/mobile
npm run assets
npm run assets -- --check
```

Các lệnh lấy hình và màu từ registry. `source/brand-raster.lock.json` và
`apps/mobile/assets/brand.lock.json` khóa hash của source và đầu ra; không sửa tay
logo hoặc icon đã sinh. Trước khi phát hành, xem favicon 16/32px, header/footer ở
1440, 1024, 390 và 320px, cùng icon trên nền máy sáng.
