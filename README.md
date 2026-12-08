# Hệ Thống Quản Lý Đặt Hàng và Bán Hàng — Jollibee (Chi nhánh 156 Nguyễn Huệ, Huế)

Website quản lý đặt hàng, bán hàng, kho nguyên vật liệu và thống kê báo cáo cho cửa hàng thức ăn nhanh **Jollibee — Chi nhánh 156 Nguyễn Huệ, Huế**, được xây dựng để khai thác trực tiếp cơ sở dữ liệu `JollibeeDB` (Microsoft SQL Server) và phục vụ minh họa, kiểm thử, demo cho báo cáo tiểu luận học phần **Hệ cơ sở dữ liệu** ([TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx](./TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx)).

---

## 1. Mục tiêu dự án

- Tin học hóa tập trung quy trình vận hành của một chi nhánh Jollibee qua 5 phân hệ:
  1. **Khách hàng, thành viên và phản hồi**
  2. **Nhân sự và ca làm việc**
  3. **Sản phẩm, combo và khuyến mãi**
  4. **Đơn hàng, giao hàng và thanh toán**
  5. **Nguyên vật liệu và kho**
- Khai thác trực tiếp CSDL quan hệ đạt chuẩn **3NF** trên Microsoft SQL Server thông qua **Stored Procedures**, **Views**, **Triggers** và **truy vấn tham số hóa (Parameterized Queries)** — không ghi dữ liệu qua tệp trung gian.
- Đáp ứng đầy đủ 7 màn hình minh họa (Hình 10–16), in hóa đơn, xuất báo cáo **PDF/Excel** và 20 kịch bản kiểm thử (**TC01–TC20**) trong báo cáo tiểu luận.

---

## 2. Công nghệ sử dụng

| Thành phần | Công nghệ |
| --- | --- |
| Hệ quản trị CSDL | Microsoft SQL Server (2019 trở lên), Collation `Vietnamese_CI_AS`, quản trị qua SSMS |
| Backend | Node.js (LTS 18+), Express.js (kiến trúc MVC) |
| Kết nối CSDL | Thư viện `mssql` (Connection Pooling + Parameterized Queries + TVP) |
| Frontend | EJS (Template Engine), Bootstrap (Responsive Design), HTML5, CSS3, JavaScript |
| Xác thực & Bảo mật | Session/Cookie, phân quyền theo chức vụ (`CHUCVU`), mật khẩu lưu dạng băm |
| Báo cáo & In ấn | Xem trước & in hóa đơn (trình duyệt), xuất báo cáo doanh thu ra PDF và Excel |

---

## 3. Tổng quan Cơ sở dữ liệu (`JollibeeDB`)

CSDL được thiết kế chuẩn **3NF** với **33 bảng**, **214 thuộc tính**, **50 khóa ngoại** (`NO ACTION` — chỉ đổi trạng thái, không xóa vật lý dữ liệu đã phát sinh giao dịch), **54 ràng buộc `CHECK`**, **12 ràng buộc `UNIQUE`**, **9 chỉ mục không nhóm**, **4 Views**, **4 Stored Procedures**, **3 Triggers**, **4 Database Roles** và **353 bản ghi dữ liệu mẫu** (mô phỏng hoạt động 3 ngày 23–25/11/2026).

### 3.1. Danh sách 33 bảng theo 5 phân hệ

- **Phân hệ A — Khách hàng, thành viên & phản hồi (6 bảng):** `KHACHHANG`, `DIACHI_KH`, `HANGTHANHVIEN`, `THETHANHVIEN`, `LICHSU_DIEM`, `PHANHOI`
- **Phân hệ B — Nhân sự & ca làm việc (5 bảng):** `CHUCVU`, `NHANVIEN`, `CA_LAMVIEC`, `PHANCONG_CA`, `BANGIAO_CA`
- **Phân hệ C — Sản phẩm, combo & khuyến mãi (6 bảng):** `LOAISP`, `SANPHAM`, `COMBO`, `CT_COMBO`, `KHUYENMAI`, `CT_KHUYENMAI`
- **Phân hệ D — Đơn hàng, giao hàng & thanh toán (7 bảng):** `KENHDATHANG`, `DONHANG`, `CT_DONHANG`, `NHATKY_DONHANG`, `GIAOHANG`, `HOADON`, `THANHTOAN`
- **Phân hệ E — Nguyên vật liệu & kho (9 bảng):** `NGUYENLIEU`, `NCC`, `CUNG_CAP`, `CONGTHUC`, `PHIEUNHAPKHO`, `CT_PHIEUNHAPKHO`, `PHIEUXUATKHO`, `CT_PHIEUXUATKHO`, `HAOHUT`

### 3.2. Thành phần xử lý nghiệp vụ T-SQL

- **4 Views:**
  - `vw_ChiTietDonHang` — Chi tiết dòng món kèm `ThanhTien` cho màn hình bếp và in hóa đơn.
  - `vw_TonKhoTheoLo` — Số lượng còn lại từng lô thuộc phiếu nhập đã duyệt (`Nhập - Xuất - Hao hụt`).
  - `vw_TonKhoNguyenLieu` — Tổng tồn kho các lô còn hạn theo nguyên liệu, so sánh với `TonToiThieu`.
  - `vw_DoanhThuNgay` — Thống kê số hóa đơn và doanh thu theo ngày cho Dashboard.
- **4 Stored Procedures (kèm kiểu bảng `dbo.TVP_ChiTietDon`):**
  - `sp_TaoDonHang` — Tạo đơn hàng + chi tiết + nhật ký trong Transaction, sao chép `DonGiaBan` tại thời điểm bán.
  - `sp_CapNhatTrangThaiDon` — Chuyển trạng thái tuần tự 6 bước, ghi `NHATKY_DONHANG`; hủy đơn sau khi vào bếp bắt buộc có quản lý duyệt.
  - `sp_LapHoaDon` — Tính tiền hàng, giảm giá khuyến mãi + ưu đãi hạng thành viên, phí giao hàng; tạo `HOADON` và `THANHTOAN` trong Transaction.
  - `sp_ThongKeDoanhThu` — Thống kê doanh thu theo ngày và theo kênh đặt hàng trong khoảng thời gian.
- **3 Triggers:**
  - `trg_CT_DONHANG_KiemTra` — Chặn bán món/combo `Ngừng bán` (lỗi `50040`) và chặn sửa `DonGiaBan` lịch sử (lỗi `50041`).
  - `trg_CT_PHIEUXUATKHO_KiemTraTon` — Chặn xuất từ lô chưa duyệt (lỗi `50050`) hoặc xuất vượt tồn (lỗi `50051`).
  - `trg_THANHTOAN_TichDiem` — Tự động cộng điểm (`1.000đ = 1 điểm`, hạn 2 năm) khi thanh toán `Thành công`, ghi `LICHSU_DIEM` và nâng hạng tức thì.
- **4 Database Roles:** `rl_QuanLy`, `rl_ThuNgan`, `rl_Bep`, `rl_Kho` (chặn quyền đọc cột `NHANVIEN.MatKhau` đối với các vai trò nghiệp vụ).

---

## 4. Chức năng & Phân quyền Website

### 4.1. Phân quyền theo nhóm người dùng

| Nhóm người dùng | Chức năng chính |
| --- | --- |
| **Khách hàng** | Xem thực đơn, combo, khuyến mãi; tìm kiếm/lọc theo nhóm; đặt hàng (ăn tại quán, mang đi, giao tận nơi) kèm ghi chú món; quản lý địa chỉ, lịch sử đơn, điểm thành viên; gửi phản hồi. |
| **Phục vụ / Thu ngân** | Tiếp nhận và tạo đơn từ mọi kênh; điều chỉnh/hủy đơn theo quy trình; lập hóa đơn, áp dụng khuyến mãi & ưu đãi thành viên; ghi nhận thanh toán; in hóa đơn; bàn giao ca; tiếp nhận phản hồi. |
| **Nhân viên bếp** | Xem hàng đợi đơn cần chế biến kèm ghi chú; cập nhật trạng thái (`Đang chế biến` → `Đã hoàn thành`); xem công thức định mức. |
| **Nhân viên giao hàng** | Nhận đơn giao, xem địa chỉ và ghi chú đường đi; cập nhật thời điểm giao thành công. |
| **Nhân viên kho** | Quản lý nguyên liệu, nhà cung cấp; lập phiếu nhập theo lô & hạn sử dụng, phiếu xuất, ghi nhận hao hụt; theo dõi cảnh báo tồn thấp và lô sắp hết hạn trong 7 ngày. |
| **Quản lý** | Quản lý loại sản phẩm, sản phẩm, combo, khuyến mãi; quản lý nhân sự, phân công ca; duyệt phiếu nhập, hao hụt, điều chỉnh/hủy đơn; xem Dashboard, xuất báo cáo PDF/Excel, đối soát ca và xử lý phản hồi. |

### 4.2. Các route chính

| Chức năng | Route | Vai trò | Thành phần CSDL |
| --- | --- | --- | --- |
| Trang chủ, tìm kiếm, lọc thực đơn | `GET /menu` | Khách | `SANPHAM`, `LOAISP`, `COMBO` |
| Giỏ hàng, đặt hàng | `POST /orders` | Khách, Thu ngân | `sp_TaoDonHang` |
| Đăng nhập, phân quyền | `POST /login` | Mọi nhân viên | `NHANVIEN`, `CHUCVU` |
| Quản lý sản phẩm, combo | `/admin/products`, `/admin/combos` | Quản lý | `SANPHAM`, `COMBO`, `CT_COMBO` |
| Hàng đợi bếp, đổi trạng thái | `GET /kitchen`, `POST /orders/:id/status` | Bếp, Thu ngân | `vw_ChiTietDonHang`, `sp_CapNhatTrangThaiDon` |
| Lập hóa đơn, thanh toán | `POST /orders/:id/invoice` | Thu ngân | `sp_LapHoaDon`, `trg_THANHTOAN_TichDiem` |
| Nhập – xuất kho, hao hụt | `/inventory/*` | Kho, Quản lý | `PHIEUNHAPKHO`, `PHIEUXUATKHO`, `HAOHUT`, `vw_TonKhoNguyenLieu` |
| Dashboard, báo cáo | `GET /reports` | Quản lý | `vw_DoanhThuNgay`, `sp_ThongKeDoanhThu` |

---

## 5. Cấu trúc thư mục dự án

```text
JOLLIBEE/
├── TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx   # Báo cáo tiểu luận hoàn chỉnh
├── Jollibee_CSDL.sql                   # Kịch bản khởi tạo CSDL, dữ liệu mẫu, View/SP/Trigger
├── README.md                           # Tài liệu hướng dẫn dự án
├── AGENTS.md                           # Hướng dẫn kỹ thuật cho AI coding agents
├── app.js                              # Khởi tạo Express, session, middleware, nạp route
├── package.json                        # Khai báo phụ thuộc và scripts
├── .env.example                        # Mẫu biến môi trường kết nối CSDL
├── .env                                # Biến môi trường thực tế (không đưa lên Git)
├── config/
│   └── db.js                           # Connection Pool tới SQL Server (mssql)
├── middleware/
│   └── auth.js                         # Kiểm tra đăng nhập, phân quyền theo chức vụ
├── routes/                             # Định tuyến: menu, order, kitchen, inventory, admin, report
├── controllers/                        # Xử lý yêu cầu, gọi model, chọn view
├── models/                             # Gọi Stored Procedure / View / truy vấn tham số hóa
├── views/                              # Giao diện EJS (partials, menu, cart, admin, dashboard)
└── public/                             # CSS, JavaScript phía client, hình ảnh sản phẩm
```

---

## 6. Hướng dẫn cài đặt và chạy thử nghiệm

### Yêu cầu môi trường
- **Microsoft SQL Server 2019+** (Developer hoặc Express) và **SQL Server Management Studio (SSMS)**
- **Node.js LTS (18+)** và **npm**
- Trình duyệt web hiện đại

### Các bước cài đặt

1. **Khởi tạo Cơ sở dữ liệu:**
   - Mở **SSMS**, kết nối tới SQL Server.
   - Mở và thực thi toàn bộ tệp `Jollibee_CSDL.sql` để tạo CSDL `JollibeeDB` cùng 33 bảng, 353 bản ghi dữ liệu mẫu, 9 chỉ mục, 4 View, 4 Stored Procedure, 3 Trigger và phân quyền. *(Hoặc dùng Restore Database nếu có tệp `.bak`.)*
2. **Cấu hình biến môi trường:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Điền các thông số trong `.env`:
   ```env
   DB_HOST=localhost
   DB_NAME=JollibeeDB
   DB_USER=sa
   DB_PASS=your_password
   SESSION_SECRET=your_session_secret
   PORT=3000
   ```
3. **Cài đặt thư viện và khởi chạy Website:**
   ```powershell
   npm install
   npm start
   ```
4. **Truy cập ứng dụng:** mở trình duyệt tại `http://localhost:3000`.

---

## 7. Tài khoản dùng thử & Đối chiếu dữ liệu mẫu

### Tài khoản mặc định (mật khẩu chung: `Jollibee@123`)

| Tên đăng nhập | Vai trò |
| --- | --- |
| `nv01` | Quản lý |
| `nv02` | Thu ngân |
| `nv06` | Nhân viên bếp |
| `nv08` | Nhân viên kho |

> **Lưu ý bảo mật:** Bộ dữ liệu mẫu lưu mật khẩu dạng băm SHA-256 để minh họa; khi triển khai thực tế cần sử dụng `bcrypt` hoặc `argon2` kèm salt và đổi mật khẩu mặc định.

### Số liệu chuẩn để đối chiếu trên dữ liệu mẫu (23–25/11/2026)

- **Doanh thu 23–25/11/2026 (`sp_ThongKeDoanhThu`):** `12` hóa đơn — Tổng doanh thu **`1.882.012` VNĐ** (23/11: 7 HĐ / `1.236.712`đ; 24/11: 5 HĐ / `645.300`đ).
- **Cảnh báo tồn kho dưới mức tối thiểu (tại ngày `2026-11-25`):** `Si-rô nước ngọt` (MaNL = 9, tồn `2` bình < tối thiểu `3` bình).
- **Cảnh báo lô sắp hết hạn trong 7 ngày (tại ngày `2026-11-25`):** Lô `7` (`Bánh burger`, HSD `2026-11-28`, còn `1180`) và Lô `9` (`Kem tươi`, HSD `2026-11-30`, còn `42`).
- Hệ thống được kiểm thử theo **20 kịch bản (TC01–TC20)** trong mục 5.6.1 của báo cáo tiểu luận (đăng nhập, phân quyền 403, tạo đơn, ràng buộc `CHECK`/`UNIQUE`/FK, trigger `50040`/`50041`/`50050`/`50051`, SP `50012`/`50013`/`50021`/`50022`, tích điểm tự động, thống kê và xuất PDF/Excel).

---

## 8. Phạm vi và hướng phát triển

- **Phạm vi hiện tại:** Quản lý một chi nhánh; không đi sâu vào kế toán tài chính, tính lương; đơn từ GrabFood/ShopeeFood được nhân viên nhập vào hệ thống và đối soát cuối ngày (không tích hợp API bên thứ ba).
- **Hướng phát triển:** Tích hợp API nền tảng giao đồ ăn và cổng thanh toán (VNPay, MoMo); tự động chọn lô xuất kho theo FEFO; mở rộng đa chi nhánh (`CHINHANH`) và phân tích BI; ứng dụng di động cho khách hàng và shipper; kiểm thử tự động.
