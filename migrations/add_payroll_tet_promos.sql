-- Migration an toàn:
-- 1. Thêm mức lương theo ca (CHUCVU.LuongTheoCa) và hệ số công (PHANCONG_CA.HeSoLuong: x1 thường, x2 tăng ca, x3 ngày lễ/Tết)
-- 2. Thêm mã khuyến mãi dễ nhớ (KHUYENMAI.MaCode), tự khóa mã hết hạn và bổ sung bộ Khuyến mãi Tết 2027.

-- 1. Lương cơ bản theo ca cho từng chức vụ
IF COL_LENGTH('dbo.CHUCVU', 'LuongTheoCa') IS NULL
BEGIN
    ALTER TABLE dbo.CHUCVU
        ADD LuongTheoCa DECIMAL(12,0) NOT NULL
        CONSTRAINT DF_CHUCVU_LuongTheoCa DEFAULT 220000
        CONSTRAINT CK_CHUCVU_LuongTheoCa CHECK (LuongTheoCa >= 0);
END;
GO

UPDATE dbo.CHUCVU SET LuongTheoCa = CASE TenChucVu
    WHEN N'Quản lý' THEN 400000
    WHEN N'Thu ngân' THEN 250000
    WHEN N'Phục vụ' THEN 220000
    WHEN N'Nhân viên bếp' THEN 260000
    WHEN N'Nhân viên kho' THEN 250000
    WHEN N'Nhân viên giao hàng' THEN 240000
    WHEN N'Bảo vệ' THEN 200000
    ELSE 220000
END;
GO

-- 2. Hệ số lương ca (x1 thường, x2 tăng ca, x3 ngày lễ/Tết) trên PHANCONG_CA
IF COL_LENGTH('dbo.PHANCONG_CA', 'HeSoLuong') IS NULL
BEGIN
    ALTER TABLE dbo.PHANCONG_CA
        ADD HeSoLuong DECIMAL(4,2) NOT NULL
        CONSTRAINT DF_PHANCONG_CA_HeSoLuong DEFAULT 1.0
        CONSTRAINT CK_PHANCONG_CA_HeSoLuong CHECK (HeSoLuong IN (1.0, 2.0, 3.0));
END;
GO

IF COL_LENGTH('dbo.PHANCONG_CA', 'LoaiCong') IS NULL
BEGIN
    ALTER TABLE dbo.PHANCONG_CA
        ADD LoaiCong NVARCHAR(30) NOT NULL
        CONSTRAINT DF_PHANCONG_CA_LoaiCong DEFAULT N'Ca thường'
        CONSTRAINT CK_PHANCONG_CA_LoaiCong CHECK (LoaiCong IN (N'Ca thường', N'Tăng ca (x2)', N'Ngày lễ / Tết (x3)'));
END;
GO

-- Tự đánh dấu ngày lễ Tết Dương lịch (01/01) = x3 lương
UPDATE dbo.PHANCONG_CA
SET HeSoLuong = 3.0, LoaiCong = N'Ngày lễ / Tết (x3)'
WHERE MONTH(NgayLam) = 1 AND DAY(NgayLam) = 1 AND HeSoLuong = 1.0;
GO

-- 3. Mã khuyến mãi dễ nhớ (MaCode), tự động khóa mã hết hạn & thêm Khuyến mãi Tết 2027
IF COL_LENGTH('dbo.KHUYENMAI', 'MaCode') IS NULL
BEGIN
    ALTER TABLE dbo.KHUYENMAI
        ADD MaCode VARCHAR(30) NULL;
END;
GO

-- Tự động khóa các mã đã hết hạn sử dụng
UPDATE dbo.KHUYENMAI
SET TrangThai = N'Đã kết thúc'
WHERE NgayKetThuc < CAST(GETDATE() AS DATE)
  AND TrangThai <> N'Đã kết thúc';
GO

-- Bổ sung 4 chương trình Khuyến mãi Tết 2027 đang diễn ra (01/01/2027 -> 28/02/2027)
DECLARE @AdminId INT = (SELECT TOP 1 MaNhanVien FROM dbo.NHANVIEN ORDER BY MaNhanVien ASC);

IF NOT EXISTS (SELECT 1 FROM dbo.KHUYENMAI WHERE MaCode = 'TET2027')
    INSERT INTO dbo.KHUYENMAI (MaCode, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa, NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
    VALUES ('TET2027', N'Lì Xì Khai Xuân 2027 — Giảm 20% đơn từ 150.000đ (tối đa 60.000đ)', N'Giảm giá hóa đơn', 20, N'%', 150000, 60000, '2027-01-01', '2027-02-28', @AdminId, N'Đang diễn ra');

IF NOT EXISTS (SELECT 1 FROM dbo.KHUYENMAI WHERE MaCode = 'LIXI30K')
    INSERT INTO dbo.KHUYENMAI (MaCode, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa, NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
    VALUES ('LIXI30K', N'Lì Xì Tiền Mặt Tết — Giảm ngay 30.000đ cho đơn từ 180.000đ', N'Giảm giá hóa đơn', 30000, N'VNĐ', 180000, NULL, '2027-01-01', '2027-02-28', @AdminId, N'Đang diễn ra');

IF NOT EXISTS (SELECT 1 FROM dbo.KHUYENMAI WHERE MaCode = 'SUMVAY15')
    INSERT INTO dbo.KHUYENMAI (MaCode, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa, NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
    VALUES ('SUMVAY15', N'Tiệc Tết Sum Vầy — Giảm 15% đơn từ 100.000đ (tối đa 50.000đ)', N'Giảm giá hóa đơn', 15, N'%', 100000, 50000, '2027-01-01', '2027-02-28', @AdminId, N'Đang diễn ra');

IF NOT EXISTS (SELECT 1 FROM dbo.KHUYENMAI WHERE MaCode = 'LOCXUAN50K')
    INSERT INTO dbo.KHUYENMAI (MaCode, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa, NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
    VALUES ('LOCXUAN50K', N'Đại Tiệc Lộc Xuân — Giảm ngay 50.000đ cho đơn từ 300.000đ', N'Giảm giá hóa đơn', 50000, N'VNĐ', 300000, NULL, '2027-01-01', '2027-02-28', @AdminId, N'Đang diễn ra');
GO
