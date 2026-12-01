# Định nghĩa & quy tắc tính
- Loại bỏ toàn bộ đơn "chưa thanh toán (bỏ dở)" và tài khoản test. Trạng thái HĐ: Đã cấp, Chờ cấp (đã thanh toán, chưa cấp).
- Mốc thời gian: ngày thanh toán (đơn chờ cấp: ngày nộp). MTD/YTD so sánh cùng số ngày: LM = tháng trước, LYSM = cùng tháng năm trước, LY = năm trước.
- 1 HĐ = 1 người được bảo hiểm trên 1 số hợp đồng trong tháng; các dòng quyền lợi trùng được gộp, phí cộng lại. Case size = phí / số HĐ.
- Online = đơn trong App (Cả 2, Chỉ DB, Chờ cấp). Offline = đơn ngoài App (Chỉ Capdon) và SME.
- VCD/SBDD, BDD, BDM: quản lý tại thời điểm bán (đơn cấp tay: cây quản lý hiện tại). Tầng nhân sự suy ra từ chức danh.
- Inforce: đại lý không bị khóa/nghỉ/xóa/từ chối và đã tuyển tới kỳ đó. Active: có >= 1 đơn trong tháng.
  Thâm niên M1 = tháng tạo mã, M4+ từ tháng thứ 4. Productivity = phí / đại lý active. Bộ lọc sản phẩm chỉ tác động production.
- Tái tục: gộp theo hợp đồng + người được BH, tính theo tháng hết hạn, chỉ tính tháng đã đủ cửa sổ 30 ngày.
- Bộ lọc: số trong ngoặc / cột phải = số HĐ trong năm đang chọn; chọn cấp trên thì cấp dưới tự thu hẹp.
