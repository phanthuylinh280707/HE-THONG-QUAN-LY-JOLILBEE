# AGENTS.md — Hướng dẫn cho AI Agent và người phát triển

## 1. Mục tiêu dự án

Đây là website phục vụ tiểu luận học phần **Hệ Cơ sở dữ liệu**, với đề tài:

> **Xây dựng hệ thống quản lý đặt hàng và bán hàng tại cửa hàng thức ăn nhanh Jollibee** (mô hình chi nhánh 156 Nguyễn Huệ, Huế).

Mọi thay đổi mã nguồn phải phục vụ mục tiêu minh họa quy trình nghiệp vụ, khai thác CSDL SQL Server và trình bày được các chức năng trong báo cáo. Không tự ý biến dự án thành hệ thống khác hoặc mở rộng ngoài phạm vi khi chưa được yêu cầu.

## 2. Nguồn sự thật và nguyên tắc làm việc

1. Đọc `README.md`, cấu trúc repository, `package.json` (nếu có), `.env.example`, script SQL (`Jollibee_CSDL.sql`) và mã nguồn liên quan trước khi sửa.
2. Báo cáo tiểu luận (`TIỂU_LUẬN_HỆ_CSDL_hoàn_chỉnh.docx`) là nguồn mô tả nghiệp vụ và thiết kế mục tiêu. Mã nguồn hiện tại mới là nguồn xác định chức năng nào đã thực sự được triển khai.
3. Không giả định file, route, bảng, cột, Stored Procedure, script hoặc package tồn tại nếu chưa kiểm tra repository/SQL.
4. Nếu báo cáo và mã nguồn có khác biệt, nêu rõ khác biệt; không âm thầm viết lại toàn bộ hệ thống để ép khớp.
5. Ưu tiên sửa nhỏ, đúng phạm vi; không thay đổi hàng loạt hoặc tái cấu trúc không cần thiết.
6. Trước khi thêm dependency, kiểm tra package hiện có và cân nhắc khả năng đáp ứng bằng thư viện đang dùng.
7. Không tự tạo dữ liệu nghiệp vụ giả để che lỗi truy vấn. Dữ liệu mẫu chỉ dùng khi được xác định rõ là seed/demo.

## 3. Công nghệ và kiến trúc mục tiêu

Theo báo cáo:

- **Backend:** Node.js (LTS 18 trở lên), Express.js.
- **Giao diện:** EJS, HTML5, CSS3, JavaScript, Bootstrap.
- **Cơ sở dữ liệu:** Microsoft SQL Server 2019 trở lên (`JollibeeDB`).
- **Kết nối CSDL:** `mssql` để kết nối SQL Server và quản lý connection pool.
- **Kiến trúc:** MVC, tách `routes`, `controllers`, `models`, `views`, `middleware`, `config`, `public`.

Cấu trúc tham chiếu:

```text
app.js
config/db.js
middleware/auth.js
routes/
controllers/
models/
views/
public/
```

> **Lưu ý hiện trạng:** Đây là cấu trúc định hướng theo báo cáo, không phải bằng chứng rằng repository đã có đủ các tệp/thư mục trên. Hiện tại repository đang có `Jollibee_CSDL.sql`, `db_connect.py` (mô-đun kiểm tra kết nối SQL Server bằng Python/`pyodbc`), `.env.example`, `README.md`, `AGENTS.md` và báo cáo tiểu luận. Hãy tuân theo cấu trúc thực tế hiện có nếu nó đã được tổ chức khác một cách nhất quán.

## 4. Quy tắc nghiệp vụ bắt buộc

### 4.1 Đơn hàng

- Hỗ trợ các kênh đặt hàng được lưu trong CSDL; đơn từ ứng dụng bên thứ ba được nhân viên nhập vào, không xây dựng tích hợp API bên thứ ba trong phạm vi hiện tại.
- Hình thức phục vụ gồm: ăn tại quán, mang đi và giao hàng tận nơi.
- Đơn hàng mới bắt đầu ở trạng thái **Chờ xác nhận**.
- Luồng trạng thái theo thiết kế:
  `Chờ xác nhận → Đã xác nhận → Đang chế biến → Đã hoàn thành → Sẵn sàng phục vụ/giao → Đã phục vụ/Đã giao`.
- Trạng thái **Đã hủy** phải tuân thủ điều kiện nghiệp vụ; hủy sau khi đã vào bếp cần có quản lý duyệt.
- Ghi nhật ký thay đổi trạng thái/điều chỉnh gồm người thực hiện, thời gian, giá trị cũ/mới và lý do khi nghiệp vụ yêu cầu.
- Không cho tạo đơn không có chi tiết. Mỗi dòng chi tiết chọn đúng một trong hai: sản phẩm hoặc combo.

### 4.2 Giá bán, hóa đơn và thanh toán

- Lưu `DonGiaBan` tại thời điểm đặt/bán trong chi tiết đơn hàng.
- Không dùng giá hiện tại của `SANPHAM`/`COMBO` để ghi đè dữ liệu hóa đơn lịch sử.
- Không lập nhiều hóa đơn cho cùng một đơn hàng nếu thiết kế CSDL quy định quan hệ một-một.
- Chỉ áp dụng khuyến mãi khi đáp ứng thời gian và điều kiện tối thiểu.
- Tính tổng thanh toán theo dữ liệu nghiệp vụ: tiền hàng, giảm giá và phí giao hàng.
- Tích điểm khi thanh toán chuyển sang thành công; bảo đảm một hóa đơn chỉ được tích điểm một lần.
- Phương thức thanh toán từ nền tảng đối tác có thể ở trạng thái chờ đối soát theo thiết kế.

### 4.3 Sản phẩm, combo và khuyến mãi

- Không hiển thị sản phẩm/combo đã ngừng bán trong thực đơn đặt hàng.
- Không xóa vật lý sản phẩm, combo hoặc đối tượng đã có giao dịch lịch sử; chuyển trạng thái ngừng hoạt động.
- Không sửa cấu trúc combo theo cách làm thay đổi nội dung giao dịch đã phát sinh.
- Không cho phép dòng đơn hàng tham chiếu đồng thời sản phẩm và combo hoặc không tham chiếu đối tượng nào.

### 4.4 Kho nguyên vật liệu

- Theo dõi nguyên vật liệu theo từng lô nhập và hạn sử dụng.
- Phiếu nhập chỉ được cộng vào tồn sau khi quản lý phê duyệt.
- Tồn lô được tính theo số lượng nhập trừ số lượng xuất và hao hụt theo dữ liệu thực tế.
- Không xuất từ lô chưa được duyệt hoặc xuất vượt số lượng còn lại.
- Ghi nhận hao hụt riêng, kèm lý do và người xác nhận/duyệt theo mô hình dữ liệu.
- Hỗ trợ cảnh báo tồn dưới mức tối thiểu và lô sắp hết hạn.

### 4.5 Vai trò và quyền hạn

Các vai trò nghiệp vụ gồm: khách hàng, phục vụ, thu ngân, bếp, giao hàng, kho và quản lý. Quyền cụ thể phải đối chiếu với dữ liệu `CHUCVU`/phân quyền và thiết kế SQL thực tế.

Ví dụ theo báo cáo:

- **Thu ngân:** tạo/xác nhận đơn, lập hóa đơn, thanh toán.
- **Bếp:** xem hàng đợi và cập nhật trạng thái chế biến.
- **Kho:** quản lý nhập/xuất và hao hụt.
- **Quản lý:** quản trị, duyệt nghiệp vụ cần thiết, thống kê và báo cáo.

Luôn kiểm tra quyền ở backend/middleware và tại tầng dữ liệu khi phù hợp. Ẩn menu trên frontend không phải là biện pháp phân quyền.

## 5. Quy tắc làm việc với SQL Server

1. Dùng connection pool dùng chung theo cấu hình dự án; không mở kết nối mới tùy tiện cho từng truy vấn nếu không cần thiết.
2. Mọi giá trị do người dùng cung cấp phải truyền bằng parameter của `mssql` (hoặc tham số hóa tương đương); tuyệt đối không nối chuỗi để tạo SQL.
3. Dùng Stored Procedure đã có cho nghiệp vụ tương ứng nếu procedure phù hợp và tồn tại trong database.
4. Các nghiệp vụ nhiều bước phải bảo đảm tính nguyên tử bằng transaction; xử lý lỗi và rollback đúng cách.
5. Không tự ý đổi tên bảng/cột, kiểu dữ liệu, khóa hoặc quan hệ nếu chưa kiểm tra toàn bộ nơi sử dụng và script CSDL.
6. Không xóa dữ liệu lịch sử để làm cho giao diện hiển thị đúng.
7. Không đưa tài khoản SQL có quyền cao vào cấu hình ứng dụng; ưu tiên tài khoản riêng với quyền tối thiểu.
8. Giữ nguyên encoding tiếng Việt và dùng kiểu dữ liệu Unicode (`NVARCHAR`) cho nội dung tiếng Việt trong SQL Server.

Các đối tượng đã được định nghĩa trong `Jollibee_CSDL.sql` (cần xác minh đã chạy trên database thực tế trước khi gọi):

- **Views:** `vw_ChiTietDonHang`, `vw_TonKhoTheoLo`, `vw_TonKhoNguyenLieu`, `vw_DoanhThuNgay`.
- **Stored Procedures:** `sp_TaoDonHang`, `sp_CapNhatTrangThaiDon`, `sp_LapHoaDon`, `sp_ThongKeDoanhThu`.
- **Triggers:** `trg_CT_DONHANG_KiemTra`, `trg_CT_PHIEUXUATKHO_KiemTraTon`, `trg_THANHTOAN_TichDiem`.
- **Table-valued parameter type:** `TVP_ChiTietDon`.

## 6. Bảo mật

- Không commit `.env`, mật khẩu, session secret, khóa API, thông tin đăng nhập hoặc dữ liệu cá nhân thật.
- Chỉ đọc cấu hình bí mật từ biến môi trường.
- Không hard-code thông tin kết nối SQL Server.
- Không gửi hash/mật khẩu về trình duyệt, không ghi mật khẩu vào log.
- Dùng cơ chế băm mật khẩu phù hợp cho triển khai thực tế (ưu tiên `bcrypt` hoặc `Argon2`); không dùng mật khẩu mẫu trong môi trường thật.
- Thiết lập session an toàn, bảo vệ các route cần đăng nhập và kiểm tra quyền cho từng thao tác.
- Kiểm tra và chuẩn hóa dữ liệu đầu vào ở backend; ràng buộc CSDL vẫn là lớp bảo vệ cuối cùng.
- Tránh hiển thị stack trace, câu SQL hoặc thông tin kết nối cho người dùng cuối.

## 7. Quy tắc giao diện

- Giao diện sử dụng tiếng Việt có dấu, thuật ngữ thống nhất với báo cáo.
- Thiết kế responsive cho máy tính và điện thoại bằng Bootstrap/CSS hiện có.
- Tách layout/partial EJS dùng chung (header, navigation, footer) nếu phù hợp cấu trúc hiện tại.
- Biểu mẫu cần hiển thị lỗi rõ ràng, giữ lại dữ liệu hợp lệ khi có thể và không chỉ dựa vào kiểm tra JavaScript phía client.
- Không hiển thị hành động mà vai trò hiện tại không được phép thực hiện; backend vẫn phải kiểm tra lại.
- Các trang báo cáo phải lấy dữ liệu từ SQL Server, không tự lưu bản tổng hợp riêng gây lệch số liệu.

## 8. Quy tắc sửa mã nguồn

Khi nhận yêu cầu sửa một chức năng:

1. Xác định `route → controller → model → view` liên quan.
2. Kiểm tra bảng/cột/procedure được sử dụng trong SQL Server script.
3. Tóm tắt nguyên nhân và phạm vi thay đổi trước khi sửa nếu lỗi ảnh hưởng nhiều tầng.
4. Sửa theo đúng luồng MVC, tránh đặt truy vấn SQL trực tiếp trong EJS.
5. Xử lý trạng thái rỗng, dữ liệu không hợp lệ, lỗi SQL và trường hợp không đủ quyền.
6. Không sửa file không liên quan.
7. Cập nhật tài liệu nếu thay đổi cách cài đặt, biến môi trường, route hoặc hành vi nghiệp vụ.

Không được:

- Xóa hoặc ghi đè thay đổi của thành viên khác khi chưa được yêu cầu.
- Thực hiện `reset`/`force push` hoặc thao tác Git phá hủy lịch sử.
- Thay đổi schema trực tiếp trên môi trường dữ liệu dùng chung mà không có script/migration và xác nhận.
- Đánh dấu chức năng đã hoàn thành khi chưa chạy thử.

## 9. Kiểm thử và tiêu chí hoàn thành

Sau mỗi thay đổi:

- Chạy kiểm tra cú pháp/lint/test hiện có trong repository.
- Kiểm thử route với trường hợp hợp lệ, dữ liệu thiếu/sai và người dùng không đủ quyền.
- Kiểm tra lỗi kết nối SQL Server, lỗi procedure và transaction rollback nếu liên quan.
- Kiểm tra giao diện ở kích thước màn hình khác nhau nếu có thay đổi frontend.
- Ghi rõ lệnh đã chạy và kết quả thực tế; không tuyên bố test pass nếu chưa chạy.

Các kịch bản quan trọng cần duy trì gồm:

- Đăng nhập đúng/sai; phân quyền truy cập route.
- Tạo đơn hợp lệ và kiểm tra thông tin bắt buộc theo hình thức phục vụ.
- Chặn món ngừng bán và bảo toàn đơn giá lịch sử.
- Chuyển trạng thái tuần tự; yêu cầu duyệt khi hủy đơn đã vào bếp.
- Ngăn lập hóa đơn trùng và khuyến mãi không hợp lệ.
- Tích điểm chính xác, không cộng lặp.
- Chặn xuất kho vượt tồn hoặc từ lô chưa duyệt.
- Kiểm tra `UNIQUE`, `CHECK`, `FOREIGN KEY`.
- Đối chiếu dashboard, báo cáo PDF/Excel với kết quả SQL.

## 10. Phạm vi không tự ý mở rộng

Trừ khi có yêu cầu mới, không triển khai:

- Kết nối API trực tiếp tới GrabFood, ShopeeFood hoặc nền tảng giao đồ ăn khác.
- Kế toán tài chính chuyên sâu.
- Tính lương nhân viên.
- Chức năng ngoài năm phân hệ nghiệp vụ đã nêu trong `README.md`.

## 11. Cách phản hồi khi thực hiện công việc

Khi hoàn thành một nhiệm vụ, báo cáo ngắn gọn:

- Các file đã thay đổi.
- Chức năng/luồng nghiệp vụ đã xử lý.
- Cấu hình hoặc script SQL cần chạy (nếu có).
- Các lệnh kiểm thử đã thực hiện và kết quả.
- Những phần chưa xác minh hoặc còn cần người dùng cung cấp.

Nếu thiếu thông tin quan trọng như schema thật, tên route, cấu trúc project hoặc thông báo lỗi, hãy kiểm tra repository trước; nếu vẫn thiếu thì hỏi đúng một câu làm rõ thay vì tự đoán.
