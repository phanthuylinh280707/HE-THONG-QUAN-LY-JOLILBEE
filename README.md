Website quản lý đặt hàng và bán hàng Jollibee
1. Giới thiệu
Dự án xây dựng website minh họa cho đề tài tiểu luận học phần Hệ Cơ sở dữ liệu:
Xây dựng hệ thống quản lý đặt hàng và bán hàng tại cửa hàng thức ăn nhanh Jollibee
Mô hình áp dụng cho chi nhánh 156 Nguyễn Huệ, Huế.

Website là lớp ứng dụng khai thác cơ sở dữ liệu quan hệ JollibeeDB trên Microsoft SQL Server. Mục tiêu là hỗ trợ trình bày và thực hiện các nghiệp vụ chính của cửa hàng trong phạm vi tiểu luận, đồng thời minh họa việc vận dụng thiết kế CSDL, chuẩn hóa, ràng buộc toàn vẹn và xử lý nghiệp vụ bằng T-SQL.
2. Mục tiêu hệ thống
- Tập trung hóa dữ liệu khách hàng, thành viên, nhân viên, sản phẩm, combo, khuyến mãi, đơn hàng, hóa đơn, thanh toán và kho nguyên vật liệu.
- Hỗ trợ quy trình từ xem thực đơn, tạo đơn, xác nhận, chế biến, phục vụ/giao hàng đến thanh toán.
- Quản lý nhập kho, xuất kho, hao hụt và theo dõi tồn kho theo lô, hạn sử dụng.
- Phân quyền thao tác theo chức vụ.
- Cung cấp dashboard, thống kê doanh thu, in hóa đơn và xuất báo cáo PDF/Excel.
- Làm rõ cách website kết nối và khai thác trực tiếp Microsoft SQL Server.
3. Phạm vi nghiệp vụ
Hệ thống gồm 5 phân hệ:
1. Khách hàng, thành viên và phản hồi: thông tin khách hàng, thẻ thành viên, điểm tích lũy, hạng thành viên và phản hồi.
2. Nhân sự và ca làm việc: thông tin nhân viên, chức vụ, phân công ca và bàn giao ca.
3. Sản phẩm, combo và khuyến mãi: danh mục món ăn, combo, giá bán, trạng thái kinh doanh và chương trình ưu đãi.
4. Đơn hàng, giao hàng và thanh toán: kênh đặt hàng, hình thức phục vụ, trạng thái đơn, hóa đơn và phương thức thanh toán.
5. Nguyên vật liệu và kho: nhà cung cấp, công thức chế biến, lô nhập, phiếu nhập/xuất, hao hụt và tồn kho.
Vai trò sử dụng
Vai trò	Nhiệm vụ chính
Khách hàng	Xem thực đơn, tìm kiếm/lọc món, chọn combo và đặt hàng
Phục vụ	Tiếp nhận yêu cầu và hỗ trợ tạo đơn
Thu ngân	Tạo/xác nhận đơn, lập hóa đơn và xử lý thanh toán
Bếp	Xem hàng đợi và cập nhật trạng thái chế biến
Giao hàng	Theo dõi và cập nhật trạng thái giao nhận
Nhân viên kho	Lập phiếu nhập/xuất, ghi nhận hao hụt và kiểm tra tồn
Quản lý	Quản trị danh mục, duyệt nghiệp vụ cần thiết, theo dõi và xem báo cáo


Quyền truy cập phải được kiểm tra ở phía máy chủ; không chỉ ẩn nút hoặc menu trên giao diện.
4. Công nghệ sử dụng
Theo thiết kế trong báo cáo tiểu luận:
- Backend: Node.js, Express.js.
- Giao diện: EJS, HTML5, CSS3, JavaScript, Bootstrap.
- Cơ sở dữ liệu: Microsoft SQL Server 2019 trở lên.
- Kết nối CSDL: thư viện mssql, sử dụng connection pool.
- Quản lý cấu hình: biến môi trường trong .env.
- Kiểm thử: các kịch bản kiểm thử chức năng, dữ liệu và phân quyền.
Lưu ý: Báo cáo mô tả kiến trúc và công nghệ mục tiêu. Cấu trúc thư mục và các lệnh dưới đây là cấu trúc/thiết lập theo báo cáo; cần đối chiếu với mã nguồn thực tế của repository trước khi thay đổi hoặc khẳng định chức năng đã hoàn thiện.

5. Kiến trúc mã nguồn đề xuất
Tổ chức theo mô hình MVC:
jollibee-web/
├── app.js                 # Khởi tạo Express, session, middleware và routes
├── .env                   # Cấu hình riêng trên máy, không commit
├── .env.example           # Mẫu biến môi trường, không chứa bí mật
├── config/
│   └── db.js              # Connection pool SQL Server
├── middleware/
│   └── auth.js            # Xác thực và phân quyền
├── routes/                # Định tuyến theo phân hệ
├── controllers/           # Xử lý request và điều phối nghiệp vụ
├── models/                # Truy vấn SQL và gọi Stored Procedure
├── views/                 # Các trang và partial EJS
└── public/
    ├── css/
    ├── js/
    └── images/
- View: chỉ đảm nhiệm hiển thị dữ liệu và biểu mẫu.
- Controller: nhận request, kiểm tra dữ liệu/quyền, gọi model và chọn view.
- Model: truy cập SQL Server bằng truy vấn tham số hóa hoặc Stored Procedure.
- Middleware: xác thực phiên đăng nhập và kiểm tra vai trò trước khi vào route được bảo vệ.
6. Chức năng website
Phân hệ	Chức năng dự kiến
Thực đơn	Hiển thị sản phẩm/combo đang bán; tìm kiếm theo tên và lọc theo nhóm
Giỏ hàng & đặt hàng	Chọn món, số lượng, ghi chú; chọn ăn tại quán, mang đi hoặc giao hàng
Tài khoản nhân viên	Đăng nhập, đăng xuất và phân quyền theo chức vụ
Quản trị	Quản lý sản phẩm, combo và khuyến mãi; ngừng kinh doanh bằng cách đổi trạng thái
Đơn hàng	Theo dõi trạng thái, hàng đợi bếp và nhật ký thay đổi
Hóa đơn & thanh toán	Lập hóa đơn, ghi nhận phương thức và trạng thái thanh toán, in hóa đơn
Kho	Quản lý phiếu nhập/xuất, lô hàng, hạn sử dụng, tồn kho và hao hụt
Báo cáo	Dashboard, doanh thu theo thời gian/kênh, cảnh báo kho, xuất PDF/Excel


Luồng trạng thái đơn hàng
Chờ xác nhận → Đã xác nhận → Đang chế biến → Đã hoàn thành → Sẵn sàng phục vụ/giao → Đã phục vụ/Đã giao

Đơn có thể chuyển sang trạng thái Đã hủy theo quy tắc nghiệp vụ. Việc hủy sau khi đã vào bếp cần có quản lý duyệt. Các lần chuyển trạng thái phải lưu nhật ký, người thực hiện, thời gian và lý do.
7. Cơ sở dữ liệu và quy tắc quan trọng
Tên cơ sở dữ liệu trong báo cáo: JollibeeDB. Báo cáo thiết kế 33 thực thể, tổ chức thành 5 phân hệ và chuẩn hóa đến 3NF.

Một số bảng nghiệp vụ tiêu biểu:
- Khách hàng/thành viên: KHACHHANG, THETHANHVIEN, HANGTHANHVIEN, LICHSU_DIEM, PHANHOI.
- Nhân sự: NHANVIEN, CHUCVU, CALAMVIEC, PHANCONG_CA, BANGIAO_CA.
- Thực đơn: LOAISP, SANPHAM, COMBO, CT_COMBO, KHUYENMAI, CT_KHUYENMAI.
- Đơn hàng: KENHDATHANG, DONHANG, CT_DONHANG, NHATKY_DONHANG, GIAOHANG, HOADON, THANHTOAN.
- Kho: NGUYENLIEU, NHACUNGCAP, CUNG_CAP, CONGTHUC, PHIEUNHAPKHO, CT_PHIEUNHAPKHO, PHIEUXUATKHO, CT_PHIEUXUATKHO, HAOHUT.
Các đối tượng CSDL được nêu trong báo cáo:
- Views: vw_ChiTietDonHang, vw_TonKhoTheoLo, vw_TonKhoNguyenLieu, vw_DoanhThuNgay.
- Stored Procedures: sp_TaoDonHang, sp_CapNhatTrangThaiDon, sp_LapHoaDon, sp_ThongKeDoanhThu.
- Triggers: trg_CT_DONHANG_KiemTra, trg_CT_PHIEUXUATKHO_KiemTraTon, trg_THANHTOAN_TichDiem.
- Kiểu bảng: TVP_ChiTietDon.
Quy tắc dữ liệu cần giữ
- Mọi bảng cần khóa chính; các quan hệ cần khóa ngoại và ràng buộc phù hợp.
- Dùng CHECK, UNIQUE, DEFAULT, NOT NULL để bảo vệ dữ liệu.
- Không xóa vật lý sản phẩm/combo/nhân viên đã có giao dịch; chuyển trạng thái để giữ lịch sử.
- Lưu đơn giá bán tại thời điểm giao dịch trong CT_DONHANG, không lấy giá hiện tại để ghi đè hóa đơn cũ.
- Không cho phép đơn hàng có chi tiết rỗng hoặc một dòng đồng thời chọn cả sản phẩm và combo.
- Các nghiệp vụ nhiều bước phải dùng transaction để tránh dữ liệu dở dang.
- Tồn kho được tính từ các lô nhập đã duyệt, trừ số lượng xuất và hao hụt; không xuất vượt tồn hoặc xuất từ lô chưa được duyệt.
- Thanh toán thành công mới phát sinh tích điểm; mỗi hóa đơn chỉ được tích điểm một lần.
- Các đơn từ nền tảng giao đồ ăn bên thứ ba được nhân viên nhập vào hệ thống và đối soát cuối ngày; phạm vi tiểu luận không bao gồm tích hợp API trực tiếp với các nền tảng đó.
8. Cài đặt và chạy dự án
Yêu cầu môi trường
- Microsoft SQL Server 2019 trở lên (Developer hoặc Express).
- SQL Server Management Studio (SSMS).
- Node.js LTS phiên bản 18 trở lên và npm.
- Trình duyệt hiện đại.
Bước 1: Tạo cơ sở dữ liệu
1. Mở SSMS và kết nối tới SQL Server.
2. Mở script Jollibee_CSDL.sql (nếu có trong repository).
3. Chạy script để tạo JollibeeDB, các bảng, dữ liệu mẫu, Views, Stored Procedures và Triggers.
4. Nếu dự án cung cấp tệp .bak, có thể khôi phục database bằng chức năng Restore Database trong SSMS.
5. Tạo tài khoản SQL riêng cho ứng dụng và chỉ cấp quyền cần thiết trên JollibeeDB.
Bước 2: Cấu hình biến môi trường
Tại thư mục dự án, tạo .env từ .env.example (nếu tệp mẫu có sẵn):
DB_HOST=localhost
DB_USER=your_sql_user
DB_PASS=your_sql_password
DB_NAME=JollibeeDB
DB_PORT=1433
SESSION_SECRET=replace_with_a_long_random_secret
PORT=3000
Tên biến phải khớp với cách đọc cấu hình trong config/db.js và app.js của mã nguồn thực tế. Không đưa .env, mật khẩu hoặc khóa bí mật lên Git.
Bước 3: Cài đặt thư viện và khởi chạy (Mã nguồn thực tế: Python Flask + pyodbc)
> Lưu ý đối chiếu báo cáo: Báo cáo tiểu luận đề xuất kiến trúc mục tiêu Node.js/Express/EJS/mssql; mã nguồn thực tế trong repository đã được triển khai hoàn chỉnh bằng **Python (Flask) + Jinja2 + Bootstrap 5 + pyodbc** (tận dụng `db_connect.py` có sẵn), bảo toàn đầy đủ mô hình MVC, 26 chức năng, kết nối trực tiếp SQL Server `JollibeeDB` và toàn bộ 4 View, 4 Stored Procedure, 3 Trigger.

Cài đặt thư viện Python:
pip install -r requirements.txt

Kiểm tra kết nối SQL Server:
python db_connect.py

Khởi chạy website:
python app.py

Chạy bộ kiểm thử tự động:
python -m unittest discover -s tests -v

Bước 4: Mở website
Truy cập:
http://localhost:5000
Nếu cổng hoặc địa chỉ được cấu hình khác trong .env (`PORT`), sử dụng giá trị tương ứng.
Tài khoản dữ liệu mẫu
Báo cáo tiểu luận ghi nhận các tài khoản thử nghiệm nv01 (quản lý), nv02 (thu ngân), nv06 (bếp), nv08 (kho), mật khẩu mẫu Jollibee@123. Chỉ sử dụng nếu các tài khoản này thực sự tồn tại trong bộ dữ liệu SQL đi kèm. Hãy đổi mật khẩu trước khi triển khai; không dùng tài khoản mẫu trong môi trường thật.
9. Kiểm thử
Các ca kiểm thử cần bao phủ tối thiểu:
- Đăng nhập đúng/sai và không tạo phiên khi đăng nhập thất bại.
- Tài khoản không đủ quyền không truy cập được route quản trị.
- Tạo đơn hợp lệ; kiểm tra hình thức phục vụ và dữ liệu bắt buộc.
- Không thêm món ngừng bán; không sửa đơn giá lịch sử.
- Chuyển trạng thái đơn tuần tự; hủy đơn sau khi vào bếp phải có duyệt.
- Không lập hóa đơn trùng; từ chối khuyến mãi không đủ điều kiện.
- Tích điểm đúng khi thanh toán thành công và không cộng lặp.
- Không xuất kho vượt tồn hoặc từ lô nhập chưa duyệt.
- Ràng buộc UNIQUE/CHECK/FOREIGN KEY hoạt động.
- Báo cáo doanh thu và tệp PDF/Excel khớp với dữ liệu truy vấn.
Báo cáo có danh sách 20 kịch bản kiểm thử; cần điền kết quả thực tế sau khi chạy trên môi trường của nhóm. Không đánh dấu kiểm thử là đạt nếu chưa thực hiện.
10. Bảo mật và lưu ý phát triển
- Không kết nối SQL Server trực tiếp từ trình duyệt.
- Không nối chuỗi dữ liệu người dùng vào câu lệnh SQL; luôn dùng tham số.
- Dùng middleware phía server để kiểm tra đăng nhập và vai trò.
- Không trả mật khẩu hoặc hash mật khẩu về giao diện; không ghi bí mật vào log.
- Dùng cơ chế băm mật khẩu phù hợp như bcrypt/Argon2 khi triển khai thực tế; không giữ mật khẩu mẫu.
- Không commit .env, tệp backup chứa dữ liệu nhạy cảm hoặc thông tin đăng nhập.
- Bảo vệ các thao tác thay đổi dữ liệu bằng xác thực, phân quyền và kiểm tra đầu vào ở cả ứng dụng lẫn CSDL.
- Ưu tiên Stored Procedure cho nghiệp vụ nhiều bước; truy vấn đọc phải tham số hóa.
- Giữ giao diện tiếng Việt có dấu và responsive.
11. Phạm vi ngoài đề tài
Theo báo cáo, hệ thống tập trung vào nghiệp vụ của một chi nhánh. Đề tài không đi sâu vào kế toán tài chính, tính lương nhân viên và không tích hợp API trực tiếp với các nền tảng giao đồ ăn bên thứ ba.
12. Tài liệu liên quan
Tài liệu phân tích nghiệp vụ, thiết kế CSDL, mô tả giao diện, truy vấn T-SQL và kịch bản kiểm thử được trình bày trong báo cáo tiểu luận học phần Hệ Cơ sở dữ liệu của nhóm.