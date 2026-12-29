-- Migration an toàn: Nâng cấp tự động hóa CSDL JollibeeDB
-- 1) trg_THANHTOAN_TichDiem: bổ sung xét & hạ hạng định kỳ theo NgayXetHangTiepTheo (và khấu trừ điểm hết hạn).
-- 2) sp_XetHangThanhVienDinhKy: thủ tục xét hạng định kỳ hàng loạt cho toàn bộ thẻ đến kỳ.
-- 3) sp_XuatKhoTheoDinhMucFEFO: lập phiếu xuất kho tự động theo định mức CONGTHUC và nguyên tắc FEFO (hết hạn trước - xuất trước).
-- KHÔNG xóa hoặc làm mất dữ liệu hiện có.

CREATE OR ALTER PROCEDURE dbo.sp_XetHangThanhVienDinhKy
    @NgayXet DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Ngay DATE = COALESCE(@NgayXet, CAST(GETDATE() AS DATE));

    BEGIN TRAN;
    DECLARE @KetQua TABLE (
        MaThe     INT PRIMARY KEY,
        MaHangCu  INT NOT NULL,
        MaHangMoi INT NULL
    );

    INSERT INTO @KetQua (MaThe, MaHangCu)
    SELECT MaThe, MaHang
    FROM THETHANHVIEN
    WHERE TrangThai = N'Đang hoạt động'
      AND NgayXetHangTiepTheo IS NOT NULL
      AND NgayXetHangTiepTheo <= @Ngay;

    IF EXISTS (SELECT 1 FROM @KetQua)
    BEGIN
        DECLARE @DiemHetHan TABLE (MaThe INT PRIMARY KEY, SoDiemTru INT NOT NULL);
        INSERT INTO @DiemHetHan (MaThe, SoDiemTru)
        SELECT t.MaThe,
               CASE WHEN exp.TongHetHan > t.DiemTichLuy THEN t.DiemTichLuy ELSE exp.TongHetHan END
        FROM THETHANHVIEN t
        JOIN @KetQua k ON k.MaThe = t.MaThe
        CROSS APPLY (
            SELECT ISNULL(SUM(CASE WHEN l.SoDiem > 0 AND l.NgayHetHan IS NOT NULL AND l.NgayHetHan < @Ngay THEN l.SoDiem ELSE 0 END), 0)
                 - ISNULL(SUM(CASE WHEN l.LyDo = N'Hết hạn' AND l.SoDiem < 0 THEN ABS(l.SoDiem) ELSE 0 END), 0) AS TongHetHan
            FROM LICHSU_DIEM l
            WHERE l.MaThe = t.MaThe
        ) exp
        WHERE exp.TongHetHan > 0 AND t.DiemTichLuy > 0;

        IF EXISTS (SELECT 1 FROM @DiemHetHan WHERE SoDiemTru > 0)
        BEGIN
            INSERT INTO LICHSU_DIEM (MaThe, MaHoaDon, SoDiem, LyDo, ThoiGian, NgayHetHan)
            SELECT MaThe, NULL, -SoDiemTru, N'Hết hạn', GETDATE(), NULL
            FROM @DiemHetHan
            WHERE SoDiemTru > 0;

            UPDATE t
            SET t.DiemTichLuy = t.DiemTichLuy - d.SoDiemTru
            FROM THETHANHVIEN t
            JOIN @DiemHetHan d ON d.MaThe = t.MaThe
            WHERE d.SoDiemTru > 0;
        END;

        UPDATE t
        SET t.MaHang = b.MaHang,
            t.NgayXetHangTiepTheo = DATEADD(YEAR, 1, @Ngay)
        FROM THETHANHVIEN t
        JOIN @KetQua k ON k.MaThe = t.MaThe
        CROSS APPLY (
            SELECT TOP 1 h.MaHang
            FROM HANGTHANHVIEN h
            WHERE h.DiemToiThieu <= t.DiemTichLuy
            ORDER BY h.DiemToiThieu DESC
        ) b;

        UPDATE k
        SET k.MaHangMoi = t.MaHang
        FROM @KetQua k
        JOIN THETHANHVIEN t ON t.MaThe = k.MaThe;
    END;

    COMMIT TRAN;

    SELECT
        COUNT(*) AS SoTheDaXet,
        ISNULL(SUM(CASE WHEN hMoi.DiemToiThieu < hCu.DiemToiThieu THEN 1 ELSE 0 END), 0) AS SoTheHaHang,
        ISNULL(SUM(CASE WHEN hMoi.DiemToiThieu > hCu.DiemToiThieu THEN 1 ELSE 0 END), 0) AS SoTheNangHang,
        ISNULL(SUM(CASE WHEN hMoi.DiemToiThieu = hCu.DiemToiThieu THEN 1 ELSE 0 END), 0) AS SoTheGiuNguyen
    FROM @KetQua k
    LEFT JOIN HANGTHANHVIEN hCu  ON hCu.MaHang = k.MaHangCu
    LEFT JOIN HANGTHANHVIEN hMoi ON hMoi.MaHang = k.MaHangMoi;
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_XuatKhoTheoDinhMucFEFO
    @MaDonHang     INT           = NULL,
    @MaSP          INT           = NULL,
    @SoLuongSP     INT           = 1,
    @MaNhanVienKho INT,
    @NguoiNhan     NVARCHAR(100) = NULL,
    @LyDoXuat      NVARCHAR(100) = NULL,
    @MaPhieuXuat   INT           OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF (@MaDonHang IS NULL AND @MaSP IS NULL) OR (@MaDonHang IS NOT NULL AND @MaSP IS NOT NULL)
        THROW 50053, N'Vui lòng chọn xuất theo một đơn hàng hoặc một sản phẩm cụ thể.', 1;

    IF @MaSP IS NOT NULL AND (@SoLuongSP IS NULL OR @SoLuongSP <= 0)
        THROW 50053, N'Số lượng sản phẩm cần xuất phải lớn hơn 0.', 1;

    DECLARE @Ngay DATE = CAST(GETDATE() AS DATE);
    DECLARE @NhuCau TABLE (
        MaNL    INT PRIMARY KEY,
        TenNL   NVARCHAR(100) NOT NULL,
        CanXuat DECIMAL(12,2) NOT NULL
    );

    IF @MaDonHang IS NOT NULL
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM DONHANG WHERE MaDonHang = @MaDonHang AND TrangThaiDon <> N'Đã hủy')
            THROW 50020, N'Đơn hàng không tồn tại hoặc đã hủy.', 1;

        INSERT INTO @NhuCau (MaNL, TenNL, CanXuat)
        SELECT nl.MaNL, nl.TenNL, ROUND(SUM(src.LuongCan), 2) AS CanXuat
        FROM (
            SELECT c.MaNL, CAST(ct.SoLuong * c.DinhMuc AS DECIMAL(18,4)) AS LuongCan
            FROM CT_DONHANG ct
            JOIN CONGTHUC c ON c.MaSP = ct.MaSP
            WHERE ct.MaDonHang = @MaDonHang AND ct.MaSP IS NOT NULL
            UNION ALL
            SELECT c.MaNL, CAST(ct.SoLuong * cb.SoLuong * c.DinhMuc AS DECIMAL(18,4)) AS LuongCan
            FROM CT_DONHANG ct
            JOIN CT_COMBO cb ON cb.MaCombo = ct.MaCombo
            JOIN CONGTHUC c  ON c.MaSP = cb.MaSP
            WHERE ct.MaDonHang = @MaDonHang AND ct.MaCombo IS NOT NULL
        ) src
        JOIN NGUYENLIEU nl ON nl.MaNL = src.MaNL
        GROUP BY nl.MaNL, nl.TenNL
        HAVING ROUND(SUM(src.LuongCan), 2) > 0;

        IF @LyDoXuat IS NULL OR LTRIM(RTRIM(@LyDoXuat)) = N''
            SET @LyDoXuat = CONCAT(N'Xuất theo định mức FEFO (Đơn #', @MaDonHang, N')');
    END
    ELSE
    BEGIN
        DECLARE @TenSP NVARCHAR(100);
        SELECT @TenSP = TenSP FROM SANPHAM WHERE MaSP = @MaSP;
        IF @TenSP IS NULL
            THROW 50053, N'Không tìm thấy sản phẩm cần xuất theo định mức.', 1;

        INSERT INTO @NhuCau (MaNL, TenNL, CanXuat)
        SELECT nl.MaNL, nl.TenNL, ROUND(c.DinhMuc * @SoLuongSP, 2) AS CanXuat
        FROM CONGTHUC c
        JOIN NGUYENLIEU nl ON nl.MaNL = c.MaNL
        WHERE c.MaSP = @MaSP
          AND ROUND(c.DinhMuc * @SoLuongSP, 2) > 0;

        IF @LyDoXuat IS NULL OR LTRIM(RTRIM(@LyDoXuat)) = N''
            SET @LyDoXuat = LEFT(CONCAT(N'Xuất định mức FEFO: ', @TenSP, N' x', @SoLuongSP), 100);
    END;

    IF NOT EXISTS (SELECT 1 FROM @NhuCau)
        THROW 50054, N'Chưa khai báo công thức định mức nguyên liệu cho sản phẩm/đơn hàng này.', 1;

    DECLARE @ThieuMsg NVARCHAR(400);
    SELECT TOP 1 @ThieuMsg = CONCAT(
        N'Không đủ tồn kho còn hạn cho nguyên liệu ', nc.TenNL,
        N' (cần ', FORMAT(nc.CanXuat, '0.##'), N', khả dụng ', FORMAT(ISNULL(tk.TongConLai, 0), '0.##'), N').'
    )
    FROM @NhuCau nc
    OUTER APPLY (
        SELECT SUM(v.ConLai) AS TongConLai
        FROM vw_TonKhoTheoLo v
        WHERE v.MaNL = nc.MaNL
          AND v.ConLai > 0
          AND v.HanSuDung >= @Ngay
    ) tk
    WHERE ISNULL(tk.TongConLai, 0) < nc.CanXuat;

    IF @ThieuMsg IS NOT NULL
        THROW 50052, @ThieuMsg, 1;

    BEGIN TRAN;
    INSERT INTO PHIEUXUATKHO (LyDoXuat, MaNhanVienKho, NguoiNhan, TrangThai)
    VALUES (@LyDoXuat, @MaNhanVienKho, @NguoiNhan, N'Phiếu tạm');
    SET @MaPhieuXuat = SCOPE_IDENTITY();

    ;WITH LoKhaDung AS (
        SELECT v.MaLo, v.MaNL, v.HanSuDung, v.ConLai, nc.CanXuat,
               SUM(v.ConLai) OVER (
                   PARTITION BY v.MaNL
                   ORDER BY v.HanSuDung ASC, v.MaLo ASC
                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
               ) AS CumAfter
        FROM vw_TonKhoTheoLo v
        JOIN @NhuCau nc ON nc.MaNL = v.MaNL
        WHERE v.ConLai > 0
          AND v.HanSuDung >= @Ngay
    ),
    PhanBoFEFO AS (
        SELECT MaLo,
               CASE
                   WHEN CumAfter <= CanXuat THEN ConLai
                   ELSE ROUND(CanXuat - (CumAfter - ConLai), 2)
               END AS SoLuongXuat
        FROM LoKhaDung
        WHERE (CumAfter - ConLai) < CanXuat
    )
    INSERT INTO CT_PHIEUXUATKHO (MaPhieuXuat, MaLo, SoLuongXuat)
    SELECT @MaPhieuXuat, MaLo, SoLuongXuat
    FROM PhanBoFEFO
    WHERE SoLuongXuat > 0;

    COMMIT TRAN;
END;
GO

CREATE OR ALTER TRIGGER trg_THANHTOAN_TichDiem
ON THANHTOAN
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Moi TABLE (MaThe INT, SoDiem INT);

    -- Cộng điểm (1.000đ = 1 điểm) khi thanh toán chuyển sang "Thành công", mỗi hóa đơn chỉ cộng một lần
    INSERT INTO LICHSU_DIEM (MaThe, MaHoaDon, SoDiem, LyDo, ThoiGian, NgayHetHan)
    OUTPUT inserted.MaThe, inserted.SoDiem INTO @Moi
    SELECT t.MaThe, i.MaHoaDon, CAST(FLOOR(i.SoTien / 1000) AS INT), N'Tích điểm',
           GETDATE(), DATEADD(YEAR, 2, CAST(GETDATE() AS DATE))
    FROM inserted i
    LEFT JOIN deleted d  ON d.MaThanhToan = i.MaThanhToan
    JOIN HOADON hd       ON hd.MaHoaDon = i.MaHoaDon
    JOIN DONHANG dh      ON dh.MaDonHang = hd.MaDonHang
    JOIN THETHANHVIEN t  ON t.MaKhachHang = dh.MaKhachHang AND t.TrangThai = N'Đang hoạt động'
    WHERE i.TrangThai = N'Thành công'
      AND (d.MaThanhToan IS NULL OR d.TrangThai <> N'Thành công')
      AND FLOOR(i.SoTien / 1000) > 0
      AND NOT EXISTS (SELECT 1 FROM LICHSU_DIEM l WHERE l.MaHoaDon = i.MaHoaDon AND l.LyDo = N'Tích điểm');

    -- Cập nhật tổng điểm của thẻ
    UPDATE t SET DiemTichLuy = t.DiemTichLuy + m.Diem
    FROM THETHANHVIEN t
    JOIN (SELECT MaThe, SUM(SoDiem) AS Diem FROM @Moi GROUP BY MaThe) m ON m.MaThe = t.MaThe;

    -- Nâng hạng tức thì cho thẻ chưa đến kỳ xét hạng định kỳ
    DECLARE @HomNay DATE = CAST(GETDATE() AS DATE);
    UPDATE t SET MaHang = b.MaHang
    FROM THETHANHVIEN t
    JOIN (SELECT DISTINCT MaThe FROM @Moi) m ON m.MaThe = t.MaThe
    JOIN HANGTHANHVIEN hc ON hc.MaHang = t.MaHang
    CROSS APPLY (SELECT TOP 1 h.MaHang, h.DiemToiThieu FROM HANGTHANHVIEN h
                 WHERE h.DiemToiThieu <= t.DiemTichLuy ORDER BY h.DiemToiThieu DESC) b
    WHERE (t.NgayXetHangTiepTheo IS NULL OR t.NgayXetHangTiepTheo > @HomNay)
      AND b.DiemToiThieu > hc.DiemToiThieu;

    -- Xét hạng & hạ hạng định kỳ theo NgayXetHangTiepTheo cho các thẻ liên quan đã đến kỳ
    DECLARE @TheDenKy TABLE (MaThe INT PRIMARY KEY);
    INSERT INTO @TheDenKy (MaThe)
    SELECT DISTINCT t.MaThe
    FROM inserted i
    JOIN HOADON hd      ON hd.MaHoaDon = i.MaHoaDon
    JOIN DONHANG dh     ON dh.MaDonHang = hd.MaDonHang
    JOIN THETHANHVIEN t ON t.MaKhachHang = dh.MaKhachHang
    WHERE t.TrangThai = N'Đang hoạt động'
      AND t.NgayXetHangTiepTheo IS NOT NULL
      AND t.NgayXetHangTiepTheo <= @HomNay;

    IF EXISTS (SELECT 1 FROM @TheDenKy)
    BEGIN
        DECLARE @DiemHetHan TABLE (MaThe INT PRIMARY KEY, SoDiemTru INT NOT NULL);
        INSERT INTO @DiemHetHan (MaThe, SoDiemTru)
        SELECT t.MaThe,
               CASE WHEN exp.TongHetHan > t.DiemTichLuy THEN t.DiemTichLuy ELSE exp.TongHetHan END
        FROM THETHANHVIEN t
        JOIN @TheDenKy k ON k.MaThe = t.MaThe
        CROSS APPLY (
            SELECT ISNULL(SUM(CASE WHEN l.SoDiem > 0 AND l.NgayHetHan IS NOT NULL AND l.NgayHetHan < @HomNay THEN l.SoDiem ELSE 0 END), 0)
                 - ISNULL(SUM(CASE WHEN l.LyDo = N'Hết hạn' AND l.SoDiem < 0 THEN ABS(l.SoDiem) ELSE 0 END), 0) AS TongHetHan
            FROM LICHSU_DIEM l
            WHERE l.MaThe = t.MaThe
        ) exp
        WHERE exp.TongHetHan > 0 AND t.DiemTichLuy > 0;

        IF EXISTS (SELECT 1 FROM @DiemHetHan WHERE SoDiemTru > 0)
        BEGIN
            INSERT INTO LICHSU_DIEM (MaThe, MaHoaDon, SoDiem, LyDo, ThoiGian, NgayHetHan)
            SELECT MaThe, NULL, -SoDiemTru, N'Hết hạn', GETDATE(), NULL
            FROM @DiemHetHan
            WHERE SoDiemTru > 0;

            UPDATE t
            SET t.DiemTichLuy = t.DiemTichLuy - d.SoDiemTru
            FROM THETHANHVIEN t
            JOIN @DiemHetHan d ON d.MaThe = t.MaThe
            WHERE d.SoDiemTru > 0;
        END;

        UPDATE t
        SET t.MaHang = b.MaHang,
            t.NgayXetHangTiepTheo = DATEADD(YEAR, 1, @HomNay)
        FROM THETHANHVIEN t
        JOIN @TheDenKy k ON k.MaThe = t.MaThe
        CROSS APPLY (SELECT TOP 1 h.MaHang FROM HANGTHANHVIEN h
                     WHERE h.DiemToiThieu <= t.DiemTichLuy ORDER BY h.DiemToiThieu DESC) b;
    END;
END;
GO

IF DATABASE_PRINCIPAL_ID('rl_QuanLy') IS NOT NULL
BEGIN
    GRANT EXECUTE ON dbo.sp_XetHangThanhVienDinhKy TO rl_QuanLy;
    GRANT EXECUTE ON dbo.sp_XuatKhoTheoDinhMucFEFO TO rl_QuanLy;
END;
IF DATABASE_PRINCIPAL_ID('rl_Kho') IS NOT NULL
BEGIN
    GRANT EXECUTE ON dbo.sp_XuatKhoTheoDinhMucFEFO TO rl_Kho;
END;
GO
