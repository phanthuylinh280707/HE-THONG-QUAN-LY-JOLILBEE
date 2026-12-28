-- Migration an toàn: Thêm bảng YEUCAU_BOSUNG_NL phục vụ chu trình phối hợp
-- Bếp báo thiếu/hết nguyên liệu -> Kho kiểm tra tồn & xuất kho FEFO (hoặc lập phiếu nhập NCC) -> Bếp xác nhận nhận đủ.
-- Không xóa hay làm mất dữ liệu hiện có.

IF OBJECT_ID('dbo.YEUCAU_BOSUNG_NL', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.YEUCAU_BOSUNG_NL (
        MaYeuCau         INT IDENTITY(1,1) NOT NULL,
        MaNL             INT NOT NULL,
        MaSP             INT NULL,
        SoLuongYeuCau    DECIMAL(12,2) NOT NULL,
        MucDoUuTien      NVARCHAR(20) NOT NULL DEFAULT N'Khẩn cấp',
        TrangThai        NVARCHAR(30) NOT NULL DEFAULT N'Chờ kho xử lý',
        MaNhanVienBep    INT NOT NULL,
        MaNhanVienKho    INT NULL,
        MaPhieuXuat      INT NULL,
        LyDo             NVARCHAR(255) NULL,
        PhanHoiKho       NVARCHAR(255) NULL,
        ThoiGianYeuCau   DATETIME NOT NULL DEFAULT GETDATE(),
        ThoiGianXuLy     DATETIME NULL,
        ThoiGianHoanTat  DATETIME NULL,
        CONSTRAINT PK_YEUCAU_BOSUNG_NL PRIMARY KEY (MaYeuCau),
        CONSTRAINT FK_YEUCAU_BOSUNG_NL_MaNL FOREIGN KEY (MaNL) REFERENCES dbo.NGUYENLIEU(MaNL),
        CONSTRAINT FK_YEUCAU_BOSUNG_NL_MaSP FOREIGN KEY (MaSP) REFERENCES dbo.SANPHAM(MaSP),
        CONSTRAINT FK_YEUCAU_BOSUNG_NL_NVBep FOREIGN KEY (MaNhanVienBep) REFERENCES dbo.NHANVIEN(MaNhanVien),
        CONSTRAINT FK_YEUCAU_BOSUNG_NL_NVKho FOREIGN KEY (MaNhanVienKho) REFERENCES dbo.NHANVIEN(MaNhanVien),
        CONSTRAINT FK_YEUCAU_BOSUNG_NL_PX FOREIGN KEY (MaPhieuXuat) REFERENCES dbo.PHIEUXUATKHO(MaPhieuXuat),
        CONSTRAINT CK_YEUCAU_BOSUNG_NL_SoLuong CHECK (SoLuongYeuCau > 0),
        CONSTRAINT CK_YEUCAU_BOSUNG_NL_UuTien CHECK (MucDoUuTien IN (N'Khẩn cấp', N'Bình thường')),
        CONSTRAINT CK_YEUCAU_BOSUNG_NL_TrangThai CHECK (
            TrangThai IN (
                N'Chờ kho xử lý',
                N'Đang chuẩn bị xuất',
                N'Chờ nhập hàng NCC',
                N'Đã xuất sang bếp',
                N'Bếp đã nhận đủ',
                N'Đã hủy'
            )
        )
    );
END;
GO
