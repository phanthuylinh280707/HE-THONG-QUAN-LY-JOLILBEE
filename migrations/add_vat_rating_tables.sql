-- Migration an toàn: Bổ sung thuế VAT (HOADON), đánh giá theo thang sao (PHANHOI.SoSao)
-- và sơ đồ quản lý bàn tại quán (BAN_AN) trên JollibeeDB (KHÔNG mất dữ liệu hiện có).

-- 1. Bổ sung cột thuế VAT vào HOADON
IF COL_LENGTH('dbo.HOADON', 'ThueVATPhanTram') IS NULL
BEGIN
    ALTER TABLE dbo.HOADON
        ADD ThueVATPhanTram DECIMAL(5,2) NOT NULL
        CONSTRAINT DF_HOADON_ThueVATPhanTram DEFAULT 8
        CONSTRAINT CK_HOADON_ThueVATPhanTram CHECK (ThueVATPhanTram >= 0 AND ThueVATPhanTram <= 100);
END;
GO

IF COL_LENGTH('dbo.HOADON', 'TienThueVAT') IS NULL
BEGIN
    ALTER TABLE dbo.HOADON
        ADD TienThueVAT DECIMAL(14,0) NOT NULL
        CONSTRAINT DF_HOADON_TienThueVAT DEFAULT 0
        CONSTRAINT CK_HOADON_TienThueVAT CHECK (TienThueVAT >= 0);
END;
GO

-- 2. Cập nhật sp_LapHoaDon tính thuế VAT (mặc định 8% theo ngành F&B Việt Nam)
CREATE OR ALTER PROCEDURE dbo.sp_LapHoaDon
    @MaDonHang     INT,
    @MaNhanVienLap INT,
    @MaKM          INT = NULL,
    @PhuongThuc    NVARCHAR(30),
    @MaThamChieu   VARCHAR(50) = NULL,
    @ThueSuatVAT   DECIMAL(5,2) = 8,
    @MaHoaDon      INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM DONHANG WHERE MaDonHang = @MaDonHang AND TrangThaiDon <> N'Đã hủy')
        THROW 50020, N'Đơn hàng không tồn tại hoặc đã bị hủy.', 1;
    IF EXISTS (SELECT 1 FROM HOADON WHERE MaDonHang = @MaDonHang)
        THROW 50021, N'Đơn hàng này đã được lập hóa đơn.', 1;

    DECLARE @Tong DECIMAL(14,0) = (SELECT SUM(SoLuong * DonGiaBan) FROM CT_DONHANG WHERE MaDonHang = @MaDonHang);
    DECLARE @GiamKM DECIMAL(14,0) = 0, @TyLe DECIMAL(5,2) = 0, @Phi DECIMAL(12,0) = 0, @Giam DECIMAL(14,0);
    DECLARE @VatPct DECIMAL(5,2) = CASE WHEN @ThueSuatVAT IS NULL OR @ThueSuatVAT < 0 THEN 8 ELSE @ThueSuatVAT END;

    IF @MaKM IS NOT NULL
    BEGIN
        SET @GiamKM = NULL;
        SELECT @GiamKM = CASE km.DonViUuDai
                            WHEN N'%' THEN
                                CASE WHEN km.GiamToiDa IS NOT NULL AND ROUND(@Tong * km.MucUuDai / 100, 0) > km.GiamToiDa
                                     THEN km.GiamToiDa
                                     ELSE ROUND(@Tong * km.MucUuDai / 100, 0)
                                END
                            WHEN N'VNĐ' THEN km.MucUuDai
                            ELSE 0
                         END
        FROM KHUYENMAI km
        WHERE km.MaKM = @MaKM AND km.LoaiKM = N'Giảm giá hóa đơn'
          AND CAST(GETDATE() AS DATE) BETWEEN km.NgayBatDau AND km.NgayKetThuc
          AND ISNULL(km.GiaTriDonToiThieu, 0) <= @Tong;
        IF @GiamKM IS NULL THROW 50022, N'Khuyến mãi không hợp lệ hoặc hóa đơn chưa đủ điều kiện áp dụng.', 1;
    END;

    SELECT @TyLe = h.TyLeUuDai
    FROM DONHANG dh
    JOIN THETHANHVIEN t   ON t.MaKhachHang = dh.MaKhachHang AND t.TrangThai = N'Đang hoạt động'
    JOIN HANGTHANHVIEN h  ON h.MaHang = t.MaHang
    WHERE dh.MaDonHang = @MaDonHang;

    SET @Giam = @GiamKM + ROUND((@Tong - @GiamKM) * @TyLe / 100, 0);
    IF @Giam > @Tong SET @Giam = @Tong;
    SET @Phi = ISNULL((SELECT PhiGiaoHang FROM GIAOHANG WHERE MaDonHang = @MaDonHang), 0);

    DECLARE @TruocThue DECIMAL(14,0) = @Tong - @Giam;
    DECLARE @TienVAT   DECIMAL(14,0) = ROUND(@TruocThue * @VatPct / 100, 0);
    DECLARE @TongThu   DECIMAL(14,0) = @TruocThue + @TienVAT + @Phi;
    IF @TongThu <= 0 SET @TongThu = 1000;

    BEGIN TRY
        BEGIN TRANSACTION;
        INSERT INTO HOADON (MaDonHang, MaNhanVienLap, MaKM, TongTienHang, TienGiamGia, PhiGiaoHang, ThueVATPhanTram, TienThueVAT)
        VALUES (@MaDonHang, @MaNhanVienLap, @MaKM, @Tong, @Giam, @Phi, @VatPct, @TienVAT);
        SET @MaHoaDon = SCOPE_IDENTITY();

        INSERT INTO THANHTOAN (MaHoaDon, PhuongThuc, SoTien, MaThamChieu, TrangThai)
        VALUES (@MaHoaDon, @PhuongThuc, @TongThu, @MaThamChieu,
                CASE WHEN @PhuongThuc = N'Qua nền tảng đối tác' THEN N'Chờ đối soát' ELSE N'Thành công' END);
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO

-- 3. Bổ sung cột SoSao (1..5 sao) vào PHANHOI
IF COL_LENGTH('dbo.PHANHOI', 'SoSao') IS NULL
BEGIN
    ALTER TABLE dbo.PHANHOI
        ADD SoSao TINYINT NULL
        CONSTRAINT CK_PHANHOI_SoSao CHECK (SoSao IS NULL OR SoSao BETWEEN 1 AND 5);
END;
GO

UPDATE dbo.PHANHOI
SET SoSao = CASE
    WHEN LoaiPhanHoi = N'Đánh giá' THEN 5
    WHEN LoaiPhanHoi = N'Góp ý' THEN 4
    WHEN LoaiPhanHoi = N'Khiếu nại' THEN 2
    ELSE 4
END
WHERE SoSao IS NULL;
GO

-- 4. Bảng BAN_AN quản lý sơ đồ bàn trực quan tại cơ sở 156 Nguyễn Huệ, Huế
IF OBJECT_ID('dbo.BAN_AN', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.BAN_AN (
        SoBan           INT NOT NULL,
        TenBan          NVARCHAR(30) NOT NULL,
        KhuVuc          NVARCHAR(60) NOT NULL,
        SoChoNgoi       INT NOT NULL DEFAULT 4,
        TrangThai       NVARCHAR(25) NOT NULL DEFAULT N'Trống',
        MaDonHangHienTai INT NULL,
        GhiChu          NVARCHAR(200) NULL,
        CapNhatBoi      INT NULL,
        CapNhatLuc      DATETIME NOT NULL DEFAULT GETDATE(),
        CONSTRAINT PK_BAN_AN PRIMARY KEY (SoBan),
        CONSTRAINT FK_BAN_AN_DonHang FOREIGN KEY (MaDonHangHienTai) REFERENCES dbo.DONHANG(MaDonHang),
        CONSTRAINT FK_BAN_AN_NhanVien FOREIGN KEY (CapNhatBoi) REFERENCES dbo.NHANVIEN(MaNhanVien),
        CONSTRAINT CK_BAN_AN_SoChoNgoi CHECK (SoChoNgoi > 0),
        CONSTRAINT CK_BAN_AN_TrangThai CHECK (TrangThai IN (N'Trống', N'Đang phục vụ', N'Chờ dọn', N'Đã giữ chỗ'))
    );
END;
GO

IF NOT EXISTS (SELECT 1 FROM dbo.BAN_AN)
BEGIN
    INSERT INTO dbo.BAN_AN (SoBan, TenBan, KhuVuc, SoChoNgoi, TrangThai) VALUES
        (1,  N'Bàn 01', N'Tầng 1 — Khu gần quầy', 2, N'Trống'),
        (2,  N'Bàn 02', N'Tầng 1 — Khu gần quầy', 2, N'Trống'),
        (3,  N'Bàn 03', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (4,  N'Bàn 04', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (5,  N'Bàn 05', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (6,  N'Bàn 06', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (7,  N'Bàn 07', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (8,  N'Bàn 08', N'Tầng 1 — Khu gần quầy', 4, N'Trống'),
        (9,  N'Bàn 09', N'Tầng 1 — Khu cửa sổ',   2, N'Trống'),
        (10, N'Bàn 10', N'Tầng 1 — Khu cửa sổ',   2, N'Trống'),
        (11, N'Bàn 11', N'Tầng 1 — Khu cửa sổ',   4, N'Trống'),
        (12, N'Bàn 12', N'Tầng 1 — Khu cửa sổ',   4, N'Trống'),
        (13, N'Bàn 13', N'Tầng 1 — Khu cửa sổ',   4, N'Trống'),
        (14, N'Bàn 14', N'Tầng 1 — Khu cửa sổ',   4, N'Trống'),
        (15, N'Bàn 15', N'Tầng 2 — Khu gia đình & nhóm', 6, N'Trống'),
        (16, N'Bàn 16', N'Tầng 2 — Khu gia đình & nhóm', 6, N'Trống'),
        (17, N'Bàn 17', N'Tầng 2 — Khu gia đình & nhóm', 6, N'Trống'),
        (18, N'Bàn 18', N'Tầng 2 — Khu gia đình & nhóm', 8, N'Trống'),
        (19, N'Bàn 19', N'Tầng 2 — Khu gia đình & nhóm', 8, N'Trống'),
        (20, N'Bàn 20', N'Tầng 2 — Khu gia đình & nhóm', 8, N'Trống');
END;
GO
