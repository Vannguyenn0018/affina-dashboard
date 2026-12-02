# Định nghĩa & quy tắc tính
- Loại bỏ toàn bộ đơn "chưa thanh toán (bỏ dở)", tài khoản test và các dòng có phí <= 0. Trạng thái HĐ: Đã cấp, Chờ cấp (đã thanh toán, chưa cấp).
- Mốc thời gian: ngày thanh toán (đơn chờ cấp: ngày nộp). MTD/YTD so sánh cùng số ngày: LM = tháng trước, LYSM = cùng tháng năm trước, LY = năm trước.
- Số HĐ: mặc định đếm theo dòng dữ liệu (khớp báo cáo cũ). Có thể chuyển "Gộp theo người được BH" = 1 người trên 1 số hợp đồng trong tháng (các dòng quyền lợi trùng được gộp). Phí không đổi giữa hai cách đếm. Case size = phí / số HĐ.
- Tên quản lý được chuẩn hóa (cùng một người viết hoa/thường khác nhau được gộp làm một).
- Bộ lọc nhân sự: mỗi ô chỉ gồm người đúng cấp theo chức danh trên cây tổ chức (Cấp 1 = VCD/SBDD, Cấp 2 = BDD, Cấp 3 = BDM), loại hẳn mục "Chưa gán"; gồm cả người đang hiệu lực chưa phát sinh HĐ. Chọn cấp trên thì cấp dưới tự thu hẹp.
- Online = đơn trong App (Cả 2, Chỉ DB, Chờ cấp). Offline = đơn ngoài App (Chỉ Capdon) và SME.
- VCD/SBDD, BDD, BDM: quản lý tại thời điểm bán (đơn cấp tay: cây quản lý hiện tại). Tầng nhân sự suy ra từ chức danh.
- Inforce: đại lý không bị khóa/nghỉ/xóa/từ chối và đã tuyển tới kỳ đó. Active: có >= 1 đơn trong tháng.
  Thâm niên M1 = tháng tạo mã, M4+ từ tháng thứ 4. Productivity = phí / đại lý active. Bộ lọc sản phẩm chỉ tác động production.
- Tái tục: gộp theo hợp đồng + người được BH, tính theo tháng hết hạn, chỉ tính tháng đã đủ cửa sổ 30 ngày.
- Bộ lọc: số trong ngoặc / cột phải = số HĐ trong năm đang chọn; chọn cấp trên thì cấp dưới tự thu hẹp.
- Manpower (tab Đội ngũ): Inforce đầu kỳ = inforce cuối tháng trước; Tuyển mới = đại lý có tháng tạo mã = tháng báo cáo; Chấm dứt = đầu kỳ + tuyển mới − inforce cuối kỳ; Δ = tăng/giảm inforce so với đầu kỳ; % chấm dứt = chấm dứt ÷ đầu kỳ. Lũy kế năm = tuyển mới từ đầu năm; Năm trước = tuyển mới cả năm trước.
- Active Manpower theo cấp: CM = tháng báo cáo, LM = tháng trước, SMLY = cùng tháng năm trước (MTD cùng số ngày); tỷ lệ = active ÷ inforce cùng kỳ của cấp đó.
- Tên sản phẩm: không hiển thị mục chưa gán/chưa xác định và các mã gói B1, B4, B5, B7… (không phải sản phẩm). Các mục này bị bỏ khỏi bộ lọc và các bảng theo tên sản phẩm (cơ cấu, case size, tái tục) và KHÔNG cộng vào sản phẩm nào khác; phí vẫn nằm trong tổng toàn công ty. Quy tắc nhận diện nằm ở hằng số `SPX` đầu phần JS trong `src/template.html`.
- Tái tục theo tên sản phẩm: cùng cách tính với tái tục theo nhóm sản phẩm (tháng hết hạn đã chọn, so cùng tháng năm trước).
- Hàng tổng/hàng nhấn mạnh trong bảng tô hồng (biến CSS `--hl`; muốn xanh đậm hơn thì đổi giá trị `--hl`).
