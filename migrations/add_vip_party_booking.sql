-- Migration an toàn: Thêm bảng DAT_TIEC_VIP và CT_DAT_TIEC_MON
-- phục vụ chức năng đặt bàn trước phòng VIP, dịch vụ tổ chức tiệc, gọi món trực tiếp và đặt cọc trước.

IF OBJECT_ID('dbo.DAT_TIEC_VIP', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.DAT_TIEC_VIP (
        MaDatTiec        INT IDENTITY(1,1) NOT NULL,
        MaKhachHang      INT NULL,
        TenKhachHang     NVARCHAR(100) NOT NULL,
        SoDienThoai      VARCHAR(15) NOT NULL,
        Email            NVARCHAR(100) NULL,
        LoaiPhong        NVARCHAR(80) NOT NULL,
        NgayToChuc       DATE NOT NULL,
        GioBatDau        VARCHAR(10) NOT NULL,
        ThoiLuongGio     INT NOT NULL DEFAULT 2,
        SoKhach          INT NOT NULL,
        LoaiSuKien       NVARCHAR(60) NOT NULL,
        DichVuDaChon     NVARCHAR(500) NULL,
        TienPhongVIP     DECIMAL(14,0) NOT NULL DEFAULT 0,
        TienDichVu       DECIMAL(14,0) NOT NULL DEFAULT 0,
        TienMonAn        DECIMAL(14,0) NOT NULL DEFAULT 0,
        TienThueVAT      DECIMAL(14,0) NOT NULL DEFAULT 0,
        TongBaoGia       DECIMAL(14,0) NOT NULL DEFAULT 0,
        TyLeCocPhanTram  INT NOT NULL DEFAULT 30,
        SoTienCoc        DECIMAL(14,0) NOT NULL,
        PhuongThucCoc    NVARCHAR(40) NOT NULL,
        MaGiaoDichCoc    VARCHAR(60) NULL,
        TrangThaiCoc     NVARCHAR(30) NOT NULL DEFAULT N'Chờ xác nhận cọc',
        TrangThaiLich    NVARCHAR(30) NOT NULL DEFAULT N'Chờ xác nhận',
        LuuYKhachHang    NVARCHAR(500) NULL,
        MaNhanVienXuLy   INT NULL,
        ThoiGianTao      DATETIME NOT NULL DEFAULT GETDATE(),
        CONSTRAINT PK_DAT_TIEC_VIP PRIMARY KEY (MaDatTiec),
        CONSTRAINT FK_DAT_TIEC_VIP_KH FOREIGN KEY (MaKhachHang) REFERENCES dbo.KHACHHANG(MaKhachHang),
        CONSTRAINT FK_DAT_TIEC_VIP_NV FOREIGN KEY (MaNhanVienXuLy) REFERENCES dbo.NHANVIEN(MaNhanVien),
        CONSTRAINT CK_DAT_TIEC_VIP_ThoiLuong CHECK (ThoiLuongGio BETWEEN 1 AND 6),
        CONSTRAINT CK_DAT_TIEC_VIP_SoKhach CHECK (SoKhach BETWEEN 5 AND 100),
        CONSTRAINT CK_DAT_TIEC_VIP_TyLeCoc CHECK (TyLeCocPhanTram BETWEEN 30 AND 100),
        CONSTRAINT CK_DAT_TIEC_VIP_SoTienCoc CHECK (SoTienCoc > 0),
        CONSTRAINT CK_DAT_TIEC_VIP_TrangThaiCoc CHECK (TrangThaiCoc IN (N'Chờ xác nhận cọc', N'Đã nhận cọc', N'Đã hoàn cọc')),
        CONSTRAINT CK_DAT_TIEC_VIP_TrangThaiLich CHECK (TrangThaiLich IN (N'Chờ xác nhận', N'Đã giữ phòng VIP', N'Đang tổ chức', N'Hoàn tất tiệc', N'Đã hủy'))
    );
END;
GO

IF OBJECT_ID('dbo.CT_DAT_TIEC_MON', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.CT_DAT_TIEC_MON (
        MaDatTiec  INT NOT NULL,
        STT        INT NOT NULL,
        MaSP       INT NULL,
        MaCombo    INT NULL,
        TenMon     NVARCHAR(150) NOT NULL,
        SoLuong    INT NOT NULL,
        DonGia     DECIMAL(12,0) NOT NULL,
        GhiChuMon  NVARCHAR(255) NULL,
        CONSTRAINT PK_CT_DAT_TIEC_MON PRIMARY KEY (MaDatTiec, STT),
        CONSTRAINT FK_CT_DAT_TIEC_MON_DT FOREIGN KEY (MaDatTiec) REFERENCES dbo.DAT_TIEC_VIP(MaDatTiec),
        CONSTRAINT FK_CT_DAT_TIEC_MON_SP FOREIGN KEY (MaSP) REFERENCES dbo.SANPHAM(MaSP),
        CONSTRAINT FK_CT_DAT_TIEC_MON_CB FOREIGN KEY (MaCombo) REFERENCES dbo.COMBO(MaCombo),
        CONSTRAINT CK_CT_DAT_TIEC_MON_SL CHECK (SoLuong > 0),
        CONSTRAINT CK_CT_DAT_TIEC_MON_DG CHECK (DonGia >= 0)
    );
END;
GO
