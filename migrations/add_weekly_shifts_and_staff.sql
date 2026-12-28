-- Migration an toàn: Nâng cấp PHANCONG_CA (trạng thái Đi làm / Xin nghỉ / Trực thay, người thay thế, ghi chú),
-- nâng cấp BANGIAO_CA (Tiền quỹ đầu ca, liên kết ca kế tiếp) và bổ sung thêm nhân viên ở các chức vụ
-- để đủ lực lượng luân phiên & thay ca 3 ca/ngày x 7 ngày (KHÔNG xóa/ảnh hưởng dữ liệu cũ).

IF COL_LENGTH('dbo.PHANCONG_CA', 'TrangThaiCa') IS NULL
BEGIN
    ALTER TABLE dbo.PHANCONG_CA
        ADD TrangThaiCa NVARCHAR(25) NOT NULL
        CONSTRAINT DF_PHANCONG_CA_TrangThaiCa DEFAULT N'Đi làm'
        CONSTRAINT CK_PHANCONG_CA_TrangThaiCa CHECK (TrangThaiCa IN (N'Đi làm', N'Xin nghỉ', N'Trực thay'));
END;
GO

IF COL_LENGTH('dbo.PHANCONG_CA', 'MaNhanVienThayThe') IS NULL
BEGIN
    ALTER TABLE dbo.PHANCONG_CA
        ADD MaNhanVienThayThe INT NULL
        CONSTRAINT FK_PHANCONG_CA_ThayThe FOREIGN KEY (MaNhanVienThayThe) REFERENCES dbo.NHANVIEN(MaNhanVien);
END;
GO

IF COL_LENGTH('dbo.PHANCONG_CA', 'GhiChu') IS NULL
BEGIN
    ALTER TABLE dbo.PHANCONG_CA
        ADD GhiChu NVARCHAR(255) NULL;
END;
GO

IF COL_LENGTH('dbo.BANGIAO_CA', 'TienDauCa') IS NULL
BEGIN
    ALTER TABLE dbo.BANGIAO_CA
        ADD TienDauCa DECIMAL(14,0) NOT NULL
        CONSTRAINT DF_BANGIAO_CA_TienDauCa DEFAULT 1000000
        CONSTRAINT CK_BANGIAO_CA_TienDauCa CHECK (TienDauCa >= 0);
END;
GO

IF COL_LENGTH('dbo.BANGIAO_CA', 'MaPhanCongKeTiep') IS NULL
BEGIN
    ALTER TABLE dbo.BANGIAO_CA
        ADD MaPhanCongKeTiep INT NULL
        CONSTRAINT FK_BANGIAO_CA_PCKeTiep FOREIGN KEY (MaPhanCongKeTiep) REFERENCES dbo.PHANCONG_CA(MaPhanCong);
END;
GO

-- Bổ sung 10 nhân viên mới (nv13..nv22, mật khẩu mẫu Jollibee@123) ở đầy đủ các chức vụ để luân phiên & thay ca
DECLARE @DefaultHash VARCHAR(64) = '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da';

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv13')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Lê Minh Quân', '1991-05-14', N'Nam', '0905000013', N'23 Hùng Vương, TP Huế', '046091000013', '2024-01-10', 1, 'nv13', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv14')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Nguyễn Thị Kim Anh', '2001-03-19', N'Nữ', '0905000014', N'24 Bà Triệu, TP Huế', '046201000014', '2024-02-15', 2, 'nv14', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv15')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Trần Bảo Ngọc', '2002-08-22', N'Nữ', '0905000015', N'25 Trường Chinh, TP Huế', '046202000015', '2024-03-01', 2, 'nv15', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv16')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Đỗ Hoàng Phúc', '2003-04-11', N'Nam', '0905000016', N'26 Đống Đa, TP Huế', '046203000016', '2024-03-20', 3, 'nv16', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv17')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Vũ Thảo Vy', '2004-09-05', N'Nữ', '0905000017', N'27 Nguyễn Huệ, TP Huế', '046204000017', '2024-04-05', 3, 'nv17', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv18')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Huỳnh Tấn Đạt', '1998-11-17', N'Nam', '0905000018', N'28 Phan Bội Châu, TP Huế', '046198000018', '2024-05-01', 4, 'nv18', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv19')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Ngô Minh Khôi', '1999-06-28', N'Nam', '0905000019', N'29 Lê Quý Đôn, TP Huế', '046199000019', '2024-06-10', 4, 'nv19', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv20')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Tôn Nữ Thanh Trúc', '1996-10-03', N'Nữ', '0905000020', N'30 Mai Thúc Loan, TP Huế', '046196000020', '2024-07-01', 5, 'nv20', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv21')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Phạm Thanh Hải', '2000-12-09', N'Nam', '0905000021', N'31 Điện Biên Phủ, TP Huế', '046200000021', '2024-08-01', 6, 'nv21', @DefaultHash, N'Đang làm việc');

IF NOT EXISTS (SELECT 1 FROM dbo.NHANVIEN WHERE TenDangNhap = 'nv22')
    INSERT INTO dbo.NHANVIEN (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
    VALUES (N'Lý Gia Huy', '2001-01-25', N'Nam', '0905000022', N'32 Trần Hưng Đạo, TP Huế', '046201000022', '2024-09-01', 6, 'nv22', @DefaultHash, N'Đang làm việc');
GO
