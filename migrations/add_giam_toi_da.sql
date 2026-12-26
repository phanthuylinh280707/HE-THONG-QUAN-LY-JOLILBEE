-- Migration an toàn: Bổ sung cột GiamToiDa (trần giảm giá tối đa) cho KHUYENMAI
-- và cập nhật sp_LapHoaDon (KHÔNG xóa hay làm mất dữ liệu hiện có).

IF COL_LENGTH('dbo.KHUYENMAI', 'GiamToiDa') IS NULL
BEGIN
    ALTER TABLE dbo.KHUYENMAI ADD GiamToiDa DECIMAL(12,0) NULL;
    ALTER TABLE dbo.KHUYENMAI ADD CONSTRAINT CK_KHUYENMAI_GiamToiDa CHECK (GiamToiDa IS NULL OR GiamToiDa >= 0);
END;
GO

-- Cập nhật mẫu KM1: Giảm 15% cho hóa đơn từ 100.000đ (tối đa 50.000đ) nếu chưa đặt trần
UPDATE dbo.KHUYENMAI
SET GiamToiDa = 50000,
    TenKM = CASE WHEN TenKM NOT LIKE N'%tối đa%' THEN TenKM + N' (tối đa 50.000đ)' ELSE TenKM END
WHERE MaKM = 1 AND DonViUuDai = N'%' AND GiamToiDa IS NULL;
GO

CREATE OR ALTER PROCEDURE dbo.sp_LapHoaDon
    @MaDonHang     INT,
    @MaNhanVienLap INT,
    @MaKM          INT = NULL,
    @PhuongThuc    NVARCHAR(30),
    @MaThamChieu   VARCHAR(50) = NULL,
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

    -- Ưu đãi theo hạng thành viên (nếu khách có thẻ đang hoạt động)
    SELECT @TyLe = h.TyLeUuDai
    FROM DONHANG dh
    JOIN THETHANHVIEN t   ON t.MaKhachHang = dh.MaKhachHang AND t.TrangThai = N'Đang hoạt động'
    JOIN HANGTHANHVIEN h  ON h.MaHang = t.MaHang
    WHERE dh.MaDonHang = @MaDonHang;

    SET @Giam = @GiamKM + ROUND((@Tong - @GiamKM) * @TyLe / 100, 0);
    SET @Phi  = ISNULL((SELECT PhiGiaoHang FROM GIAOHANG WHERE MaDonHang = @MaDonHang), 0);

    BEGIN TRY
        BEGIN TRANSACTION;
        INSERT INTO HOADON (MaDonHang, MaNhanVienLap, MaKM, TongTienHang, TienGiamGia, PhiGiaoHang)
        VALUES (@MaDonHang, @MaNhanVienLap, @MaKM, @Tong, @Giam, @Phi);
        SET @MaHoaDon = SCOPE_IDENTITY();

        INSERT INTO THANHTOAN (MaHoaDon, PhuongThuc, SoTien, MaThamChieu, TrangThai)
        VALUES (@MaHoaDon, @PhuongThuc, @Tong - @Giam + @Phi, @MaThamChieu,
                CASE WHEN @PhuongThuc = N'Qua nền tảng đối tác' THEN N'Chờ đối soát' ELSE N'Thành công' END);
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO
