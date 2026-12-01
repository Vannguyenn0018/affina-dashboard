# Affina · Dashboard Doanh thu & Hợp đồng

Dashboard điều hành (1 file HTML, có đăng nhập bằng mật khẩu, dữ liệu được mã hóa AES-GCM).

## Cấu trúc
```
dist/affina_dashboard.html   <- FILE ĐỂ ĐƯA LÊN WEB (đã mã hóa, cần mật khẩu)
src/template.html            <- giao diện + toàn bộ logic (HTML/CSS/JS, dùng Chart.js từ CDN)
src/prep.py                  <- đọc dữ liệu đã xử lý của repo gốc, làm sạch + nén thành build/data.js
src/build.py                 <- ghép template + dữ liệu, mã hóa bằng mật khẩu, ra dist/
assets/login_logo.png        <- logo màn hình đăng nhập
docs/DINH_NGHIA.md           <- định nghĩa chỉ số & quy tắc tính
```

## Cách cập nhật số liệu
1. Chạy pipeline của repo gốc `affina-dashboard-main` để có `data.json`, `agents.json`, `meta.json`
   (build_chocap.py → gen_data.py → gen_agents.py; đặt biến `AFFINA_RAW` trỏ tới thư mục dữ liệu thô).
2. Từ thư mục dự án này:
```
pip install cryptography pillow
AFFINA_REPO=/duong/dan/affina-dashboard-main python src/prep.py
python src/build.py "<MAT_KHAU>"
```
3. Đưa `dist/affina_dashboard.html` lên hosting tĩnh (cần internet để tải Chart.js và font).

## Lưu ý bảo mật
- Mật khẩu chỉ bảo vệ ở phía trình duyệt: dữ liệu được mã hóa, nhưng không giới hạn số lần đoán. Dùng mật khẩu dài.
- `build/plain_UNENCRYPTED.html` và `build/data.js` chứa dữ liệu CHƯA mã hóa (có tên đại lý/quản lý): không đưa lên web, không chia sẻ rộng.
