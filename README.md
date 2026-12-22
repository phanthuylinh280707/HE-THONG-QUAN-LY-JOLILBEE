# Website Quản lý Đặt hàng và Bán hàng Jollibee

## 1. Giới thiệu

Dự án xây dựng website minh họa cho đề tài tiểu luận học phần **Hệ Cơ sở dữ liệu**:

> **Xây dựng hệ thống quản lý đặt hàng và bán hàng tại cửa hàng thức ăn nhanh Jollibee** — mô hình chi nhánh **156 Nguyễn Huệ, Huế**.

Website khai thác trực tiếp cơ sở dữ liệu quan hệ `JollibeeDB` trên **Microsoft SQL Server**, minh họa thiết kế CSDL (33 thực thể, chuẩn hóa 3NF), ràng buộc toàn vẹn (`PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `DEFAULT`) và xử lý nghiệp vụ bằng T-SQL (Views, Stored Procedures, Triggers).

## 2. Phạm vi nghiệp vụ (5 phân hệ)

1. **Khách hàng, thành viên và phản hồi:** thông tin khách hàng, thẻ thành viên, điểm tích lũy, hạng thành viên và phản hồi.
2. **Nhân sự và ca làm việc:** nhân viên, chức vụ, phân công ca và bàn giao ca.
3. **Sản phẩm, combo và khuyến mãi:** danh mục món ăn, combo, giá bán, trạng thái kinh doanh và chương trình ưu đãi.
4. **Đơn hàng, giao hàng và thanh toán:** kênh đặt hàng, hình thức phục vụ (ăn tại quán, mang đi, giao hàng), luồng trạng thái, hóa đơn và thanh toán.
5. **Nguyên vật liệu và kho:** nhà cung cấp, công thức chế biến, lô nhập, phiếu nhập/xuất, hao hụt và tồn kho theo hạn sử dụng.

### Vai trò sử dụng

| Vai trò | Nhiệm vụ chính |
| --- | --- |
| Khách hàng | Xem thực đơn, tìm kiếm/lọc món, chọn combo và đặt hàng |
| Phục vụ | Tiếp nhận yêu cầu và hỗ trợ tạo đơn |
| Thu ngân | Tạo/xác nhận đơn, lập hóa đơn và xử lý thanh toán |
| Nhân viên bếp | Xem hàng đợi và cập nhật trạng thái chế biến |
| Nhân viên giao hàng | Theo dõi và cập nhật trạng thái giao nhận |
| Nhân viên kho | Lập phiếu nhập/xuất, ghi nhận hao hụt và kiểm tra tồn |
| Quản lý | Quản trị danh mục, duyệt nghiệp vụ, theo dõi và xem báo cáo |

> Quyền truy cập luôn được kiểm tra ở phía máy chủ (`utils/auth.py`), không chỉ ẩn giao diện.

## 3. Công nghệ và cấu trúc mã nguồn

- **Backend:** Python 3, Flask (kiến trúc MVC với 7 Blueprint).
- **Giao diện:** Jinja2, HTML5, CSS3, JavaScript, Bootstrap 5 (tiếng Việt có dấu, responsive).
- **Cơ sở dữ liệu:** Microsoft SQL Server 2019+ (`JollibeeDB`), kết nối bằng `pyodbc` (truy vấn tham số hóa `?`).
- **Xuất báo cáo & bảo mật:** `openpyxl` (Excel), `reportlab` (PDF), `bcrypt` (mật khẩu), `python-dotenv` (`.env`), CSRF protection.

> *Lưu ý đối chiếu báo cáo:* Báo cáo tiểu luận đề xuất kiến trúc mục tiêu Node.js/Express/EJS/`mssql`; mã nguồn thực tế được triển khai hoàn chỉnh bằng **Python (Flask) + Jinja2 + Bootstrap 5 + `pyodbc`** (tận dụng `db_connect.py`), bảo toàn đầy đủ mô hình MVC, 5 phân hệ nghiệp vụ và toàn bộ đối tượng T-SQL trong `Jollibee_CSDL.sql`.

```text
JOLLIBEE/
├── app.py                   # Điểm khởi chạy Flask, đăng ký 7 Blueprint, CSRF, error handlers
├── config.py                # Cấu hình ứng dụng và hằng số nghiệp vụ (vai trò, trạng thái)
├── db_connect.py            # Kết nối SQL Server (pyodbc) đọc từ .env & script test kết nối
├── Jollibee_CSDL.sql        # Script tạo JollibeeDB (33 bảng, dữ liệu mẫu, Views, SP, Triggers)
├── requirements.txt         # Danh sách thư viện Python
├── .env.example             # Mẫu biến môi trường (không chứa bí mật)
├── models/                  # Tầng Model truy vấn SQL Server & gọi Stored Procedure
├── routes/                  # 7 Blueprint (public, auth, order, billing, admin, inventory, report)
├── utils/                   # Tiện ích DB, phân quyền, định dạng, xuất Excel/PDF
├── templates/               # Giao diện Jinja2 (public, auth, orders, billing, admin, inventory, reports)
├── static/                  # CSS, JS, hình ảnh
└── tests/
    └── test_app.py          # Bộ kiểm thử tự động (unittest)
```

## 4. Cơ sở dữ liệu và quy tắc nghiệp vụ cốt lõi

Các đối tượng T-SQL trong `Jollibee_CSDL.sql`:
- **Views:** `vw_ChiTietDonHang`, `vw_TonKhoTheoLo`, `vw_TonKhoNguyenLieu`, `vw_DoanhThuNgay`.
- **Stored Procedures:** `sp_TaoDonHang`, `sp_CapNhatTrangThaiDon`, `sp_LapHoaDon`, `sp_ThongKeDoanhThu`.
- **Triggers:** `trg_CT_DONHANG_KiemTra`, `trg_CT_PHIEUXUATKHO_KiemTraTon`, `trg_THANHTOAN_TichDiem`.
- **Table-valued parameter:** `TVP_ChiTietDon`.

Luồng trạng thái đơn hàng:
`Chờ xác nhận → Đã xác nhận → Đang chế biến → Đã hoàn thành → Sẵn sàng phục vụ/giao → Đã phục vụ/Đã giao` (hủy sau khi vào bếp yêu cầu Quản lý duyệt).

Quy tắc bắt buộc:
- Không xóa vật lý đối tượng đã có giao dịch lịch sử; chuyển trạng thái ngừng hoạt động.
- Lưu `DonGiaBan` tại thời điểm đặt trong `CT_DONHANG`, không ghi đè hóa đơn lịch sử.
- Mỗi dòng chi tiết đơn chọn đúng một trong hai: sản phẩm hoặc combo; không cho đơn rỗng.
- Chỉ xuất kho từ lô thuộc phiếu nhập đã duyệt và không vượt tồn còn lại.
- Tích điểm một lần duy nhất khi thanh toán thành công.

## 5. Cài đặt và chạy dự án

### Yêu cầu môi trường
- Microsoft SQL Server 2019+ và SQL Server Management Studio (SSMS)
- ODBC Driver 17/18 for SQL Server
- Python 3.10 trở lên

### Bước 1: Tạo cơ sở dữ liệu
Mở `Jollibee_CSDL.sql` trong SSMS và chạy để tạo `JollibeeDB` cùng toàn bộ bảng, dữ liệu mẫu, Views, Stored Procedures và Triggers.

### Bước 2: Cấu hình biến môi trường
Sao chép `.env.example` thành `.env` và điền thông tin SQL Server thực tế (`DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASS`, `SESSION_SECRET`, `PORT`). Không commit tệp `.env` lên Git.

### Bước 3: Cài đặt thư viện và khởi chạy

```bash
pip install -r requirements.txt
python db_connect.py
python app.py
```

Truy cập website tại `http://localhost:5000` (hoặc cổng `PORT` trong `.env`).

### Bước 4: Chạy kiểm thử tự động

```bash
python -m unittest discover -s tests -v
```

### Tài khoản dữ liệu mẫu
Theo bộ dữ liệu mẫu trong báo cáo: `nv01` (Quản lý), `nv02` (Thu ngân), `nv06` (Bếp), `nv08` (Kho) — mật khẩu mẫu `Jollibee@123`. Đổi mật khẩu trước khi triển khai thực tế.

## 6. Phạm vi ngoài đề tài

Hệ thống tập trung vào nghiệp vụ một chi nhánh; không tích hợp API trực tiếp tới GrabFood/ShopeeFood, không đi sâu kế toán tài chính và không tính lương nhân viên.

## 7. Tài liệu liên quan

- Báo cáo tiểu luận: `TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx`
- Hướng dẫn phát triển & quy tắc nghiệp vụ: `AGENTS.md`
