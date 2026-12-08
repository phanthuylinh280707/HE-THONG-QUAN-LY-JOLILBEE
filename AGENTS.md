# AGENTS.md — Hướng dẫn phát triển dự án Website Jollibee

Tệp này cung cấp ngữ cảnh, quy chuẩn kiến trúc và các bất biến nghiệp vụ cho AI coding agents khi xây dựng và bảo trì website phục vụ báo cáo tiểu luận học phần **Hệ cơ sở dữ liệu**.

---

## 1. Mục tiêu dự án & Nguồn chân lý (Source of Truth)

- **Mục tiêu:** Xây dựng hệ thống website quản lý đặt hàng, bán hàng, kho nguyên liệu và thống kê báo cáo cho cửa hàng thức ăn nhanh **Jollibee — Chi nhánh 156 Nguyễn Huệ, Huế**, kết nối trực tiếp cơ sở dữ liệu `JollibeeDB` trên Microsoft SQL Server để phục vụ demo, chụp ảnh màn hình (Hình 10–16) và kiểm thử (TC01–TC20) cho báo cáo tiểu luận.
- **Nguồn chân lý:** Mọi tên bảng, tên cột, kiểu dữ liệu, ràng buộc, tên View, tên Stored Procedure, tên Trigger, mã lỗi T-SQL, phân quyền và kịch bản kiểm thử **PHẢI** bám sát tệp báo cáo:
  - `TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx`
- **Hiện trạng workspace:** Kho dự án ban đầu mới có tệp báo cáo `.docx` và các tệp khởi tạo rỗng (`.env`, `.env.example`, `.gitignore`, `db_connect.py`). Khi bắt đầu cài đặt website, bám theo đúng stack kỹ thuật được mô tả trong Chương 3 và Mục 5.4 của báo cáo tiểu luận (trừ khi người dùng yêu cầu đổi stack rõ ràng).

---

## 2. Stack công nghệ & Kiến trúc bắt buộc

Theo Chương 3 (mục 3.2) và Chương 5 (mục 5.4, 5.6.2) của báo cáo:

- **Database:** Microsoft SQL Server 2019+, CSDL `JollibeeDB`, collation `Vietnamese_CI_AS`.
- **Backend:** Node.js (LTS 18+) + Express.js theo mô hình **MVC**.
- **Database Driver:** `mssql` (sử dụng `ConnectionPool` dùng chung tại `config/db.js`).
- **Frontend:** EJS (Template Engine) + Bootstrap (Responsive Design) + HTML5/CSS3/JS thuần; giao diện hoàn toàn bằng **tiếng Việt có dấu**.
- **Biến môi trường:** Đọc từ `.env` (`DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASS`, `SESSION_SECRET`, `PORT`). Không ghi cứng mật khẩu hoặc chuỗi kết nối trong mã nguồn; không commit `.env`.

### Cấu trúc thư mục mục tiêu

```text
├── Jollibee_CSDL.sql         # Script tạo CSDL, 33 bảng, 353 dòng mẫu, 9 index, 4 view, 4 SP, 3 trigger, 4 role
├── app.js                    # Express app, session, static, view engine EJS, mount routes
├── config/db.js              # ConnectionPool tới SQL Server (mssql)
├── middleware/auth.js        # Xác thực phiên đăng nhập & phân quyền theo chức vụ (CHUCVU)
├── routes/                   # menu, order, kitchen, inventory, admin, report, auth
├── controllers/              # Điều phối request, kiểm tra input, gọi model, render view / trả JSON
├── models/                   # Gọi Stored Procedure, View và Parameterized Queries
├── views/                    # EJS templates (partials/, menu/, cart/, kitchen/, inventory/, admin/, dashboard/)
└── public/                   # css/, js/, images/
```

---

## 3. Quy ước & Bất biến Cơ sở dữ liệu (BẮT BUỘC TUÂN THỦ)

### 3.1. Nguyên tắc truy cập dữ liệu
1. **Không bao giờ nối chuỗi SQL.** Mọi truy vấn động phải dùng **Parameterized Queries** (`request.input(...)`) của `mssql` để chống SQL Injection.
2. **Không viết lại logic nghiệp vụ đã nằm trong CSDL.** Phải gọi đúng các Stored Procedure và View đã thiết kế:
   - Tạo đơn hàng: `dbo.sp_TaoDonHang` (truyền chi tiết qua TVP `dbo.TVP_ChiTietDon`).
   - Cập nhật trạng thái / hủy đơn: `dbo.sp_CapNhatTrangThaiDon`.
   - Lập hóa đơn & thanh toán: `dbo.sp_LapHoaDon`.
   - Thống kê doanh thu: `dbo.sp_ThongKeDoanhThu` và `vw_DoanhThuNgay`.
   - Màn hình bếp & in hóa đơn: `vw_ChiTietDonHang`.
   - Kiểm kê & cảnh báo kho: `vw_TonKhoTheoLo`, `vw_TonKhoNguyenLieu`.
3. **Không xóa vật lý** đối tượng đã có giao dịch (`SANPHAM`, `COMBO`, `NHANVIEN`, `THETHANHVIEN`). Toàn bộ 50 khóa ngoại dùng `NO ACTION` — khi ngừng bán/ngừng hoạt động chỉ cập nhật cột `TrangThai`.
4. **Không lưu thuộc tính dẫn xuất** (`ThanhTien`, `TongThanhToan`, `ChenhLech`, `TonKho`); luôn tính từ dữ liệu gốc hoặc đọc từ View.
5. **Bảo toàn đơn giá lịch sử:** `CT_DONHANG.DonGiaBan` được sao chép tại thời điểm tạo đơn và không bao giờ sửa lại.

### 3.2. Các quy tắc nghiệp vụ & Mã lỗi T-SQL cần bắt và hiển thị thân thiện trên UI

| Mã lỗi | Nguồn | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| `50001` | `sp_TaoDonHang` | Đơn hàng phải có ít nhất một món |
| `50002` | `sp_TaoDonHang` | Mỗi dòng chi tiết phải chọn đúng một `MaSP` hoặc một `MaCombo` |
| `50010` | `sp_CapNhatTrangThaiDon` | Không tìm thấy đơn hàng |
| `50011` | `sp_CapNhatTrangThaiDon` | Đơn đã hoàn tất hoặc đã hủy, không thể hủy |
| `50012` | `sp_CapNhatTrangThaiDon` | Hủy đơn sau khi đã vào bếp (`>= Đang chế biến`) bắt buộc có `MaNhanVienDuyet` (Quản lý) |
| `50013` | `sp_CapNhatTrangThaiDon` | Chuyển trạng thái không hợp lệ (phải đi tuần tự từng bước) |
| `50020` | `sp_LapHoaDon` | Đơn hàng không tồn tại hoặc đã bị hủy |
| `50021` | `sp_LapHoaDon` | Đơn hàng này đã được lập hóa đơn |
| `50022` | `sp_LapHoaDon` | Khuyến mãi không hợp lệ hoặc hóa đơn chưa đủ `GiaTriDonToiThieu` / hết hạn |
| `50030` | `sp_ThongKeDoanhThu` | `TuNgay` phải nhỏ hơn hoặc bằng `DenNgay` |
| `50040` | `trg_CT_DONHANG_KiemTra` | Không thể thêm món/combo đã `Ngừng bán` vào đơn hàng |
| `50041` | `trg_CT_DONHANG_KiemTra` | Không được sửa `DonGiaBan` của dòng chi tiết đã lập |
| `50050` | `trg_CT_PHIEUXUATKHO_KiemTraTon` | Lô nguyên liệu chưa được duyệt nhập kho nên không thể xuất |
| `50051` | `trg_CT_PHIEUXUATKHO_KiemTraTon` | Số lượng xuất vượt quá số lượng còn lại của lô |

### 3.3. Quy trình trạng thái đơn hàng (tuần tự)
`Chờ xác nhận` → `Đã xác nhận` → `Đang chế biến` → `Đã hoàn thành` → `Sẵn sàng phục vụ/giao` → `Đã phục vụ/Đã giao` (nhánh ngoại lệ: `Đã hủy`).

### 3.4. Ràng buộc quan trọng khác
- `DONHANG`: `Ăn tại quán` bắt buộc có `SoBan`; `Mang đi` bắt buộc có `SoThuTuMangDi`; `Giao hàng tận nơi` phải tạo bản ghi tương ứng ở `GIAOHANG`.
- `HOADON`: Tối đa 1 `MaKM` trên 1 hóa đơn. Ưu đãi thành viên (`HANGTHANHVIEN.TyLeUuDai`, 0%–15%) áp dụng trên `(TongTienHang - GiamKM)`.
- `THANHTOAN`: Phương thức `Qua nền tảng đối tác` tự động có `TrangThai = N'Chờ đối soát'`; các phương thức khác (`Tiền mặt`, `Thẻ ngân hàng`, `Ví điện tử`, `Quét mã QR`) có `TrangThai = N'Thành công'` và kích hoạt trigger tích điểm (`1.000đ = 1 điểm`, hết hạn sau 2 năm).
- `PHIEUNHAPKHO`: Chỉ cộng tồn kho sau khi quản lý duyệt (`TrangThaiDuyet = N'Đã duyệt'`); `HanSuDung > NgaySanXuat`.

---

## 4. Phân quyền & Bảo mật ứng dụng

- Mọi trang quản trị/nghiệp vụ nội bộ yêu cầu đăng nhập qua `POST /login` (`NHANVIEN.TenDangNhap`, so khớp mật khẩu băm).
- Middleware `middleware/auth.js` kiểm tra phiên và vai trò (`CHUCVU.TenChucVu`); truy cập sai quyền phải trả về **HTTP 403** (phục vụ TC03).
- Không bao giờ trả cột `NHANVIEN.MatKhau` ra View hoặc JSON response.
- Tài khoản dữ liệu mẫu: `nv01` (Quản lý), `nv02` (Thu ngân), `nv06` (Bếp), `nv08` (Kho), mật khẩu `Jollibee@123` (SHA-256 trong dữ liệu mẫu; hỗ trợ kiểm tra tương thích với dữ liệu mẫu khi demo).

### Bản đồ Route & Quyền truy cập

- `GET /menu` — Công khai (Khách hàng xem thực đơn, lọc theo `LOAISP`, tìm theo tên, xem `COMBO`; ẩn bản ghi `Ngừng bán`).
- `POST /orders` — Khách hàng, Thu ngân, Phục vụ, Quản lý.
- `GET /kitchen`, `POST /orders/:id/status` — Nhân viên bếp, Thu ngân, Phục vụ, Quản lý.
- `POST /orders/:id/invoice`, xem/in hóa đơn — Thu ngân, Quản lý.
- `/inventory/*` — Nhân viên kho (lập phiếu nhập/xuất/hao hụt, xem tồn & cảnh báo), Quản lý (toàn quyền + duyệt phiếu nhập & hao hụt).
- `/admin/products`, `/admin/combos`, `/admin/promotions`, `/admin/staff` — Chỉ Quản lý.
- `GET /reports` (Dashboard + xuất PDF/Excel) — Chỉ Quản lý.

---

## 5. Yêu cầu giao diện phục vụ báo cáo tiểu luận

Website cần đảm bảo 7 màn hình rõ ràng, sạch đẹp, responsive để chụp ảnh chèn trực tiếp vào báo cáo:
1. **Hình 10:** Trang chủ thực đơn và bộ lọc theo nhóm sản phẩm / tìm kiếm.
2. **Hình 11:** Giỏ hàng, chọn hình thức phục vụ (ăn tại quán / mang đi / giao tận nơi), ghi chú món và xác nhận đặt hàng.
3. **Hình 12:** Trang đăng nhập và thanh điều hướng hiển thị đúng menu theo vai trò.
4. **Hình 13:** Màn hình quản trị sản phẩm/combo và quản lý kho hàng (cảnh báo tồn thấp & lô sắp hết hạn).
5. **Hình 14:** Màn hình quản lý đơn hàng (thu ngân) và hàng đợi bếp (kèm ghi chú món & nút chuyển trạng thái).
6. **Hình 15:** Dashboard thống kê (doanh thu theo ngày, biểu đồ cột/tròn theo kênh & top sản phẩm bán chạy, cảnh báo kho).
7. **Hình 16:** Bản xem trước in hóa đơn và chức năng xuất báo cáo doanh thu ra **PDF** & **Excel**.

---

## 6. Tiêu chí nghiệm thu & Kiểm thử

Mọi thay đổi phải đảm bảo vượt qua đủ **20 kịch bản kiểm thử (TC01–TC20)** trong Bảng 22 của báo cáo và khớp số liệu trên bộ dữ liệu mẫu (23–25/11/2026):
- **TC01–TC03:** Đăng nhập đúng/sai, phân quyền 403 (ví dụ: bếp truy cập trang khuyến mãi).
- **TC04–TC10:** Tạo đơn hợp lệ, CHECK thiếu `SoBan`, trigger `50040`/`50041`, bảo toàn đơn giá lịch sử, `sp_CapNhatTrangThaiDon` lỗi `50013`/`50012`.
- **TC11–TC13:** Lập hóa đơn trùng (`50021`), khuyến mãi sai điều kiện (`50022`), tự động tích điểm vào `LICHSU_DIEM` và cập nhật `THETHANHVIEN`.
- **TC14–TC18:** Xuất kho vượt tồn (`50051`), xuất lô chưa duyệt (`50050`), trùng `SoDienThoai` (UNIQUE), `SoLuong <= 0` (CHECK), xóa `SANPHAM` đã có giao dịch (FK chặn).
- **TC19–TC20:** Thống kê 23–25/11/2026 trả đúng **12 hóa đơn / `1.882.012` VNĐ**; xuất PDF và Excel đúng số liệu.

---

## 7. Lưu ý khi Agent làm việc trong dự án

- **Ưu tiên tính nhất quán với báo cáo:** Không tự ý đổi tên bảng, tên cột, tên SP/View/Trigger, trạng thái tiếng Việt hay mã lỗi `50001–50051`.
- **Xử lý lỗi SQL rõ ràng:** Khi SQL Server ném lỗi từ `THROW` / `CHECK` / `UNIQUE` / `FK`, bắt lỗi ở Controller và hiển thị thông báo tiếng Việt dễ hiểu trên UI thay vì crash server.
- **Không lộ bí mật:** Không commit `.env`, không in `DB_PASS` hay `SESSION_SECRET` ra log.
- **Không sửa `TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx`** trừ khi người dùng yêu cầu trực tiếp.
