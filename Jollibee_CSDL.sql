-- HỆ THỐNG QUẢN LÝ ĐẶT HÀNG VÀ BÁN HÀNG - CỬA HÀNG JOLLIBEE (156 NGUYỄN HUỆ, HUẾ)
USE master;
GO
IF DB_ID(N'JollibeeDB') IS NOT NULL
BEGIN
    ALTER DATABASE JollibeeDB SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE JollibeeDB;
END;
GO
CREATE DATABASE JollibeeDB COLLATE Vietnamese_CI_AS;
GO
USE JollibeeDB;
GO

-- 1. TẠO BẢNG (khóa chính, khóa ngoại, UNIQUE, CHECK, DEFAULT) 
CREATE TABLE CHUCVU (
    MaChucVu INT IDENTITY(1,1) NOT NULL,
    TenChucVu NVARCHAR(50) NOT NULL,
    MoTaQuyen NVARCHAR(500),
    LuongTheoCa DECIMAL(12,0) NOT NULL DEFAULT 220000,
    CONSTRAINT PK_CHUCVU PRIMARY KEY (MaChucVu),
    CONSTRAINT UQ_CHUCVU_TenChucVu UNIQUE (TenChucVu)
);

CREATE TABLE NHANVIEN (
    MaNhanVien INT IDENTITY(1,1) NOT NULL,
    HoTen NVARCHAR(100) NOT NULL,
    NgaySinh DATE NOT NULL,
    GioiTinh NVARCHAR(5) NOT NULL,
    SoDienThoai VARCHAR(15) NOT NULL,
    DiaChi NVARCHAR(255) NOT NULL,
    SoCCCD CHAR(12) NOT NULL,
    NgayVaoLam DATE NOT NULL,
    MaChucVu INT NOT NULL,
    TenDangNhap VARCHAR(50) NOT NULL,
    MatKhau VARCHAR(255) NOT NULL,
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Đang làm việc',
    CONSTRAINT PK_NHANVIEN PRIMARY KEY (MaNhanVien),
    CONSTRAINT UQ_NHANVIEN_SoCCCD UNIQUE (SoCCCD),
    CONSTRAINT UQ_NHANVIEN_TenDangNhap UNIQUE (TenDangNhap),
    CONSTRAINT FK_NHANVIEN_MaChucVu FOREIGN KEY (MaChucVu) REFERENCES CHUCVU(MaChucVu),
    CONSTRAINT CK_NHANVIEN_GioiTinh CHECK (GioiTinh IN (N'Nam', N'Nữ')),
    CONSTRAINT CK_NHANVIEN_TrangThai CHECK (TrangThai IN (N'Đang làm việc', N'Đã nghỉ việc'))
);

CREATE TABLE CA_LAMVIEC (
    MaCa INT IDENTITY(1,1) NOT NULL,
    TenCa NVARCHAR(30) NOT NULL,
    GioBatDau TIME(0) NOT NULL,
    GioKetThuc TIME(0) NOT NULL,
    CONSTRAINT PK_CA_LAMVIEC PRIMARY KEY (MaCa),
    CONSTRAINT UQ_CA_LAMVIEC_TenCa UNIQUE (TenCa),
    CONSTRAINT CK_CA_LAMVIEC_NghiepVu1 CHECK (GioKetThuc > GioBatDau)
);

CREATE TABLE PHANCONG_CA (
    MaPhanCong INT IDENTITY(1,1) NOT NULL,
    MaNhanVien INT NOT NULL,
    MaCa INT NOT NULL,
    NgayLam DATE NOT NULL,
    LaTruongCa BIT NOT NULL DEFAULT 0,
    TrangThaiCa NVARCHAR(25) NOT NULL DEFAULT N'Đi làm',
    HeSoLuong DECIMAL(4,2) NOT NULL DEFAULT 1.0,
    LoaiCong NVARCHAR(30) NOT NULL DEFAULT N'Ca thường',
    MaNhanVienThayThe INT NULL,
    GhiChu NVARCHAR(255) NULL,
    CONSTRAINT PK_PHANCONG_CA PRIMARY KEY (MaPhanCong),
    CONSTRAINT UQ_PHANCONG_CA_1 UNIQUE (MaNhanVien, MaCa, NgayLam),
    CONSTRAINT FK_PHANCONG_CA_MaNhanVien FOREIGN KEY (MaNhanVien) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_PHANCONG_CA_MaCa FOREIGN KEY (MaCa) REFERENCES CA_LAMVIEC(MaCa),
    CONSTRAINT FK_PHANCONG_CA_ThayThe FOREIGN KEY (MaNhanVienThayThe) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_PHANCONG_CA_TrangThaiCa CHECK (TrangThaiCa IN (N'Đi làm', N'Xin nghỉ', N'Trực thay'))
);

CREATE TABLE BANGIAO_CA (
    MaBanGiao INT IDENTITY(1,1) NOT NULL,
    MaPhanCong INT NOT NULL,
    MaNhanVienNhan INT NOT NULL,
    ThoiGianBanGiao DATETIME NOT NULL DEFAULT GETDATE(),
    TienDauCa DECIMAL(14,0) NOT NULL DEFAULT 1000000,
    TongThuHeThong DECIMAL(14,0) NOT NULL,
    TienMatThucTe DECIMAL(14,0) NOT NULL,
    MaPhanCongKeTiep INT NULL,
    GhiChu NVARCHAR(500),
    CONSTRAINT PK_BANGIAO_CA PRIMARY KEY (MaBanGiao),
    CONSTRAINT UQ_BANGIAO_CA_MaPhanCong UNIQUE (MaPhanCong),
    CONSTRAINT FK_BANGIAO_CA_MaPhanCong FOREIGN KEY (MaPhanCong) REFERENCES PHANCONG_CA(MaPhanCong),
    CONSTRAINT FK_BANGIAO_CA_MaNhanVienNhan FOREIGN KEY (MaNhanVienNhan) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_BANGIAO_CA_PCKeTiep FOREIGN KEY (MaPhanCongKeTiep) REFERENCES PHANCONG_CA(MaPhanCong),
    CONSTRAINT CK_BANGIAO_CA_TienDauCa CHECK (TienDauCa >= 0),
    CONSTRAINT CK_BANGIAO_CA_TongThuHeThong CHECK (TongThuHeThong >= 0),
    CONSTRAINT CK_BANGIAO_CA_TienMatThucTe CHECK (TienMatThucTe >= 0)
);

CREATE TABLE HANGTHANHVIEN (
    MaHang INT IDENTITY(1,1) NOT NULL,
    TenHang NVARCHAR(30) NOT NULL,
    DiemToiThieu INT NOT NULL,
    TyLeUuDai DECIMAL(5,2) NOT NULL DEFAULT 0,
    CONSTRAINT PK_HANGTHANHVIEN PRIMARY KEY (MaHang),
    CONSTRAINT UQ_HANGTHANHVIEN_TenHang UNIQUE (TenHang),
    CONSTRAINT CK_HANGTHANHVIEN_DiemToiThieu CHECK (DiemToiThieu >= 0),
    CONSTRAINT CK_HANGTHANHVIEN_TyLeUuDai CHECK (TyLeUuDai BETWEEN 0 AND 15)
);

CREATE TABLE KHACHHANG (
    MaKhachHang INT IDENTITY(1,1) NOT NULL,
    HoTen NVARCHAR(100) NOT NULL,
    SoDienThoai VARCHAR(15) NOT NULL,
    Email VARCHAR(100),
    NgayTao DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT PK_KHACHHANG PRIMARY KEY (MaKhachHang),
    CONSTRAINT UQ_KHACHHANG_SoDienThoai UNIQUE (SoDienThoai)
);

CREATE TABLE DIACHI_KH (
    MaDiaChi INT IDENTITY(1,1) NOT NULL,
    MaKhachHang INT NOT NULL,
    TenNguoiNhan NVARCHAR(100) NOT NULL,
    SoDienThoaiNhan VARCHAR(15) NOT NULL,
    DiaChiChiTiet NVARCHAR(255) NOT NULL,
    GhiChuDuongDi NVARCHAR(255),
    LaMacDinh BIT NOT NULL DEFAULT 0,
    CONSTRAINT PK_DIACHI_KH PRIMARY KEY (MaDiaChi),
    CONSTRAINT FK_DIACHI_KH_MaKhachHang FOREIGN KEY (MaKhachHang) REFERENCES KHACHHANG(MaKhachHang)
);

CREATE TABLE THETHANHVIEN (
    MaThe INT IDENTITY(1,1) NOT NULL,
    MaKhachHang INT NOT NULL,
    MaHang INT NOT NULL,
    DiemTichLuy INT NOT NULL DEFAULT 0,
    NgayDangKy DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    NgayXetHangTiepTheo DATE,
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Đang hoạt động',
    CONSTRAINT PK_THETHANHVIEN PRIMARY KEY (MaThe),
    CONSTRAINT UQ_THETHANHVIEN_MaKhachHang UNIQUE (MaKhachHang),
    CONSTRAINT FK_THETHANHVIEN_MaKhachHang FOREIGN KEY (MaKhachHang) REFERENCES KHACHHANG(MaKhachHang),
    CONSTRAINT FK_THETHANHVIEN_MaHang FOREIGN KEY (MaHang) REFERENCES HANGTHANHVIEN(MaHang),
    CONSTRAINT CK_THETHANHVIEN_DiemTichLuy CHECK (DiemTichLuy >= 0),
    CONSTRAINT CK_THETHANHVIEN_TrangThai CHECK (TrangThai IN (N'Đang hoạt động', N'Tạm khóa', N'Đã hủy'))
);

CREATE TABLE LOAISP (
    MaLoaiSP INT IDENTITY(1,1) NOT NULL,
    TenLoaiSP NVARCHAR(50) NOT NULL,
    MoTa NVARCHAR(255),
    CONSTRAINT PK_LOAISP PRIMARY KEY (MaLoaiSP),
    CONSTRAINT UQ_LOAISP_TenLoaiSP UNIQUE (TenLoaiSP)
);

CREATE TABLE SANPHAM (
    MaSP INT IDENTITY(1,1) NOT NULL,
    TenSP NVARCHAR(100) NOT NULL,
    MaLoaiSP INT NOT NULL,
    DonViTinh NVARCHAR(20) NOT NULL,
    DonGia DECIMAL(12,0) NOT NULL,
    MoTa NVARCHAR(255),
    HinhAnh VARCHAR(255),
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Đang bán',
    CONSTRAINT PK_SANPHAM PRIMARY KEY (MaSP),
    CONSTRAINT FK_SANPHAM_MaLoaiSP FOREIGN KEY (MaLoaiSP) REFERENCES LOAISP(MaLoaiSP),
    CONSTRAINT CK_SANPHAM_DonGia CHECK (DonGia >= 0),
    CONSTRAINT CK_SANPHAM_TrangThai CHECK (TrangThai IN (N'Đang bán', N'Ngừng bán'))
);

CREATE TABLE COMBO (
    MaCombo INT IDENTITY(1,1) NOT NULL,
    TenCombo NVARCHAR(100) NOT NULL,
    GiaCombo DECIMAL(12,0) NOT NULL,
    MoTa NVARCHAR(255),
    HinhAnh VARCHAR(255),
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Đang bán',
    CONSTRAINT PK_COMBO PRIMARY KEY (MaCombo),
    CONSTRAINT CK_COMBO_GiaCombo CHECK (GiaCombo >= 0),
    CONSTRAINT CK_COMBO_TrangThai CHECK (TrangThai IN (N'Đang bán', N'Ngừng bán'))
);

CREATE TABLE CT_COMBO (
    MaCombo INT NOT NULL,
    MaSP INT NOT NULL,
    SoLuong INT NOT NULL,
    CONSTRAINT PK_CT_COMBO PRIMARY KEY (MaCombo, MaSP),
    CONSTRAINT FK_CT_COMBO_MaCombo FOREIGN KEY (MaCombo) REFERENCES COMBO(MaCombo),
    CONSTRAINT FK_CT_COMBO_MaSP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT CK_CT_COMBO_SoLuong CHECK (SoLuong > 0)
);

CREATE TABLE KHUYENMAI (
    MaKM INT IDENTITY(1,1) NOT NULL,
    MaCode VARCHAR(30) NULL,
    TenKM NVARCHAR(150) NOT NULL,
    LoaiKM NVARCHAR(40) NOT NULL,
    MucUuDai DECIMAL(12,2) NOT NULL,
    DonViUuDai NVARCHAR(10) NOT NULL,
    GiaTriDonToiThieu DECIMAL(12,0),
    GiamToiDa DECIMAL(12,0),
    NgayBatDau DATE NOT NULL,
    NgayKetThuc DATE NOT NULL,
    MaNhanVienDuyet INT NOT NULL,
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Chưa bắt đầu',
    CONSTRAINT PK_KHUYENMAI PRIMARY KEY (MaKM),
    CONSTRAINT FK_KHUYENMAI_MaNhanVienDuyet FOREIGN KEY (MaNhanVienDuyet) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_KHUYENMAI_LoaiKM CHECK (LoaiKM IN (N'Giảm giá hóa đơn', N'Giảm giá món/combo', N'Tặng sản phẩm', N'Tích điểm gấp đôi')),
    CONSTRAINT CK_KHUYENMAI_MucUuDai CHECK (MucUuDai >= 0),
    CONSTRAINT CK_KHUYENMAI_DonViUuDai CHECK (DonViUuDai IN (N'%', N'VNĐ', N'Điểm')),
    CONSTRAINT CK_KHUYENMAI_GiamToiDa CHECK (GiamToiDa IS NULL OR GiamToiDa >= 0),
    CONSTRAINT CK_KHUYENMAI_TrangThai CHECK (TrangThai IN (N'Chưa bắt đầu', N'Đang diễn ra', N'Đã kết thúc')),
    CONSTRAINT CK_KHUYENMAI_NghiepVu1 CHECK (NgayKetThuc >= NgayBatDau)
);

CREATE TABLE CT_KHUYENMAI (
    MaCTKM INT IDENTITY(1,1) NOT NULL,
    MaKM INT NOT NULL,
    MaSP INT,
    MaCombo INT,
    LaQuaTang BIT NOT NULL DEFAULT 0,
    CONSTRAINT PK_CT_KHUYENMAI PRIMARY KEY (MaCTKM),
    CONSTRAINT FK_CT_KHUYENMAI_MaKM FOREIGN KEY (MaKM) REFERENCES KHUYENMAI(MaKM),
    CONSTRAINT FK_CT_KHUYENMAI_MaSP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT FK_CT_KHUYENMAI_MaCombo FOREIGN KEY (MaCombo) REFERENCES COMBO(MaCombo),
    CONSTRAINT CK_CT_KHUYENMAI_NghiepVu1 CHECK ((MaSP IS NOT NULL AND MaCombo IS NULL) OR (MaSP IS NULL AND MaCombo IS NOT NULL))
);

CREATE TABLE KENHDATHANG (
    MaKenh INT IDENTITY(1,1) NOT NULL,
    TenKenh NVARCHAR(50) NOT NULL,
    LaDoiTac BIT NOT NULL DEFAULT 0,
    MoTa NVARCHAR(255),
    CONSTRAINT PK_KENHDATHANG PRIMARY KEY (MaKenh),
    CONSTRAINT UQ_KENHDATHANG_TenKenh UNIQUE (TenKenh)
);

CREATE TABLE DONHANG (
    MaDonHang INT IDENTITY(1,1) NOT NULL,
    MaKhachHang INT,
    MaNhanVien INT NOT NULL,
    MaKenh INT NOT NULL,
    NgayDat DATETIME NOT NULL DEFAULT GETDATE(),
    LoaiPhucVu NVARCHAR(25) NOT NULL,
    SoBan INT,
    SoThuTuMangDi INT,
    TrangThaiDon NVARCHAR(30) NOT NULL DEFAULT N'Chờ xác nhận',
    GhiChu NVARCHAR(500),
    CONSTRAINT PK_DONHANG PRIMARY KEY (MaDonHang),
    CONSTRAINT FK_DONHANG_MaKhachHang FOREIGN KEY (MaKhachHang) REFERENCES KHACHHANG(MaKhachHang),
    CONSTRAINT FK_DONHANG_MaNhanVien FOREIGN KEY (MaNhanVien) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_DONHANG_MaKenh FOREIGN KEY (MaKenh) REFERENCES KENHDATHANG(MaKenh),
    CONSTRAINT CK_DONHANG_LoaiPhucVu CHECK (LoaiPhucVu IN (N'Ăn tại quán', N'Mang đi', N'Giao hàng tận nơi')),
    CONSTRAINT CK_DONHANG_TrangThaiDon CHECK (TrangThaiDon IN (N'Chờ xác nhận', N'Đã xác nhận', N'Đang chế biến', N'Đã hoàn thành', N'Sẵn sàng phục vụ/giao', N'Đã phục vụ/Đã giao', N'Đã hủy')),
    CONSTRAINT CK_DONHANG_NghiepVu1 CHECK ((LoaiPhucVu <> N'Ăn tại quán' OR SoBan IS NOT NULL)),
    CONSTRAINT CK_DONHANG_NghiepVu2 CHECK ((LoaiPhucVu <> N'Mang đi' OR SoThuTuMangDi IS NOT NULL))
);

CREATE TABLE CT_DONHANG (
    MaDonHang INT NOT NULL,
    STT INT NOT NULL,
    MaSP INT,
    MaCombo INT,
    SoLuong INT NOT NULL,
    DonGiaBan DECIMAL(12,0) NOT NULL,
    GhiChuMon NVARCHAR(255),
    CONSTRAINT PK_CT_DONHANG PRIMARY KEY (MaDonHang, STT),
    CONSTRAINT FK_CT_DONHANG_MaDonHang FOREIGN KEY (MaDonHang) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_CT_DONHANG_MaSP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT FK_CT_DONHANG_MaCombo FOREIGN KEY (MaCombo) REFERENCES COMBO(MaCombo),
    CONSTRAINT CK_CT_DONHANG_SoLuong CHECK (SoLuong > 0),
    CONSTRAINT CK_CT_DONHANG_DonGiaBan CHECK (DonGiaBan >= 0),
    CONSTRAINT CK_CT_DONHANG_NghiepVu1 CHECK ((MaSP IS NOT NULL AND MaCombo IS NULL) OR (MaSP IS NULL AND MaCombo IS NOT NULL))
);

CREATE TABLE NHATKY_DONHANG (
    MaNhatKy INT IDENTITY(1,1) NOT NULL,
    MaDonHang INT NOT NULL,
    LoaiThaoTac NVARCHAR(30) NOT NULL,
    GiaTriCu NVARCHAR(500),
    GiaTriMoi NVARCHAR(500),
    LyDo NVARCHAR(255),
    ThoiGian DATETIME NOT NULL DEFAULT GETDATE(),
    MaNhanVienThucHien INT NOT NULL,
    MaNhanVienDuyet INT,
    CONSTRAINT PK_NHATKY_DONHANG PRIMARY KEY (MaNhatKy),
    CONSTRAINT FK_NHATKY_DONHANG_MaDonHang FOREIGN KEY (MaDonHang) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_NHATKY_DONHANG_MaNhanVienThucHien FOREIGN KEY (MaNhanVienThucHien) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_NHATKY_DONHANG_MaNhanVienDuyet FOREIGN KEY (MaNhanVienDuyet) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_NHATKY_DONHANG_LoaiThaoTac CHECK (LoaiThaoTac IN (N'Chuyển trạng thái', N'Thêm món', N'Giảm/đổi món', N'Đổi địa chỉ', N'Hủy đơn'))
);

CREATE TABLE GIAOHANG (
    MaDonHang INT NOT NULL,
    TenNguoiNhan NVARCHAR(100) NOT NULL,
    SoDienThoaiNhan VARCHAR(15) NOT NULL,
    DiaChiGiao NVARCHAR(255) NOT NULL,
    GhiChuDuongDi NVARCHAR(255),
    PhiGiaoHang DECIMAL(12,0) NOT NULL DEFAULT 0,
    ThoiGianHenGiao DATETIME,
    MaNhanVienGiao INT,
    ThoiGianGiaoThucTe DATETIME,
    CONSTRAINT PK_GIAOHANG PRIMARY KEY (MaDonHang),
    CONSTRAINT FK_GIAOHANG_MaDonHang FOREIGN KEY (MaDonHang) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_GIAOHANG_MaNhanVienGiao FOREIGN KEY (MaNhanVienGiao) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_GIAOHANG_PhiGiaoHang CHECK (PhiGiaoHang >= 0)
);

CREATE TABLE HOADON (
    MaHoaDon INT IDENTITY(1,1) NOT NULL,
    MaDonHang INT NOT NULL,
    MaNhanVienLap INT NOT NULL,
    MaKM INT,
    NgayLap DATETIME NOT NULL DEFAULT GETDATE(),
    TongTienHang DECIMAL(14,0) NOT NULL,
    TienGiamGia DECIMAL(14,0) NOT NULL DEFAULT 0,
    PhiGiaoHang DECIMAL(12,0) NOT NULL DEFAULT 0,
    ThueVATPhanTram DECIMAL(5,2) NOT NULL DEFAULT 8,
    TienThueVAT DECIMAL(14,0) NOT NULL DEFAULT 0,
    CONSTRAINT PK_HOADON PRIMARY KEY (MaHoaDon),
    CONSTRAINT UQ_HOADON_MaDonHang UNIQUE (MaDonHang),
    CONSTRAINT FK_HOADON_MaDonHang FOREIGN KEY (MaDonHang) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_HOADON_MaNhanVienLap FOREIGN KEY (MaNhanVienLap) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_HOADON_MaKM FOREIGN KEY (MaKM) REFERENCES KHUYENMAI(MaKM),
    CONSTRAINT CK_HOADON_TongTienHang CHECK (TongTienHang >= 0),
    CONSTRAINT CK_HOADON_TienGiamGia CHECK (TienGiamGia >= 0),
    CONSTRAINT CK_HOADON_PhiGiaoHang CHECK (PhiGiaoHang >= 0),
    CONSTRAINT CK_HOADON_ThueVATPhanTram CHECK (ThueVATPhanTram >= 0 AND ThueVATPhanTram <= 100),
    CONSTRAINT CK_HOADON_TienThueVAT CHECK (TienThueVAT >= 0),
    CONSTRAINT CK_HOADON_NghiepVu1 CHECK (TienGiamGia <= TongTienHang)
);

CREATE TABLE THANHTOAN (
    MaThanhToan INT IDENTITY(1,1) NOT NULL,
    MaHoaDon INT NOT NULL,
    PhuongThuc NVARCHAR(30) NOT NULL,
    SoTien DECIMAL(14,0) NOT NULL,
    ThoiGian DATETIME NOT NULL DEFAULT GETDATE(),
    MaThamChieu VARCHAR(50),
    TrangThai NVARCHAR(20) NOT NULL DEFAULT N'Thành công',
    CONSTRAINT PK_THANHTOAN PRIMARY KEY (MaThanhToan),
    CONSTRAINT FK_THANHTOAN_MaHoaDon FOREIGN KEY (MaHoaDon) REFERENCES HOADON(MaHoaDon),
    CONSTRAINT CK_THANHTOAN_PhuongThuc CHECK (PhuongThuc IN (N'Tiền mặt', N'Thẻ ngân hàng', N'Ví điện tử', N'Quét mã QR', N'Qua nền tảng đối tác')),
    CONSTRAINT CK_THANHTOAN_SoTien CHECK (SoTien > 0),
    CONSTRAINT CK_THANHTOAN_TrangThai CHECK (TrangThai IN (N'Thành công', N'Chờ đối soát', N'Hoàn tiền'))
);

CREATE TABLE LICHSU_DIEM (
    MaGDDiem INT IDENTITY(1,1) NOT NULL,
    MaThe INT NOT NULL,
    MaHoaDon INT,
    SoDiem INT NOT NULL,
    LyDo NVARCHAR(30) NOT NULL,
    ThoiGian DATETIME NOT NULL DEFAULT GETDATE(),
    NgayHetHan DATE,
    CONSTRAINT PK_LICHSU_DIEM PRIMARY KEY (MaGDDiem),
    CONSTRAINT FK_LICHSU_DIEM_MaThe FOREIGN KEY (MaThe) REFERENCES THETHANHVIEN(MaThe),
    CONSTRAINT FK_LICHSU_DIEM_MaHoaDon FOREIGN KEY (MaHoaDon) REFERENCES HOADON(MaHoaDon),
    CONSTRAINT CK_LICHSU_DIEM_SoDiem CHECK (SoDiem <> 0),
    CONSTRAINT CK_LICHSU_DIEM_LyDo CHECK (LyDo IN (N'Tích điểm', N'Đổi ưu đãi', N'Hết hạn', N'Điều chỉnh'))
);

CREATE TABLE PHANHOI (
    MaPhanHoi INT IDENTITY(1,1) NOT NULL,
    MaKhachHang INT,
    MaDonHang INT,
    MaNhanVienXuLy INT,
    KenhTiepNhan NVARCHAR(30) NOT NULL,
    LoaiPhanHoi NVARCHAR(20) NOT NULL,
    NoiDung NVARCHAR(1000) NOT NULL,
    SoSao TINYINT NULL,
    ThoiGianTiepNhan DATETIME NOT NULL DEFAULT GETDATE(),
    TrangThaiXuLy NVARCHAR(20) NOT NULL DEFAULT N'Mới tiếp nhận',
    KetQuaXuLy NVARCHAR(500),
    ThoiGianXuLy DATETIME,
    CONSTRAINT PK_PHANHOI PRIMARY KEY (MaPhanHoi),
    CONSTRAINT FK_PHANHOI_MaKhachHang FOREIGN KEY (MaKhachHang) REFERENCES KHACHHANG(MaKhachHang),
    CONSTRAINT FK_PHANHOI_MaDonHang FOREIGN KEY (MaDonHang) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_PHANHOI_MaNhanVienXuLy FOREIGN KEY (MaNhanVienXuLy) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_PHANHOI_KenhTiepNhan CHECK (KenhTiepNhan IN (N'Facebook', N'Zalo', N'Hotline', N'Call Center', N'Trực tiếp tại quầy')),
    CONSTRAINT CK_PHANHOI_LoaiPhanHoi CHECK (LoaiPhanHoi IN (N'Góp ý', N'Đánh giá', N'Khiếu nại')),
    CONSTRAINT CK_PHANHOI_SoSao CHECK (SoSao IS NULL OR SoSao BETWEEN 1 AND 5),
    CONSTRAINT CK_PHANHOI_TrangThaiXuLy CHECK (TrangThaiXuLy IN (N'Mới tiếp nhận', N'Đang xử lý', N'Đã xử lý'))
);

CREATE TABLE BAN_AN (
    SoBan INT NOT NULL,
    TenBan NVARCHAR(30) NOT NULL,
    KhuVuc NVARCHAR(60) NOT NULL,
    SoChoNgoi INT NOT NULL DEFAULT 4,
    TrangThai NVARCHAR(25) NOT NULL DEFAULT N'Trống',
    MaDonHangHienTai INT NULL,
    GhiChu NVARCHAR(200) NULL,
    CapNhatBoi INT NULL,
    CapNhatLuc DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT PK_BAN_AN PRIMARY KEY (SoBan),
    CONSTRAINT FK_BAN_AN_DonHang FOREIGN KEY (MaDonHangHienTai) REFERENCES DONHANG(MaDonHang),
    CONSTRAINT FK_BAN_AN_NhanVien FOREIGN KEY (CapNhatBoi) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_BAN_AN_SoChoNgoi CHECK (SoChoNgoi > 0),
    CONSTRAINT CK_BAN_AN_TrangThai CHECK (TrangThai IN (N'Trống', N'Đang phục vụ', N'Chờ dọn', N'Đã giữ chỗ'))
);

CREATE TABLE DAT_TIEC_VIP (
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
    CONSTRAINT FK_DAT_TIEC_VIP_KH FOREIGN KEY (MaKhachHang) REFERENCES KHACHHANG(MaKhachHang),
    CONSTRAINT FK_DAT_TIEC_VIP_NV FOREIGN KEY (MaNhanVienXuLy) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_DAT_TIEC_VIP_ThoiLuong CHECK (ThoiLuongGio BETWEEN 1 AND 6),
    CONSTRAINT CK_DAT_TIEC_VIP_SoKhach CHECK (SoKhach BETWEEN 5 AND 100),
    CONSTRAINT CK_DAT_TIEC_VIP_TyLeCoc CHECK (TyLeCocPhanTram BETWEEN 30 AND 100),
    CONSTRAINT CK_DAT_TIEC_VIP_SoTienCoc CHECK (SoTienCoc > 0),
    CONSTRAINT CK_DAT_TIEC_VIP_TrangThaiCoc CHECK (TrangThaiCoc IN (N'Chờ xác nhận cọc', N'Đã nhận cọc', N'Đã hoàn cọc')),
    CONSTRAINT CK_DAT_TIEC_VIP_TrangThaiLich CHECK (TrangThaiLich IN (N'Chờ xác nhận', N'Đã giữ phòng VIP', N'Đang tổ chức', N'Hoàn tất tiệc', N'Đã hủy'))
);

CREATE TABLE CT_DAT_TIEC_MON (
    MaDatTiec  INT NOT NULL,
    STT        INT NOT NULL,
    MaSP       INT NULL,
    MaCombo    INT NULL,
    TenMon     NVARCHAR(150) NOT NULL,
    SoLuong    INT NOT NULL,
    DonGia     DECIMAL(12,0) NOT NULL,
    GhiChuMon  NVARCHAR(255) NULL,
    CONSTRAINT PK_CT_DAT_TIEC_MON PRIMARY KEY (MaDatTiec, STT),
    CONSTRAINT FK_CT_DAT_TIEC_MON_DT FOREIGN KEY (MaDatTiec) REFERENCES DAT_TIEC_VIP(MaDatTiec),
    CONSTRAINT FK_CT_DAT_TIEC_MON_SP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT FK_CT_DAT_TIEC_MON_CB FOREIGN KEY (MaCombo) REFERENCES COMBO(MaCombo),
    CONSTRAINT CK_CT_DAT_TIEC_MON_SL CHECK (SoLuong > 0),
    CONSTRAINT CK_CT_DAT_TIEC_MON_DG CHECK (DonGia >= 0)
);

CREATE TABLE NGUYENLIEU (
    MaNL INT IDENTITY(1,1) NOT NULL,
    TenNL NVARCHAR(100) NOT NULL,
    NhomNL NVARCHAR(30) NOT NULL,
    DonViTinh NVARCHAR(20) NOT NULL,
    TonToiThieu DECIMAL(12,2) NOT NULL DEFAULT 0,
    GhiChuBaoQuan NVARCHAR(255),
    CONSTRAINT PK_NGUYENLIEU PRIMARY KEY (MaNL),
    CONSTRAINT CK_NGUYENLIEU_NhomNL CHECK (NhomNL IN (N'Thực phẩm đông lạnh', N'Nguyên liệu chế biến', N'Đóng gói', N'Đồ uống')),
    CONSTRAINT CK_NGUYENLIEU_TonToiThieu CHECK (TonToiThieu >= 0)
);

CREATE TABLE NCC (
    MaNCC INT IDENTITY(1,1) NOT NULL,
    TenNCC NVARCHAR(150) NOT NULL,
    DiaChi NVARCHAR(255) NOT NULL,
    SoDienThoai VARCHAR(15) NOT NULL,
    NguoiLienHe NVARCHAR(100),
    DieuKhoanThanhToan NVARCHAR(255),
    GhiChu NVARCHAR(255),
    CONSTRAINT PK_NCC PRIMARY KEY (MaNCC)
);

CREATE TABLE CUNG_CAP (
    MaNCC INT NOT NULL,
    MaNL INT NOT NULL,
    GiaThamKhao DECIMAL(12,0) NOT NULL,
    LaNCCChinh BIT NOT NULL DEFAULT 0,
    HopDongTuNgay DATE,
    HopDongDenNgay DATE,
    CONSTRAINT PK_CUNG_CAP PRIMARY KEY (MaNCC, MaNL),
    CONSTRAINT FK_CUNG_CAP_MaNCC FOREIGN KEY (MaNCC) REFERENCES NCC(MaNCC),
    CONSTRAINT FK_CUNG_CAP_MaNL FOREIGN KEY (MaNL) REFERENCES NGUYENLIEU(MaNL),
    CONSTRAINT CK_CUNG_CAP_GiaThamKhao CHECK (GiaThamKhao >= 0),
    CONSTRAINT CK_CUNG_CAP_NghiepVu1 CHECK (HopDongDenNgay >= HopDongTuNgay)
);

CREATE TABLE CONGTHUC (
    MaSP INT NOT NULL,
    MaNL INT NOT NULL,
    DinhMuc DECIMAL(10,4) NOT NULL,
    CONSTRAINT PK_CONGTHUC PRIMARY KEY (MaSP, MaNL),
    CONSTRAINT FK_CONGTHUC_MaSP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT FK_CONGTHUC_MaNL FOREIGN KEY (MaNL) REFERENCES NGUYENLIEU(MaNL),
    CONSTRAINT CK_CONGTHUC_DinhMuc CHECK (DinhMuc > 0)
);

CREATE TABLE PHIEUNHAPKHO (
    MaPhieuNhap INT IDENTITY(1,1) NOT NULL,
    NgayNhap DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    MaNCC INT NOT NULL,
    MaNhanVienNhap INT NOT NULL,
    MaNhanVienDuyet INT,
    TrangThaiDuyet NVARCHAR(20) NOT NULL DEFAULT N'Chờ duyệt',
    NgayDuyet DATE,
    GhiChu NVARCHAR(255),
    CONSTRAINT PK_PHIEUNHAPKHO PRIMARY KEY (MaPhieuNhap),
    CONSTRAINT FK_PHIEUNHAPKHO_MaNCC FOREIGN KEY (MaNCC) REFERENCES NCC(MaNCC),
    CONSTRAINT FK_PHIEUNHAPKHO_MaNhanVienNhap FOREIGN KEY (MaNhanVienNhap) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_PHIEUNHAPKHO_MaNhanVienDuyet FOREIGN KEY (MaNhanVienDuyet) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_PHIEUNHAPKHO_TrangThaiDuyet CHECK (TrangThaiDuyet IN (N'Chờ duyệt', N'Đã duyệt', N'Từ chối'))
);

CREATE TABLE CT_PHIEUNHAPKHO (
    MaLo INT IDENTITY(1,1) NOT NULL,
    MaPhieuNhap INT NOT NULL,
    MaNL INT NOT NULL,
    SoLuongNhap DECIMAL(12,2) NOT NULL,
    DonGiaNhap DECIMAL(12,0) NOT NULL,
    NgaySanXuat DATE,
    HanSuDung DATE NOT NULL,
    CONSTRAINT PK_CT_PHIEUNHAPKHO PRIMARY KEY (MaLo),
    CONSTRAINT FK_CT_PHIEUNHAPKHO_MaPhieuNhap FOREIGN KEY (MaPhieuNhap) REFERENCES PHIEUNHAPKHO(MaPhieuNhap),
    CONSTRAINT FK_CT_PHIEUNHAPKHO_MaNL FOREIGN KEY (MaNL) REFERENCES NGUYENLIEU(MaNL),
    CONSTRAINT CK_CT_PHIEUNHAPKHO_SoLuongNhap CHECK (SoLuongNhap > 0),
    CONSTRAINT CK_CT_PHIEUNHAPKHO_DonGiaNhap CHECK (DonGiaNhap >= 0),
    CONSTRAINT CK_CT_PHIEUNHAPKHO_NghiepVu1 CHECK (HanSuDung > NgaySanXuat)
);

CREATE TABLE PHIEUXUATKHO (
    MaPhieuXuat INT IDENTITY(1,1) NOT NULL,
    NgayXuat DATETIME NOT NULL DEFAULT GETDATE(),
    LyDoXuat NVARCHAR(100) NOT NULL,
    MaNhanVienKho INT NOT NULL,
    NguoiNhan NVARCHAR(100),
    TrangThai NVARCHAR(30) NOT NULL DEFAULT N'Phiếu tạm',
    CONSTRAINT PK_PHIEUXUATKHO PRIMARY KEY (MaPhieuXuat),
    CONSTRAINT FK_PHIEUXUATKHO_MaNhanVienKho FOREIGN KEY (MaNhanVienKho) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_PHIEUXUATKHO_TrangThai CHECK (TrangThai IN (N'Phiếu tạm', N'Đã xác nhận'))
);

CREATE TABLE CT_PHIEUXUATKHO (
    MaPhieuXuat INT NOT NULL,
    MaLo INT NOT NULL,
    SoLuongXuat DECIMAL(12,2) NOT NULL,
    CONSTRAINT PK_CT_PHIEUXUATKHO PRIMARY KEY (MaPhieuXuat, MaLo),
    CONSTRAINT FK_CT_PHIEUXUATKHO_MaPhieuXuat FOREIGN KEY (MaPhieuXuat) REFERENCES PHIEUXUATKHO(MaPhieuXuat),
    CONSTRAINT FK_CT_PHIEUXUATKHO_MaLo FOREIGN KEY (MaLo) REFERENCES CT_PHIEUNHAPKHO(MaLo),
    CONSTRAINT CK_CT_PHIEUXUATKHO_SoLuongXuat CHECK (SoLuongXuat > 0)
);

CREATE TABLE HAOHUT (
    MaHaoHut INT IDENTITY(1,1) NOT NULL,
    MaLo INT NOT NULL,
    SoLuongHaoHut DECIMAL(12,2) NOT NULL,
    LyDo NVARCHAR(30) NOT NULL,
    NgayGhiNhan DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    MaNhanVienGhiNhan INT NOT NULL,
    MaNhanVienDuyet INT,
    CONSTRAINT PK_HAOHUT PRIMARY KEY (MaHaoHut),
    CONSTRAINT FK_HAOHUT_MaLo FOREIGN KEY (MaLo) REFERENCES CT_PHIEUNHAPKHO(MaLo),
    CONSTRAINT FK_HAOHUT_MaNhanVienGhiNhan FOREIGN KEY (MaNhanVienGhiNhan) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_HAOHUT_MaNhanVienDuyet FOREIGN KEY (MaNhanVienDuyet) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT CK_HAOHUT_SoLuongHaoHut CHECK (SoLuongHaoHut > 0),
    CONSTRAINT CK_HAOHUT_LyDo CHECK (LyDo IN (N'Hư hỏng', N'Quá hạn', N'Rơi vỡ', N'Hao hụt chế biến'))
);

CREATE TABLE YEUCAU_BOSUNG_NL (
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
    CONSTRAINT FK_YEUCAU_BOSUNG_NL_MaNL FOREIGN KEY (MaNL) REFERENCES NGUYENLIEU(MaNL),
    CONSTRAINT FK_YEUCAU_BOSUNG_NL_MaSP FOREIGN KEY (MaSP) REFERENCES SANPHAM(MaSP),
    CONSTRAINT FK_YEUCAU_BOSUNG_NL_NVBep FOREIGN KEY (MaNhanVienBep) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_YEUCAU_BOSUNG_NL_NVKho FOREIGN KEY (MaNhanVienKho) REFERENCES NHANVIEN(MaNhanVien),
    CONSTRAINT FK_YEUCAU_BOSUNG_NL_PX FOREIGN KEY (MaPhieuXuat) REFERENCES PHIEUXUATKHO(MaPhieuXuat),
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

GO

-- 2. DỮ LIỆU MẪU 

-- CHUCVU (7 bản ghi)
SET IDENTITY_INSERT CHUCVU ON;
INSERT INTO CHUCVU (MaChucVu, TenChucVu, MoTaQuyen) VALUES
  (1, N'Quản lý', N'Tạo/duyệt khuyến mãi, duyệt phiếu nhập, duyệt điều chỉnh đơn và hao hụt, xem toàn bộ báo cáo'),
  (2, N'Thu ngân', N'Tạo đơn, lập hóa đơn, ghi nhận thanh toán, đối soát ca'),
  (3, N'Phục vụ', N'Tiếp nhận yêu cầu gọi món, giao món cho khách tại quầy'),
  (4, N'Nhân viên bếp', N'Xem đơn đang chế biến, cập nhật trạng thái hoàn thành'),
  (5, N'Nhân viên kho', N'Lập phiếu nhập/xuất kho, ghi nhận hao hụt'),
  (6, N'Nhân viên giao hàng', N'Nhận đơn giao, cập nhật trạng thái giao hàng'),
  (7, N'Bảo vệ', N'Không có quyền thao tác nghiệp vụ trên hệ thống');
SET IDENTITY_INSERT CHUCVU OFF;

-- NHANVIEN (12 bản ghi)
SET IDENTITY_INSERT NHANVIEN ON;
INSERT INTO NHANVIEN (MaNhanVien, HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD, NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai) VALUES
  (1, N'Nguyễn Văn Hùng', '1988-03-12', N'Nam', '0905000001', N'11 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000001', '2022-01-01', 1, 'nv01', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (2, N'Trần Thị Mai', '1999-07-21', N'Nữ', '0905000002', N'12 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000002', '2022-02-01', 2, 'nv02', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (3, N'Lê Thị Hoa', '2000-01-15', N'Nữ', '0905000003', N'13 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000003', '2022-03-01', 2, 'nv03', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (4, N'Phạm Quốc Bảo', '2003-05-30', N'Nam', '0905000004', N'14 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000004', '2022-04-01', 3, 'nv04', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (5, N'Hoàng Thị Lan', '2002-11-02', N'Nữ', '0905000005', N'15 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000005', '2022-05-01', 3, 'nv05', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (6, N'Võ Minh Tuấn', '1997-09-09', N'Nam', '0905000006', N'16 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000006', '2022-06-01', 4, 'nv06', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (7, N'Đặng Văn Khoa', '1998-12-25', N'Nam', '0905000007', N'17 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000007', '2022-07-01', 4, 'nv07', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (8, N'Bùi Thị Thu', '1995-04-18', N'Nữ', '0905000008', N'18 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000008', '2022-08-01', 5, 'nv08', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (9, N'Nguyễn Hữu Phúc', '2001-08-08', N'Nam', '0905000009', N'19 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000009', '2022-09-01', 6, 'nv09', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (10, N'Trương Văn Long', '2000-02-14', N'Nam', '0905000010', N'20 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000010', '2022-01-01', 6, 'nv10', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (11, N'Lê Văn Nam', '1985-06-06', N'Nam', '0905000011', N'21 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000011', '2022-02-01', 7, 'nv11', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đang làm việc'),
  (12, N'Phan Thị Ngọc', '1999-10-10', N'Nữ', '0905000012', N'22 Lê Lợi, phường Vĩnh Ninh, thành phố Huế', '046090000012', '2022-03-01', 2, 'nv12', '707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da', N'Đã nghỉ việc');
SET IDENTITY_INSERT NHANVIEN OFF;

-- CA_LAMVIEC (2 bản ghi)
SET IDENTITY_INSERT CA_LAMVIEC ON;
INSERT INTO CA_LAMVIEC (MaCa, TenCa, GioBatDau, GioKetThuc) VALUES
  (1, N'Ca sáng', '08:00:00', '14:00:00'),
  (2, N'Ca chiều', '14:00:00', '22:00:00');
SET IDENTITY_INSERT CA_LAMVIEC OFF;

-- PHANCONG_CA (12 bản ghi)
SET IDENTITY_INSERT PHANCONG_CA ON;
INSERT INTO PHANCONG_CA (MaPhanCong, MaNhanVien, MaCa, NgayLam, LaTruongCa) VALUES
  (1, 2, 1, '2026-11-23', 1),
  (2, 4, 1, '2026-11-23', 0),
  (3, 6, 1, '2026-11-23', 0),
  (4, 3, 2, '2026-11-23', 1),
  (5, 5, 2, '2026-11-23', 0),
  (6, 7, 2, '2026-11-23', 0),
  (7, 2, 1, '2026-11-24', 1),
  (8, 4, 1, '2026-11-24', 0),
  (9, 3, 2, '2026-11-24', 1),
  (10, 6, 2, '2026-11-24', 0),
  (11, 9, 1, '2026-11-23', 0),
  (12, 10, 2, '2026-11-24', 0);
SET IDENTITY_INSERT PHANCONG_CA OFF;

-- BANGIAO_CA (4 bản ghi)
SET IDENTITY_INSERT BANGIAO_CA ON;
INSERT INTO BANGIAO_CA (MaBanGiao, MaPhanCong, MaNhanVienNhan, ThoiGianBanGiao, TongThuHeThong, TienMatThucTe, GhiChu) VALUES
  (1, 1, 3, '2026-11-23T14:00:00', 591062, 133950, NULL),
  (2, 4, 1, '2026-11-23T22:00:00', 645650, 49000, N'Thiếu 15.000đ do thối nhầm tiền lẻ, đã giải trình'),
  (3, 7, 3, '2026-11-24T14:00:00', 363300, 75600, NULL),
  (4, 9, 1, '2026-11-24T22:00:00', 282000, 96000, NULL);
SET IDENTITY_INSERT BANGIAO_CA OFF;

-- HANGTHANHVIEN (4 bản ghi)
SET IDENTITY_INSERT HANGTHANHVIEN ON;
INSERT INTO HANGTHANHVIEN (MaHang, TenHang, DiemToiThieu, TyLeUuDai) VALUES
  (1, N'Thường', 0, 0),
  (2, N'Bạc', 500, 3),
  (3, N'Vàng', 1500, 5),
  (4, N'Bạch Kim', 3000, 10);
SET IDENTITY_INSERT HANGTHANHVIEN OFF;

-- KHACHHANG (12 bản ghi)
SET IDENTITY_INSERT KHACHHANG ON;
INSERT INTO KHACHHANG (MaKhachHang, HoTen, SoDienThoai, Email, NgayTao) VALUES
  (1, N'Nguyễn Thị Thanh', '0912000001', 'thanh.nguyen@mail.vn', '2026-08-01T09:00:00'),
  (2, N'Trần Văn Đức', '0912000002', 'duc.tran@mail.vn', '2026-09-02T09:00:00'),
  (3, N'Lê Thị Hạnh', '0912000003', NULL, '2026-10-03T09:00:00'),
  (4, N'Phạm Minh Châu', '0912000004', 'chau.pham@mail.vn', '2026-08-04T09:00:00'),
  (5, N'Hoàng Văn Sơn', '0912000005', NULL, '2026-09-05T09:00:00'),
  (6, N'Đỗ Thị Yến', '0912000006', 'yen.do@mail.vn', '2026-10-06T09:00:00'),
  (7, N'Võ Quang Huy', '0912000007', 'huy.vo@mail.vn', '2026-08-07T09:00:00'),
  (8, N'Bùi Thị Kim', '0912000008', NULL, '2026-09-08T09:00:00'),
  (9, N'Đinh Văn Tài', '0912000009', 'tai.dinh@mail.vn', '2026-10-09T09:00:00'),
  (10, N'Nguyễn Thị Lan Anh', '0912000010', 'lananh@mail.vn', '2026-08-10T09:00:00'),
  (11, N'Trương Quốc Việt', '0912000011', NULL, '2026-09-11T09:00:00'),
  (12, N'Lý Thị Bích', '0912000012', 'bich.ly@mail.vn', '2026-10-12T09:00:00');
SET IDENTITY_INSERT KHACHHANG OFF;

-- DIACHI_KH (10 bản ghi)
SET IDENTITY_INSERT DIACHI_KH ON;
INSERT INTO DIACHI_KH (MaDiaChi, MaKhachHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiChiTiet, GhiChuDuongDi, LaMacDinh) VALUES
  (1, 1, N'Nguyễn Thị Thanh', '0912000001', N'Số 5 Lê Lợi, thành phố Huế', N'Gần ngã tư, cổng màu xanh', 1),
  (2, 2, N'Trần Văn Đức', '0912000002', N'Số 8 Hùng Vương, thành phố Huế', NULL, 1),
  (3, 3, N'Lê Thị Hạnh', '0912000003', N'Số 11 Trần Hưng Đạo, thành phố Huế', NULL, 1),
  (4, 4, N'Phạm Minh Châu', '0912000004', N'Số 14 Phạm Văn Đồng, thành phố Huế', N'Gần ngã tư, cổng màu xanh', 1),
  (5, 5, N'Hoàng Văn Sơn', '0912000005', N'Số 17 Nguyễn Huệ, thành phố Huế', NULL, 1),
  (6, 6, N'Đỗ Thị Yến', '0912000006', N'Số 20 Bến Nghé, thành phố Huế', NULL, 1),
  (7, 7, N'Võ Quang Huy', '0912000007', N'Số 23 Điện Biên Phủ, thành phố Huế', N'Gần ngã tư, cổng màu xanh', 1),
  (8, 8, N'Bùi Thị Kim', '0912000008', N'Số 26 Hà Nội, thành phố Huế', NULL, 1),
  (9, 9, N'Đinh Văn Tài', '0912000009', N'Số 29 Đống Đa, thành phố Huế', NULL, 1),
  (10, 10, N'Nguyễn Thị Lan Anh', '0912000010', N'Số 32 Lý Thường Kiệt, thành phố Huế', N'Gần ngã tư, cổng màu xanh', 1);
SET IDENTITY_INSERT DIACHI_KH OFF;

-- THETHANHVIEN (10 bản ghi)
SET IDENTITY_INSERT THETHANHVIEN ON;
INSERT INTO THETHANHVIEN (MaThe, MaKhachHang, MaHang, DiemTichLuy, NgayDangKy, NgayXetHangTiepTheo, TrangThai) VALUES
  (1, 1, 3, 1933, '2026-02-11', '2027-01-01', N'Đang hoạt động'),
  (2, 2, 2, 795, '2026-03-12', '2027-01-01', N'Đang hoạt động'),
  (3, 3, 1, 353, '2026-04-13', '2027-01-01', N'Đang hoạt động'),
  (4, 4, 1, 80, '2026-05-14', '2027-01-01', N'Đang hoạt động'),
  (5, 5, 2, 917, '2026-06-15', '2027-01-01', N'Đang hoạt động'),
  (6, 6, 1, 334, '2026-07-16', '2027-01-01', N'Đang hoạt động'),
  (7, 7, 4, 3175, '2026-08-17', '2027-01-01', N'Đang hoạt động'),
  (8, 8, 1, 276, '2026-09-18', '2027-01-01', N'Đang hoạt động'),
  (9, 9, 2, 520, '2026-01-10', '2027-01-01', N'Đang hoạt động'),
  (10, 10, 1, 15, '2026-02-11', '2027-01-01', N'Đang hoạt động');
SET IDENTITY_INSERT THETHANHVIEN OFF;

-- LOAISP (7 bản ghi)
SET IDENTITY_INSERT LOAISP ON;
INSERT INTO LOAISP (MaLoaiSP, TenLoaiSP, MoTa) VALUES
  (1, N'Gà rán', N'Các món gà giòn, gà sốt cay'),
  (2, N'Mì Ý', N'Mì Ý sốt bò bằm, sốt kem'),
  (3, N'Cơm', N'Cơm kèm gà'),
  (4, N'Hamburger', N'Burger gà, bò, tôm'),
  (5, N'Khoai tây chiên', N'Khoai tây chiên các cỡ'),
  (6, N'Đồ uống', N'Nước ngọt, trà, nước suối'),
  (7, N'Kem', N'Kem ốc quế, kem sundae');
SET IDENTITY_INSERT LOAISP OFF;

-- SANPHAM (20 bản ghi)
SET IDENTITY_INSERT SANPHAM ON;
INSERT INTO SANPHAM (MaSP, TenSP, MaLoaiSP, DonViTinh, DonGia, MoTa, HinhAnh, TrangThai) VALUES
  (1, N'Gà giòn vui vẻ (1 miếng)', 1, N'miếng', 39000, N'Món trong thực đơn của cửa hàng', '/images/sp01.jpg', N'Đang bán'),
  (2, N'Gà sốt cay (1 miếng)', 1, N'miếng', 42000, N'Món trong thực đơn của cửa hàng', '/images/sp02.jpg', N'Đang bán'),
  (3, N'Gà giòn vui vẻ (3 miếng)', 1, N'phần', 105000, N'Món trong thực đơn của cửa hàng', '/images/sp03.jpg', N'Đang bán'),
  (4, N'Mì Ý sốt bò bằm', 2, N'phần', 39000, N'Món trong thực đơn của cửa hàng', '/images/sp04.jpg', N'Đang bán'),
  (5, N'Mì Ý sốt kem', 2, N'phần', 45000, N'Món trong thực đơn của cửa hàng', '/images/sp05.jpg', N'Đang bán'),
  (6, N'Cơm gà giòn', 3, N'phần', 52000, N'Món trong thực đơn của cửa hàng', '/images/sp06.jpg', N'Đang bán'),
  (7, N'Cơm gà sốt cay', 3, N'phần', 55000, N'Món trong thực đơn của cửa hàng', '/images/sp07.jpg', N'Đang bán'),
  (8, N'Burger gà giòn', 4, N'cái', 45000, N'Món trong thực đơn của cửa hàng', '/images/sp08.jpg', N'Đang bán'),
  (9, N'Burger bò phô mai', 4, N'cái', 59000, N'Món trong thực đơn của cửa hàng', '/images/sp09.jpg', N'Đang bán'),
  (10, N'Burger tôm', 4, N'cái', 52000, N'Món trong thực đơn của cửa hàng', '/images/sp10.jpg', N'Đang bán'),
  (11, N'Khoai tây chiên (vừa)', 5, N'phần', 25000, N'Món trong thực đơn của cửa hàng', '/images/sp11.jpg', N'Đang bán'),
  (12, N'Khoai tây chiên (lớn)', 5, N'phần', 32000, N'Món trong thực đơn của cửa hàng', '/images/sp12.jpg', N'Đang bán'),
  (13, N'Pepsi (vừa)', 6, N'ly', 19000, N'Món trong thực đơn của cửa hàng', '/images/sp13.jpg', N'Đang bán'),
  (14, N'Pepsi (lớn)', 6, N'ly', 24000, N'Món trong thực đơn của cửa hàng', '/images/sp14.jpg', N'Đang bán'),
  (15, N'Trà đào', 6, N'ly', 29000, N'Món trong thực đơn của cửa hàng', '/images/sp15.jpg', N'Đang bán'),
  (16, N'Nước suối', 6, N'chai', 12000, N'Món trong thực đơn của cửa hàng', '/images/sp16.jpg', N'Đang bán'),
  (17, N'Kem ốc quế', 7, N'cái', 12000, N'Món trong thực đơn của cửa hàng', '/images/sp17.jpg', N'Đang bán'),
  (18, N'Kem sundae dâu', 7, N'ly', 22000, N'Món trong thực đơn của cửa hàng', '/images/sp18.jpg', N'Đang bán'),
  (19, N'Cánh gà BBQ (3 miếng)', 1, N'phần', 48000, N'Món trong thực đơn của cửa hàng', '/images/sp19.jpg', N'Đang bán'),
  (20, N'Gà viên popcorn', 1, N'phần', 38000, N'Món trong thực đơn của cửa hàng', '/images/sp20.jpg', N'Ngừng bán');
SET IDENTITY_INSERT SANPHAM OFF;

-- COMBO (6 bản ghi)
SET IDENTITY_INSERT COMBO ON;
INSERT INTO COMBO (MaCombo, TenCombo, GiaCombo, MoTa, HinhAnh, TrangThai) VALUES
  (1, N'Combo Gà 2 miếng + Nước', 89000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb01.jpg', N'Đang bán'),
  (2, N'Combo Mì Ý + Gà + Nước', 92000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb02.jpg', N'Đang bán'),
  (3, N'Combo Burger + Khoai + Nước', 79000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb03.jpg', N'Đang bán'),
  (4, N'Combo Cơm gà + Nước', 62000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb04.jpg', N'Đang bán'),
  (5, N'Combo Gia đình (6 gà, 2 khoai, 4 nước)', 329000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb05.jpg', N'Đang bán'),
  (6, N'Combo Mùa hè (2 kem + 2 trà đào)', 79000, N'Combo ưu đãi, giá thấp hơn tổng giá bán lẻ', '/images/cb06.jpg', N'Ngừng bán');
SET IDENTITY_INSERT COMBO OFF;

-- CT_COMBO (15 bản ghi)
INSERT INTO CT_COMBO (MaCombo, MaSP, SoLuong) VALUES
  (1, 1, 2),
  (1, 13, 1),
  (2, 4, 1),
  (2, 1, 1),
  (2, 13, 1),
  (3, 8, 1),
  (3, 11, 1),
  (3, 13, 1),
  (4, 6, 1),
  (4, 13, 1),
  (5, 1, 6),
  (5, 12, 2),
  (5, 14, 4),
  (6, 18, 2),
  (6, 15, 2);

-- KHUYENMAI (5 bản ghi)
SET IDENTITY_INSERT KHUYENMAI ON;
INSERT INTO KHUYENMAI (MaKM, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa, NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai) VALUES
  (1, N'Giảm 15% cho hóa đơn từ 100.000đ (tối đa 50.000đ)', N'Giảm giá hóa đơn', 15, N'%', 100000, 50000, '2026-11-01', '2026-12-31', 1, N'Đang diễn ra'),
  (2, N'Giảm 10.000đ cho hóa đơn từ 150.000đ', N'Giảm giá hóa đơn', 10000, N'VNĐ', 150000, NULL, '2026-11-15', '2026-12-15', 1, N'Đang diễn ra'),
  (3, N'Mua combo gà tặng kem sundae', N'Tặng sản phẩm', 100, N'%', NULL, NULL, '2026-11-20', '2026-12-20', 1, N'Đang diễn ra'),
  (4, N'Tích điểm gấp đôi cuối tuần', N'Tích điểm gấp đôi', 2, N'Điểm', NULL, NULL, '2026-11-01', '2026-12-31', 1, N'Đang diễn ra'),
  (5, N'Giảm 20% Burger bò phô mai', N'Giảm giá món/combo', 20, N'%', NULL, 30000, '2026-10-01', '2026-10-31', 1, N'Đã kết thúc');
SET IDENTITY_INSERT KHUYENMAI OFF;

-- CT_KHUYENMAI (5 bản ghi)
SET IDENTITY_INSERT CT_KHUYENMAI ON;
INSERT INTO CT_KHUYENMAI (MaCTKM, MaKM, MaSP, MaCombo, LaQuaTang) VALUES
  (1, 3, NULL, 1, 0),
  (2, 3, NULL, 2, 0),
  (3, 3, 18, NULL, 1),
  (4, 5, 9, NULL, 0),
  (5, 3, NULL, 5, 0);
SET IDENTITY_INSERT CT_KHUYENMAI OFF;

-- KENHDATHANG (5 bản ghi)
SET IDENTITY_INSERT KENHDATHANG ON;
INSERT INTO KENHDATHANG (MaKenh, TenKenh, LaDoiTac, MoTa) VALUES
  (1, N'Tại quầy', 0, N'Khách gọi món trực tiếp'),
  (2, N'Website', 0, N'Đặt hàng trên website của cửa hàng'),
  (3, N'Ứng dụng Jollibee', 0, N'Đặt qua ứng dụng chính hãng'),
  (4, N'GrabFood', 1, N'Nền tảng đối tác, đối soát cuối ngày'),
  (5, N'ShopeeFood', 1, N'Nền tảng đối tác, đối soát cuối ngày');
SET IDENTITY_INSERT KENHDATHANG OFF;

-- DONHANG (15 bản ghi)
SET IDENTITY_INSERT DONHANG ON;
INSERT INTO DONHANG (MaDonHang, MaKhachHang, MaNhanVien, MaKenh, NgayDat, LoaiPhucVu, SoBan, SoThuTuMangDi, TrangThaiDon, GhiChu) VALUES
  (1, 1, 2, 1, '2026-11-23T08:45:00', N'Ăn tại quán', 5, NULL, N'Đã phục vụ/Đã giao', NULL),
  (2, NULL, 2, 1, '2026-11-23T09:10:00', N'Mang đi', NULL, 101, N'Đã phục vụ/Đã giao', N'Khách đợi tại quầy'),
  (3, 2, 2, 1, '2026-11-23T11:30:00', N'Ăn tại quán', 8, NULL, N'Đã phục vụ/Đã giao', NULL),
  (4, 3, 3, 3, '2026-11-23T12:15:00', N'Giao hàng tận nơi', NULL, NULL, N'Đã phục vụ/Đã giao', NULL),
  (5, NULL, 3, 1, '2026-11-23T15:20:00', N'Mang đi', NULL, 102, N'Đã phục vụ/Đã giao', NULL),
  (6, 4, 3, 4, '2026-11-23T18:40:00', N'Giao hàng tận nơi', NULL, NULL, N'Đã phục vụ/Đã giao', NULL),
  (7, 5, 3, 1, '2026-11-23T19:05:00', N'Ăn tại quán', 3, NULL, N'Đã phục vụ/Đã giao', NULL),
  (8, NULL, 3, 1, '2026-11-23T20:10:00', N'Mang đi', NULL, 103, N'Đã hủy', NULL),
  (9, 6, 2, 2, '2026-11-24T09:30:00', N'Giao hàng tận nơi', NULL, NULL, N'Đã phục vụ/Đã giao', NULL),
  (10, 7, 2, 1, '2026-11-24T11:50:00', N'Ăn tại quán', 2, NULL, N'Đã phục vụ/Đã giao', NULL),
  (11, 1, 2, 5, '2026-11-24T12:20:00', N'Giao hàng tận nơi', NULL, NULL, N'Đã phục vụ/Đã giao', NULL),
  (12, NULL, 3, 1, '2026-11-24T16:00:00', N'Mang đi', NULL, 104, N'Đã phục vụ/Đã giao', NULL),
  (13, 8, 3, 1, '2026-11-24T18:15:00', N'Ăn tại quán', 6, NULL, N'Đã phục vụ/Đã giao', NULL),
  (14, 9, 3, 3, '2026-11-24T19:30:00', N'Giao hàng tận nơi', NULL, NULL, N'Đang chế biến', NULL),
  (15, 10, 2, 1, '2026-11-25T08:50:00', N'Ăn tại quán', 1, NULL, N'Chờ xác nhận', NULL);
SET IDENTITY_INSERT DONHANG OFF;

-- CT_DONHANG (33 bản ghi)
INSERT INTO CT_DONHANG (MaDonHang, STT, MaSP, MaCombo, SoLuong, DonGiaBan, GhiChuMon) VALUES
  (1, 1, 1, NULL, 2, 39000, NULL),
  (1, 2, 11, NULL, 1, 25000, NULL),
  (1, 3, 13, NULL, 2, 19000, NULL),
  (2, 1, NULL, 3, 1, 79000, NULL),
  (3, 1, 6, NULL, 2, 52000, NULL),
  (3, 2, 14, NULL, 2, 24000, NULL),
  (3, 3, 17, NULL, 2, 12000, NULL),
  (4, 1, NULL, 1, 2, 89000, NULL),
  (4, 2, 11, NULL, 2, 25000, NULL),
  (5, 1, 8, NULL, 1, 45000, NULL),
  (5, 2, 13, NULL, 1, 19000, N'Không đá'),
  (6, 1, NULL, 5, 1, 329000, NULL),
  (7, 1, 4, NULL, 2, 39000, NULL),
  (7, 2, 3, NULL, 1, 105000, NULL),
  (7, 3, 14, NULL, 3, 24000, NULL),
  (8, 1, 9, NULL, 1, 59000, NULL),
  (9, 1, NULL, 2, 1, 92000, NULL),
  (9, 2, 18, NULL, 1, 22000, NULL),
  (10, 1, 7, NULL, 1, 55000, N'Ít cay'),
  (10, 2, 15, NULL, 1, 29000, NULL),
  (11, 1, NULL, 4, 2, 62000, NULL),
  (11, 2, 12, NULL, 1, 32000, NULL),
  (12, 1, 2, NULL, 2, 42000, N'Ít cay'),
  (12, 2, 16, NULL, 1, 12000, NULL),
  (13, 1, 10, NULL, 2, 52000, NULL),
  (13, 2, 12, NULL, 1, 32000, NULL),
  (13, 3, 13, NULL, 2, 19000, N'Ít đá'),
  (13, 4, 17, NULL, 1, 12000, NULL),
  (14, 1, NULL, 1, 1, 89000, NULL),
  (14, 2, 19, NULL, 1, 48000, NULL),
  (15, 1, 1, NULL, 1, 39000, NULL),
  (15, 2, 5, NULL, 1, 45000, NULL),
  (15, 3, 14, NULL, 1, 24000, NULL);

-- NHATKY_DONHANG (10 bản ghi)
SET IDENTITY_INSERT NHATKY_DONHANG ON;
INSERT INTO NHATKY_DONHANG (MaNhatKy, MaDonHang, LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, ThoiGian, MaNhanVienThucHien, MaNhanVienDuyet) VALUES
  (1, 1, N'Chuyển trạng thái', N'Chờ xác nhận', N'Đã xác nhận', NULL, '2026-11-23T08:46:00', 2, NULL),
  (2, 1, N'Chuyển trạng thái', N'Đã xác nhận', N'Đang chế biến', NULL, '2026-11-23T08:47:00', 2, NULL),
  (3, 3, N'Thêm món', N'2 Cơm gà giòn, 2 Pepsi (lớn)', N'Thêm 2 Kem ốc quế', N'Khách gọi thêm sau khi đã vào bếp', '2026-11-23T11:40:00', 2, 1),
  (4, 4, N'Đổi địa chỉ', N'Số 14 Hùng Vương', N'Số 17 Hùng Vương', N'Khách đổi địa chỉ nhận hàng', '2026-11-23T12:20:00', 3, 1),
  (5, 8, N'Hủy đơn', N'Chờ xác nhận', N'Đã hủy', N'Khách đổi ý, chưa vào bếp', '2026-11-23T20:12:00', 3, 1),
  (6, 6, N'Chuyển trạng thái', N'Đang chế biến', N'Sẵn sàng phục vụ/giao', NULL, '2026-11-23T18:58:00', 3, NULL),
  (7, 9, N'Chuyển trạng thái', N'Chờ xác nhận', N'Đã xác nhận', NULL, '2026-11-24T09:31:00', 2, NULL),
  (8, 14, N'Chuyển trạng thái', N'Đã xác nhận', N'Đang chế biến', NULL, '2026-11-24T19:32:00', 3, NULL),
  (9, 11, N'Giảm/đổi món', N'1 Combo Cơm gà + Nước', N'2 Combo Cơm gà + Nước', N'Khách thêm 1 combo trước khi vào bếp', '2026-11-24T12:24:00', 2, 1),
  (10, 13, N'Chuyển trạng thái', N'Sẵn sàng phục vụ/giao', N'Đã phục vụ/Đã giao', NULL, '2026-11-24T18:35:00', 3, NULL);
SET IDENTITY_INSERT NHATKY_DONHANG OFF;

-- GIAOHANG (5 bản ghi)
INSERT INTO GIAOHANG (MaDonHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiGiao, GhiChuDuongDi, PhiGiaoHang, ThoiGianHenGiao, MaNhanVienGiao, ThoiGianGiaoThucTe) VALUES
  (4, N'Lê Thị Hạnh', '0912000003', N'Số 11 Trần Hưng Đạo, thành phố Huế', NULL, 15000, '2026-11-23T13:00:00', 9, '2026-11-23T12:55:00'),
  (6, N'Phạm Minh Châu', '0912000004', N'Số 14 Phạm Văn Đồng, thành phố Huế', NULL, 15000, '2026-11-23T19:25:00', NULL, '2026-11-23T19:20:00'),
  (9, N'Đỗ Thị Yến', '0912000006', N'Số 20 Bến Nghé, thành phố Huế', NULL, 20000, '2026-11-24T10:15:00', 9, '2026-11-24T10:10:00'),
  (11, N'Nguyễn Thị Thanh', '0912000001', N'Số 5 Lê Lợi, thành phố Huế', NULL, 15000, '2026-11-24T13:05:00', NULL, '2026-11-24T13:00:00'),
  (14, N'Đinh Văn Tài', '0912000009', N'Số 29 Đống Đa, thành phố Huế', NULL, 15000, '2026-11-24T20:15:00', 10, NULL);

-- HOADON (12 bản ghi)
SET IDENTITY_INSERT HOADON ON;
INSERT INTO HOADON (MaHoaDon, MaDonHang, MaNhanVienLap, MaKM, NgayLap, TongTienHang, TienGiamGia, PhiGiaoHang) VALUES
  (1, 1, 2, NULL, '2026-11-23T09:05:00', 141000, 7050, 0),
  (2, 2, 2, NULL, '2026-11-23T09:30:00', 79000, 0, 0),
  (3, 3, 2, 1, '2026-11-23T11:50:00', 176000, 30888, 0),
  (4, 4, 3, 2, '2026-11-23T12:35:00', 228000, 10000, 15000),
  (5, 5, 3, NULL, '2026-11-23T15:40:00', 64000, 0, 0),
  (6, 6, 3, NULL, '2026-11-23T19:00:00', 329000, 0, 15000),
  (7, 7, 3, 2, '2026-11-23T19:25:00', 255000, 17350, 0),
  (8, 9, 2, NULL, '2026-11-24T09:50:00', 114000, 0, 20000),
  (9, 10, 2, NULL, '2026-11-24T12:10:00', 84000, 8400, 0),
  (10, 11, 2, 2, '2026-11-24T12:40:00', 156000, 17300, 15000),
  (11, 12, 3, NULL, '2026-11-24T16:20:00', 96000, 0, 0),
  (12, 13, 3, NULL, '2026-11-24T18:35:00', 186000, 0, 0);
SET IDENTITY_INSERT HOADON OFF;

-- THANHTOAN (12 bản ghi)
SET IDENTITY_INSERT THANHTOAN ON;
INSERT INTO THANHTOAN (MaThanhToan, MaHoaDon, PhuongThuc, SoTien, ThoiGian, MaThamChieu, TrangThai) VALUES
  (1, 1, N'Tiền mặt', 133950, '2026-11-23T09:06:00', NULL, N'Thành công'),
  (2, 2, N'Quét mã QR', 79000, '2026-11-23T09:31:00', 'QR2611230001', N'Thành công'),
  (3, 3, N'Thẻ ngân hàng', 145112, '2026-11-23T11:51:00', 'POS2611230011', N'Thành công'),
  (4, 4, N'Ví điện tử', 233000, '2026-11-23T12:36:00', 'MOMO8841201', N'Thành công'),
  (5, 5, N'Tiền mặt', 64000, '2026-11-23T15:41:00', NULL, N'Thành công'),
  (6, 6, N'Qua nền tảng đối tác', 344000, '2026-11-23T19:01:00', 'GRAB-5521908', N'Chờ đối soát'),
  (7, 7, N'Quét mã QR', 237650, '2026-11-23T19:26:00', 'QR2611231907', N'Thành công'),
  (8, 8, N'Ví điện tử', 134000, '2026-11-24T09:51:00', 'ZLP7712093', N'Thành công'),
  (9, 9, N'Tiền mặt', 75600, '2026-11-24T12:11:00', NULL, N'Thành công'),
  (10, 10, N'Qua nền tảng đối tác', 153700, '2026-11-24T12:41:00', 'SPF-3390117', N'Chờ đối soát'),
  (11, 11, N'Tiền mặt', 96000, '2026-11-24T16:21:00', NULL, N'Thành công'),
  (12, 12, N'Thẻ ngân hàng', 186000, '2026-11-24T18:36:00', 'POS2611241816', N'Thành công');
SET IDENTITY_INSERT THANHTOAN OFF;

-- LICHSU_DIEM (19 bản ghi)
SET IDENTITY_INSERT LICHSU_DIEM ON;
INSERT INTO LICHSU_DIEM (MaGDDiem, MaThe, MaHoaDon, SoDiem, LyDo, ThoiGian, NgayHetHan) VALUES
  (1, 1, NULL, 1800, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (2, 2, NULL, 650, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (3, 3, NULL, 120, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (4, 4, NULL, 80, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (5, 5, NULL, 700, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (6, 6, NULL, 200, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (7, 7, NULL, 3200, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (8, 8, NULL, 90, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (9, 9, NULL, 520, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (10, 10, NULL, 15, N'Điều chỉnh', '2026-11-01T08:00:00', NULL),
  (11, 1, 1, 133, N'Tích điểm', '2026-11-23T09:07:00', '2028-11-22'),
  (12, 2, 3, 145, N'Tích điểm', '2026-11-23T11:52:00', '2028-11-22'),
  (13, 3, 4, 233, N'Tích điểm', '2026-11-23T12:37:00', '2028-11-22'),
  (14, 5, 7, 237, N'Tích điểm', '2026-11-23T19:27:00', '2028-11-22'),
  (15, 6, 8, 134, N'Tích điểm', '2026-11-24T09:52:00', '2028-11-23'),
  (16, 7, 9, 75, N'Tích điểm', '2026-11-24T12:12:00', '2028-11-23'),
  (17, 8, 12, 186, N'Tích điểm', '2026-11-24T18:37:00', '2028-11-23'),
  (18, 7, NULL, -100, N'Đổi ưu đãi', '2026-11-22T10:00:00', NULL),
  (19, 5, NULL, -20, N'Hết hạn', '2026-11-24T00:00:00', NULL);
SET IDENTITY_INSERT LICHSU_DIEM OFF;

-- PHANHOI (8 bản ghi)
SET IDENTITY_INSERT PHANHOI ON;
INSERT INTO PHANHOI (MaPhanHoi, MaKhachHang, MaDonHang, MaNhanVienXuLy, KenhTiepNhan, LoaiPhanHoi, NoiDung, ThoiGianTiepNhan, TrangThaiXuLy, KetQuaXuLy, ThoiGianXuLy) VALUES
  (1, 4, 6, 1, N'Facebook', N'Khiếu nại', N'Đơn giao trễ khoảng 30 phút, gà đã nguội.', '2026-11-24T10:00:00', N'Đã xử lý', N'Xin lỗi khách, giao bù 1 phần khoai tây chiên', '2026-11-24T14:00:00'),
  (2, 2, 3, 1, N'Trực tiếp tại quầy', N'Góp ý', N'Mong cửa hàng bổ sung thêm vị gà sốt mới.', '2026-11-23T12:30:00', N'Đã xử lý', N'Ghi nhận, chuyển bộ phận thực đơn', '2026-11-23T15:00:00'),
  (3, NULL, NULL, 1, N'Hotline', N'Đánh giá', N'Nhân viên phục vụ thân thiện, quán sạch sẽ.', '2026-11-24T09:00:00', N'Đã xử lý', N'Ghi nhận và chuyển lời khen đến nhân viên', '2026-11-24T09:30:00'),
  (4, 7, 10, 1, N'Zalo', N'Khiếu nại', N'Đơn thiếu 1 ly nước.', '2026-11-24T12:30:00', N'Đang xử lý', NULL, NULL),
  (5, 1, 11, 1, N'Call Center', N'Khiếu nại', N'Nhận sai món so với đơn đã đặt.', '2026-11-24T13:10:00', N'Đã xử lý', N'Hoàn tiền phần chênh lệch cho khách', '2026-11-24T15:30:00'),
  (6, 9, 14, NULL, N'Zalo', N'Góp ý', N'Mong có thông báo khi đơn được giao đi.', '2026-11-24T20:00:00', N'Mới tiếp nhận', NULL, NULL),
  (7, 5, 7, 1, N'Facebook', N'Đánh giá', N'Món ăn ngon, lên món nhanh.', '2026-11-24T08:00:00', N'Đã xử lý', N'Ghi nhận phản hồi tích cực', '2026-11-24T08:30:00'),
  (8, NULL, 12, 1, N'Hotline', N'Khiếu nại', N'Hóa đơn in sai số lượng khoai tây chiên.', '2026-11-25T08:00:00', N'Đang xử lý', NULL, NULL);
SET IDENTITY_INSERT PHANHOI OFF;

-- NGUYENLIEU (12 bản ghi)
SET IDENTITY_INSERT NGUYENLIEU ON;
INSERT INTO NGUYENLIEU (MaNL, TenNL, NhomNL, DonViTinh, TonToiThieu, GhiChuBaoQuan) VALUES
  (1, N'Thịt gà đông lạnh', N'Thực phẩm đông lạnh', N'kg', 20, N'Bảo quản -18°C'),
  (2, N'Bột chiên giòn', N'Nguyên liệu chế biến', N'kg', 10, N'Nơi khô ráo'),
  (3, N'Khoai tây cắt sợi đông lạnh', N'Thực phẩm đông lạnh', N'kg', 15, N'Bảo quản -18°C'),
  (4, N'Mì Ý khô', N'Nguyên liệu chế biến', N'kg', 8, N'Nơi khô ráo'),
  (5, N'Sốt bò bằm', N'Nguyên liệu chế biến', N'kg', 6, N'Bảo quản 0-4°C'),
  (6, N'Gạo', N'Nguyên liệu chế biến', N'kg', 20, N'Nơi khô ráo'),
  (7, N'Bánh burger', N'Nguyên liệu chế biến', N'cái', 80, N'Nhiệt độ phòng, dùng nhanh'),
  (8, N'Thịt bò xay đông lạnh', N'Thực phẩm đông lạnh', N'kg', 10, N'Bảo quản -18°C'),
  (9, N'Si-rô nước ngọt', N'Đồ uống', N'bình', 3, N'Tránh ánh nắng'),
  (10, N'Hộp giấy đựng gà', N'Đóng gói', N'cái', 200, NULL),
  (11, N'Ly giấy', N'Đóng gói', N'cái', 300, NULL),
  (12, N'Kem tươi', N'Nguyên liệu chế biến', N'lít', 10, N'Bảo quản 0-4°C');
SET IDENTITY_INSERT NGUYENLIEU OFF;

-- NCC (5 bản ghi)
SET IDENTITY_INSERT NCC ON;
INSERT INTO NCC (MaNCC, TenNCC, DiaChi, SoDienThoai, NguoiLienHe, DieuKhoanThanhToan, GhiChu) VALUES
  (1, N'Công ty Thực phẩm Đông lạnh Việt Phát', N'12 Nguyễn Sinh Cung, Huế', '0234111001', N'Ông Lê Văn Phát', N'Thanh toán 15 ngày', NULL),
  (2, N'Công ty Bột mì và Gia vị An Khang', N'45 Hà Huy Tập, Huế', '0234111002', N'Bà Trần Thị Khang', N'Thanh toán 30 ngày', NULL),
  (3, N'Công ty Nước giải khát Miền Trung', N'88 Bạch Đằng, Đà Nẵng', '0236111003', N'Ông Phạm Trung', N'Thanh toán 30 ngày', NULL),
  (4, N'Công ty Bao bì Thanh Bình', N'7 Lý Thái Tổ, Huế', '0234111004', N'Bà Nguyễn Bình', N'Thanh toán ngay', NULL),
  (5, N'Công ty Gạo và Nông sản Hương Giang', N'21 Chi Lăng, Huế', '0234111005', N'Ông Hồ Giang', N'Thanh toán 15 ngày', NULL);
SET IDENTITY_INSERT NCC OFF;

-- CUNG_CAP (13 bản ghi)
INSERT INTO CUNG_CAP (MaNCC, MaNL, GiaThamKhao, LaNCCChinh, HopDongTuNgay, HopDongDenNgay) VALUES
  (1, 1, 115000, 1, '2026-01-01', '2026-12-31'),
  (1, 3, 42000, 1, '2026-01-01', '2026-12-31'),
  (1, 8, 190000, 1, '2026-01-01', '2026-12-31'),
  (2, 2, 38000, 1, '2026-01-01', '2026-12-31'),
  (2, 4, 32000, 1, '2026-01-01', '2026-12-31'),
  (2, 5, 95000, 1, '2026-01-01', '2026-12-31'),
  (2, 7, 3500, 1, '2026-01-01', '2026-12-31'),
  (3, 9, 450000, 1, '2026-01-01', '2026-12-31'),
  (3, 12, 48000, 1, '2026-01-01', '2026-12-31'),
  (4, 10, 1200, 1, '2026-01-01', '2026-12-31'),
  (4, 11, 900, 1, '2026-01-01', '2026-12-31'),
  (5, 6, 18000, 1, '2026-01-01', '2026-12-31'),
  (2, 6, 19000, 0, '2026-06-01', '2026-12-31');

-- CONGTHUC (33 bản ghi)
INSERT INTO CONGTHUC (MaSP, MaNL, DinhMuc) VALUES
  (1, 1, 0.15),
  (1, 2, 0.03),
  (1, 10, 1),
  (2, 1, 0.15),
  (2, 2, 0.03),
  (2, 10, 1),
  (3, 1, 0.45),
  (3, 2, 0.09),
  (3, 10, 1),
  (4, 4, 0.12),
  (4, 5, 0.08),
  (5, 4, 0.12),
  (5, 12, 0.05),
  (6, 1, 0.15),
  (6, 2, 0.03),
  (6, 6, 0.15),
  (7, 1, 0.15),
  (7, 2, 0.03),
  (7, 6, 0.15),
  (8, 1, 0.12),
  (8, 7, 1),
  (8, 2, 0.02),
  (9, 8, 0.1),
  (9, 7, 1),
  (10, 7, 1),
  (11, 3, 0.15),
  (12, 3, 0.22),
  (13, 9, 0.05),
  (13, 11, 1),
  (14, 9, 0.07),
  (14, 11, 1),
  (17, 12, 0.1),
  (18, 12, 0.15);

-- PHIEUNHAPKHO (6 bản ghi)
SET IDENTITY_INSERT PHIEUNHAPKHO ON;
INSERT INTO PHIEUNHAPKHO (MaPhieuNhap, NgayNhap, MaNCC, MaNhanVienNhap, MaNhanVienDuyet, TrangThaiDuyet, NgayDuyet, GhiChu) VALUES
  (1, '2026-11-10', 1, 8, 1, N'Đã duyệt', '2026-11-10', NULL),
  (2, '2026-11-12', 2, 8, 1, N'Đã duyệt', '2026-11-12', NULL),
  (3, '2026-11-15', 3, 8, 1, N'Đã duyệt', '2026-11-15', NULL),
  (4, '2026-11-16', 4, 8, 1, N'Đã duyệt', '2026-11-16', NULL),
  (5, '2026-11-18', 5, 8, 1, N'Đã duyệt', '2026-11-18', NULL),
  (6, '2026-11-24', 1, 8, NULL, N'Chờ duyệt', NULL, N'Chờ quản lý duyệt');
SET IDENTITY_INSERT PHIEUNHAPKHO OFF;

-- CT_PHIEUNHAPKHO (14 bản ghi)
SET IDENTITY_INSERT CT_PHIEUNHAPKHO ON;
INSERT INTO CT_PHIEUNHAPKHO (MaLo, MaPhieuNhap, MaNL, SoLuongNhap, DonGiaNhap, NgaySanXuat, HanSuDung) VALUES
  (1, 1, 1, 200, 115000, '2026-11-01', '2027-05-01'),
  (2, 1, 3, 150, 42000, '2026-11-01', '2027-03-01'),
  (3, 1, 8, 80, 190000, '2026-11-02', '2027-02-01'),
  (4, 2, 2, 100, 38000, '2026-11-05', '2027-04-12'),
  (5, 2, 4, 60, 32000, '2026-10-20', '2027-08-01'),
  (6, 2, 5, 40, 95000, '2026-11-08', '2026-12-30'),
  (7, 2, 7, 340, 3500, '2026-11-11', '2026-11-28'),
  (8, 3, 9, 30, 450000, '2026-11-01', '2027-01-15'),
  (9, 3, 12, 20, 48000, '2026-11-14', '2026-11-30'),
  (10, 4, 10, 5000, 1200, '2026-09-01', '2028-01-01'),
  (11, 4, 11, 8000, 900, '2026-09-01', '2028-01-01'),
  (12, 5, 6, 300, 18000, '2026-10-15', '2027-06-01'),
  (13, 6, 1, 150, 115000, '2026-11-20', '2027-05-20'),
  (14, 6, 3, 100, 42000, '2026-11-20', '2027-03-20');
SET IDENTITY_INSERT CT_PHIEUNHAPKHO OFF;

-- PHIEUXUATKHO (5 bản ghi)
SET IDENTITY_INSERT PHIEUXUATKHO ON;
INSERT INTO PHIEUXUATKHO (MaPhieuXuat, NgayXuat, LyDoXuat, MaNhanVienKho, NguoiNhan, TrangThai) VALUES
  (1, '2026-11-23T08:00:00', N'Chế biến theo đơn', 8, N'Võ Minh Tuấn', N'Đã xác nhận'),
  (2, '2026-11-23T14:00:00', N'Chế biến theo đơn', 8, N'Đặng Văn Khoa', N'Đã xác nhận'),
  (3, '2026-11-24T08:00:00', N'Chế biến theo đơn', 8, N'Võ Minh Tuấn', N'Đã xác nhận'),
  (4, '2026-11-24T15:00:00', N'Bổ sung quầy', 8, N'Phạm Quốc Bảo', N'Đã xác nhận'),
  (5, '2026-11-25T08:00:00', N'Chế biến theo đơn', 8, N'Võ Minh Tuấn', N'Phiếu tạm');
SET IDENTITY_INSERT PHIEUXUATKHO OFF;

-- CT_PHIEUXUATKHO (10 bản ghi)
INSERT INTO CT_PHIEUXUATKHO (MaPhieuXuat, MaLo, SoLuongXuat) VALUES
  (1, 1, 40),
  (1, 4, 6),
  (1, 2, 25),
  (2, 8, 14),
  (2, 9, 15),
  (2, 7, 300),
  (3, 8, 13),
  (3, 1, 38),
  (4, 10, 800),
  (5, 3, 10);

-- HAOHUT (5 bản ghi)
SET IDENTITY_INSERT HAOHUT ON;
INSERT INTO HAOHUT (MaHaoHut, MaLo, SoLuongHaoHut, LyDo, NgayGhiNhan, MaNhanVienGhiNhan, MaNhanVienDuyet) VALUES
  (1, 7, 20, N'Rơi vỡ', '2026-11-23', 8, 1),
  (2, 8, 1, N'Hư hỏng', '2026-11-24', 8, 1),
  (3, 9, 3, N'Hư hỏng', '2026-11-24', 8, NULL),
  (4, 1, 2.5, N'Hao hụt chế biến', '2026-11-24', 8, 1),
  (5, 3, 1.5, N'Hư hỏng', '2026-11-25', 8, NULL);
SET IDENTITY_INSERT HAOHUT OFF;

GO

-- 3. CHỈ MỤC 
CREATE NONCLUSTERED INDEX IX_DONHANG_NgayDat      ON DONHANG (NgayDat) INCLUDE (MaKenh, TrangThaiDon);
CREATE NONCLUSTERED INDEX IX_DONHANG_MaKhachHang  ON DONHANG (MaKhachHang);
CREATE NONCLUSTERED INDEX IX_CT_DONHANG_MaSP      ON CT_DONHANG (MaSP) INCLUDE (SoLuong, DonGiaBan);
CREATE NONCLUSTERED INDEX IX_CT_DONHANG_MaCombo   ON CT_DONHANG (MaCombo) INCLUDE (SoLuong, DonGiaBan);
CREATE NONCLUSTERED INDEX IX_HOADON_NgayLap       ON HOADON (NgayLap) INCLUDE (TongTienHang, TienGiamGia, PhiGiaoHang);
CREATE NONCLUSTERED INDEX IX_THANHTOAN_MaHoaDon   ON THANHTOAN (MaHoaDon);
CREATE NONCLUSTERED INDEX IX_LICHSU_DIEM_MaThe    ON LICHSU_DIEM (MaThe, ThoiGian);
CREATE NONCLUSTERED INDEX IX_SANPHAM_MaLoaiSP     ON SANPHAM (MaLoaiSP);
CREATE NONCLUSTERED INDEX IX_CT_PHIEUNHAPKHO_NL   ON CT_PHIEUNHAPKHO (MaNL, HanSuDung) INCLUDE (SoLuongNhap);
GO

-- 4. VIEW
CREATE VIEW vw_ChiTietDonHang AS
SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.TrangThaiDon,
       ct.STT, COALESCE(sp.TenSP, cb.TenCombo) AS TenMon,
       ct.SoLuong, ct.DonGiaBan,
       ct.SoLuong * ct.DonGiaBan AS ThanhTien,        -- thuộc tính dẫn xuất
       ct.GhiChuMon
FROM DONHANG dh
JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
JOIN CT_DONHANG ct  ON ct.MaDonHang = dh.MaDonHang
LEFT JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
LEFT JOIN COMBO  cb  ON cb.MaCombo = ct.MaCombo;
GO

CREATE VIEW vw_TonKhoTheoLo AS
SELECT lo.MaLo, lo.MaNL, nl.TenNL, nl.DonViTinh, lo.HanSuDung,
       lo.SoLuongNhap, x.DaXuat, h.HaoHut,
       lo.SoLuongNhap - x.DaXuat - h.HaoHut AS ConLai
FROM CT_PHIEUNHAPKHO lo
JOIN PHIEUNHAPKHO pn ON pn.MaPhieuNhap = lo.MaPhieuNhap
                    AND pn.TrangThaiDuyet = N'Đã duyệt'   -- chỉ lô đã được quản lý duyệt
JOIN NGUYENLIEU nl   ON nl.MaNL = lo.MaNL
CROSS APPLY (SELECT ISNULL(SUM(SoLuongXuat), 0)   AS DaXuat FROM CT_PHIEUXUATKHO WHERE MaLo = lo.MaLo) x
CROSS APPLY (SELECT ISNULL(SUM(SoLuongHaoHut), 0) AS HaoHut FROM HAOHUT          WHERE MaLo = lo.MaLo) h;
GO

CREATE VIEW vw_TonKhoNguyenLieu AS
SELECT nl.MaNL, nl.TenNL, nl.DonViTinh, nl.TonToiThieu,
       ISNULL(SUM(v.ConLai), 0) AS TonKho
FROM NGUYENLIEU nl
LEFT JOIN vw_TonKhoTheoLo v ON v.MaNL = nl.MaNL
                           AND v.HanSuDung >= CAST(GETDATE() AS DATE)   -- chỉ tính lô còn hạn
GROUP BY nl.MaNL, nl.TenNL, nl.DonViTinh, nl.TonToiThieu;
GO

CREATE VIEW vw_DoanhThuNgay AS
SELECT CAST(hd.NgayLap AS DATE) AS Ngay,
       COUNT(*)                 AS SoHoaDon,
       SUM(hd.TongTienHang)     AS TongTienHang,
       SUM(hd.TienGiamGia)      AS TongGiamGia,
       SUM(hd.PhiGiaoHang)      AS TongPhiGiao,
       SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
FROM HOADON hd
GROUP BY CAST(hd.NgayLap AS DATE);
GO

-- 5. STORED PROCEDURE 
CREATE TYPE dbo.TVP_ChiTietDon AS TABLE (
    MaSP      INT NULL,
    MaCombo   INT NULL,
    SoLuong   INT NOT NULL,
    GhiChuMon NVARCHAR(255) NULL
);
GO

CREATE PROCEDURE dbo.sp_TaoDonHang
    @MaKhachHang   INT = NULL,
    @MaNhanVien    INT,
    @MaKenh        INT,
    @LoaiPhucVu    NVARCHAR(25),
    @SoBan         INT = NULL,
    @SoThuTuMangDi INT = NULL,
    @GhiChu        NVARCHAR(500) = NULL,
    @ChiTiet       dbo.TVP_ChiTietDon READONLY,
    @MaDonHang     INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF NOT EXISTS (SELECT 1 FROM @ChiTiet)
    BEGIN
        THROW 50001, N'Đơn hàng phải có ít nhất một món.', 1;
    END;
    IF EXISTS (SELECT 1 FROM @ChiTiet
               WHERE (MaSP IS NULL AND MaCombo IS NULL) OR (MaSP IS NOT NULL AND MaCombo IS NOT NULL))
    BEGIN
        THROW 50002, N'Mỗi dòng chi tiết phải chọn đúng một sản phẩm hoặc một combo.', 1;
    END;

    BEGIN TRY
        BEGIN TRANSACTION;

        INSERT INTO DONHANG (MaKhachHang, MaNhanVien, MaKenh, LoaiPhucVu, SoBan, SoThuTuMangDi, TrangThaiDon, GhiChu)
        VALUES (@MaKhachHang, @MaNhanVien, @MaKenh, @LoaiPhucVu, @SoBan, @SoThuTuMangDi, N'Chờ xác nhận', @GhiChu);
        SET @MaDonHang = SCOPE_IDENTITY();

        -- Đơn giá được sao chép từ bảng giá hiện hành tại thời điểm bán
        INSERT INTO CT_DONHANG (MaDonHang, STT, MaSP, MaCombo, SoLuong, DonGiaBan, GhiChuMon)
        SELECT @MaDonHang, ROW_NUMBER() OVER (ORDER BY (SELECT NULL)),
               c.MaSP, c.MaCombo, c.SoLuong, COALESCE(sp.DonGia, cb.GiaCombo), c.GhiChuMon
        FROM @ChiTiet c
        LEFT JOIN SANPHAM sp ON sp.MaSP = c.MaSP
        LEFT JOIN COMBO  cb ON cb.MaCombo = c.MaCombo;

        INSERT INTO NHATKY_DONHANG (MaDonHang, LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, MaNhanVienThucHien)
        VALUES (@MaDonHang, N'Chuyển trạng thái', NULL, N'Chờ xác nhận', N'Tạo đơn mới', @MaNhanVien);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO

CREATE PROCEDURE dbo.sp_CapNhatTrangThaiDon
    @MaDonHang       INT,
    @TrangThaiMoi    NVARCHAR(30),
    @MaNhanVien      INT,
    @LyDo            NVARCHAR(255) = NULL,
    @MaNhanVienDuyet INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Cu NVARCHAR(30) = (SELECT TrangThaiDon FROM DONHANG WHERE MaDonHang = @MaDonHang);
    IF @Cu IS NULL THROW 50010, N'Không tìm thấy đơn hàng.', 1;

    DECLARE @RankCu INT, @RankMoi INT;
    DECLARE @Thu TABLE (Ten NVARCHAR(30), Rk INT);
    INSERT INTO @Thu VALUES (N'Chờ xác nhận',1),(N'Đã xác nhận',2),(N'Đang chế biến',3),
                            (N'Đã hoàn thành',4),(N'Sẵn sàng phục vụ/giao',5),(N'Đã phục vụ/Đã giao',6);
    SELECT @RankCu  = Rk FROM @Thu WHERE Ten = @Cu;
    SELECT @RankMoi = Rk FROM @Thu WHERE Ten = @TrangThaiMoi;

    IF @TrangThaiMoi = N'Đã hủy'
    BEGIN
        IF @Cu IN (N'Đã phục vụ/Đã giao', N'Đã hủy')
            THROW 50011, N'Đơn đã hoàn tất hoặc đã hủy, không thể hủy.', 1;
        IF @RankCu >= 3 AND @MaNhanVienDuyet IS NULL
            THROW 50012, N'Hủy đơn sau khi đã vào bếp phải có quản lý duyệt.', 1;
    END
    ELSE IF @RankMoi IS NULL OR @RankMoi <> @RankCu + 1
        THROW 50013, N'Chuyển trạng thái không hợp lệ (phải đi tuần tự từng bước).', 1;

    BEGIN TRANSACTION;
        UPDATE DONHANG SET TrangThaiDon = @TrangThaiMoi WHERE MaDonHang = @MaDonHang;
        INSERT INTO NHATKY_DONHANG (MaDonHang, LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, MaNhanVienThucHien, MaNhanVienDuyet)
        VALUES (@MaDonHang,
                CASE WHEN @TrangThaiMoi = N'Đã hủy' THEN N'Hủy đơn' ELSE N'Chuyển trạng thái' END,
                @Cu, @TrangThaiMoi, @LyDo, @MaNhanVien, @MaNhanVienDuyet);
    COMMIT TRANSACTION;
END;
GO

CREATE PROCEDURE dbo.sp_LapHoaDon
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

CREATE PROCEDURE dbo.sp_ThongKeDoanhThu
    @TuNgay  DATE,
    @DenNgay DATE
AS
BEGIN
    SET NOCOUNT ON;
    IF @TuNgay > @DenNgay THROW 50030, N'Từ ngày phải nhỏ hơn hoặc bằng đến ngày.', 1;

    -- (1) Doanh thu theo ngày
    SELECT CAST(hd.NgayLap AS DATE) AS Ngay, COUNT(*) AS SoHoaDon,
           SUM(hd.TongTienHang) AS TongTienHang, SUM(hd.TienGiamGia) AS TongGiamGia,
           SUM(hd.PhiGiaoHang) AS TongPhiGiao,
           SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
    FROM HOADON hd
    WHERE hd.NgayLap >= @TuNgay AND hd.NgayLap < DATEADD(DAY, 1, @DenNgay)
    GROUP BY CAST(hd.NgayLap AS DATE)
    ORDER BY Ngay;

    -- (2) Doanh thu theo kênh đặt hàng
    SELECT kd.TenKenh, COUNT(*) AS SoHoaDon,
           SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
    FROM HOADON hd
    JOIN DONHANG dh      ON dh.MaDonHang = hd.MaDonHang
    JOIN KENHDATHANG kd  ON kd.MaKenh = dh.MaKenh
    WHERE hd.NgayLap >= @TuNgay AND hd.NgayLap < DATEADD(DAY, 1, @DenNgay)
    GROUP BY kd.TenKenh
    ORDER BY DoanhThu DESC;
END;
GO

CREATE PROCEDURE dbo.sp_XetHangThanhVienDinhKy
    @NgayXet DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Ngay DATE = COALESCE(@NgayXet, CAST(GETDATE() AS DATE));

    BEGIN TRAN;
    -- Tập các thẻ đang hoạt động đã đến hoặc quá kỳ xét hạng
    DECLARE @KetQua TABLE (
        MaThe    INT PRIMARY KEY,
        MaHangCu INT NOT NULL,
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
        -- (1) Khấu trừ điểm đã quá hạn sử dụng (nếu có) và ghi nhận LICHSU_DIEM (Hết hạn)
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

        -- (2) Xét lại hạng (nâng / giữ / hạ hạng) theo DiemTichLuy hiện hành và gia hạn chu kỳ 1 năm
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
        SUM(CASE WHEN hMoi.DiemToiThieu < hCu.DiemToiThieu THEN 1 ELSE 0 END) AS SoTheHaHang,
        SUM(CASE WHEN hMoi.DiemToiThieu > hCu.DiemToiThieu THEN 1 ELSE 0 END) AS SoTheNangHang,
        SUM(CASE WHEN hMoi.DiemToiThieu = hCu.DiemToiThieu THEN 1 ELSE 0 END) AS SoTheGiuNguyen
    FROM @KetQua k
    LEFT JOIN HANGTHANHVIEN hCu  ON hCu.MaHang = k.MaHangCu
    LEFT JOIN HANGTHANHVIEN hMoi ON hMoi.MaHang = k.MaHangMoi;
END;
GO

CREATE PROCEDURE dbo.sp_XuatKhoTheoDinhMucFEFO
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

    -- Kiểm tra tổng tồn khả dụng CÒN HẠN của từng nguyên liệu trước khi xuất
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

    -- Phân bổ set-based theo nguyên tắc FEFO: HanSuDung tăng dần, sau đó MaLo tăng dần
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

-- 6. TRIGGER (tạo sau khi nạp dữ liệu mẫu để không làm thay đổi dữ liệu mẫu) 
CREATE TRIGGER trg_CT_DONHANG_KiemTra
ON CT_DONHANG
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    -- (a) Không cho bán sản phẩm/combo đã ngừng bán
    IF EXISTS (SELECT 1 FROM inserted i
               LEFT JOIN SANPHAM sp ON sp.MaSP = i.MaSP
               LEFT JOIN COMBO  cb ON cb.MaCombo = i.MaCombo
               WHERE sp.TrangThai = N'Ngừng bán' OR cb.TrangThai = N'Ngừng bán')
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50040, N'Không thể thêm món đã ngừng bán vào đơn hàng.', 1;
    END;
    -- (b) Bảo toàn đơn giá lịch sử: không cho sửa DonGiaBan sau khi đã lập dòng
    IF UPDATE(DonGiaBan) AND EXISTS (SELECT 1 FROM inserted i
                                     JOIN deleted d ON d.MaDonHang = i.MaDonHang AND d.STT = i.STT
                                     WHERE i.DonGiaBan <> d.DonGiaBan)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50041, N'Không được thay đổi đơn giá bán của dòng chi tiết đã lập.', 1;
    END;
END;
GO

CREATE TRIGGER trg_CT_PHIEUXUATKHO_KiemTraTon
ON CT_PHIEUXUATKHO
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    -- Lô phải thuộc phiếu nhập đã duyệt (nếu chưa duyệt thì không có trong vw_TonKhoTheoLo)
    IF EXISTS (SELECT 1 FROM inserted i
               WHERE NOT EXISTS (SELECT 1 FROM vw_TonKhoTheoLo v WHERE v.MaLo = i.MaLo))
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50050, N'Lô nguyên liệu chưa được duyệt nhập kho nên không thể xuất.', 1;
    END;
    -- Sau khi ghi, số còn lại của lô không được âm (tức là xuất vượt tồn)
    IF EXISTS (SELECT 1 FROM inserted i
               JOIN vw_TonKhoTheoLo v ON v.MaLo = i.MaLo
               WHERE v.ConLai < 0)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50051, N'Số lượng xuất vượt quá số lượng còn lại của lô.', 1;
    END;
END;
GO

CREATE TRIGGER trg_THANHTOAN_TichDiem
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
        -- Khấu trừ điểm đã quá hạn (nếu có) trước khi chốt hạng kỳ mới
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

        -- Cập nhật đúng hạng (cho phép hạ hạng nếu không còn đủ điểm) và dời kỳ xét sang năm sau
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

-- 7. PHÂN QUYỀN
CREATE ROLE rl_QuanLy;  CREATE ROLE rl_ThuNgan;  CREATE ROLE rl_Bep;  CREATE ROLE rl_Kho;
GRANT SELECT ON vw_DoanhThuNgay     TO rl_QuanLy;
GRANT SELECT ON vw_TonKhoNguyenLieu TO rl_QuanLy, rl_Kho;
GRANT SELECT ON vw_ChiTietDonHang   TO rl_QuanLy, rl_ThuNgan, rl_Bep;
GRANT EXECUTE ON TYPE::dbo.TVP_ChiTietDon TO rl_ThuNgan;
GRANT EXECUTE ON sp_TaoDonHang        TO rl_ThuNgan;
GRANT EXECUTE ON sp_LapHoaDon         TO rl_ThuNgan;
GRANT EXECUTE ON sp_CapNhatTrangThaiDon TO rl_ThuNgan, rl_Bep, rl_QuanLy;
GRANT EXECUTE ON sp_ThongKeDoanhThu        TO rl_QuanLy;
GRANT EXECUTE ON sp_XetHangThanhVienDinhKy TO rl_QuanLy;
GRANT EXECUTE ON sp_XuatKhoTheoDinhMucFEFO TO rl_QuanLy, rl_Kho;
DENY  SELECT ON NHANVIEN (MatKhau)    TO rl_ThuNgan, rl_Bep, rl_Kho;   -- không cho đọc cột mật khẩu
GO

-- 8. TRUY VẤN MINH HỌA 

-- Thực đơn đang bán, nhóm theo loại sản phẩm và sắp xếp theo giá giảm dần
SELECT l.TenLoaiSP, sp.TenSP, sp.DonViTinh, sp.DonGia
FROM SANPHAM sp
JOIN LOAISP l ON l.MaLoaiSP = sp.MaLoaiSP
WHERE sp.TrangThai = N'Đang bán'
ORDER BY l.TenLoaiSP, sp.DonGia DESC;
GO

-- Năm sản phẩm bán chạy nhất tháng 11/2026 (không tính đơn đã hủy)
SELECT TOP 5 sp.MaSP, sp.TenSP,
       SUM(ct.SoLuong)                   AS TongSoLuong,
       SUM(ct.SoLuong * ct.DonGiaBan)    AS DoanhThu
FROM CT_DONHANG ct
JOIN DONHANG dh  ON dh.MaDonHang = ct.MaDonHang
JOIN SANPHAM sp  ON sp.MaSP = ct.MaSP
WHERE dh.TrangThaiDon <> N'Đã hủy'
  AND dh.NgayDat >= '20261101' AND dh.NgayDat < '20261201'
GROUP BY sp.MaSP, sp.TenSP
ORDER BY TongSoLuong DESC, DoanhThu DESC;
GO

-- Tra cứu lịch sử mua hàng của khách theo số điện thoại
SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.TrangThaiDon,
       hd.MaHoaDon, hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang AS TongThanhToan
FROM KHACHHANG kh
JOIN DONHANG dh       ON dh.MaKhachHang = kh.MaKhachHang
JOIN KENHDATHANG kd   ON kd.MaKenh = dh.MaKenh
LEFT JOIN HOADON hd   ON hd.MaDonHang = dh.MaDonHang
WHERE kh.SoDienThoai = '0912000001'
ORDER BY dh.NgayDat DESC;
GO

-- Doanh thu theo kênh đặt hàng, chỉ giữ các kênh có doanh thu từ 100.000đ trở lên (GROUP BY + HAVING)
SELECT kd.TenKenh, COUNT(*) AS SoHoaDon,
       SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
FROM HOADON hd
JOIN DONHANG dh     ON dh.MaDonHang = hd.MaDonHang
JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
GROUP BY kd.TenKenh
HAVING SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) >= 100000
ORDER BY DoanhThu DESC;
GO

-- Nguyên liệu có tồn kho (các lô còn hạn) thấp hơn mức tồn tối thiểu (truy vấn lồng tương quan)
DECLARE @Ngay DATE = '20261125';   -- khi chạy thực tế dùng CAST(GETDATE() AS DATE)
SELECT nl.MaNL, nl.TenNL, nl.DonViTinh, nl.TonToiThieu,
       (SELECT ISNULL(SUM(v.ConLai), 0)
        FROM vw_TonKhoTheoLo v
        WHERE v.MaNL = nl.MaNL AND v.HanSuDung >= @Ngay) AS TonHienTai
FROM NGUYENLIEU nl
WHERE nl.TonToiThieu > (SELECT ISNULL(SUM(v.ConLai), 0)
                        FROM vw_TonKhoTheoLo v
                        WHERE v.MaNL = nl.MaNL AND v.HanSuDung >= @Ngay);
GO

-- Cảnh báo lô nguyên liệu còn dưới 7 ngày hạn sử dụng (dùng cho Dashboard)
DECLARE @Ngay DATE = '20261125';
SELECT v.MaLo, v.TenNL, v.HanSuDung, v.ConLai, DATEDIFF(DAY, @Ngay, v.HanSuDung) AS SoNgayConLai
FROM vw_TonKhoTheoLo v
WHERE v.ConLai > 0 AND v.HanSuDung >= @Ngay
  AND v.HanSuDung <= DATEADD(DAY, 7, @Ngay)
ORDER BY v.HanSuDung;
GO

-- Gọi thủ tục thống kê doanh thu
EXEC sp_ThongKeDoanhThu @TuNgay = '20261123', @DenNgay = '20261125';
GO

-- Ví dụ: tạo đơn mang đi gồm 1 Combo Gà 2 miếng và 1 Pepsi (lớn), sau đó lập hóa đơn
DECLARE @Ct dbo.TVP_ChiTietDon, @MaDon INT, @MaHD INT;
INSERT INTO @Ct (MaSP, MaCombo, SoLuong, GhiChuMon) VALUES (NULL, 1, 1, NULL), (14, NULL, 1, N'Ít đá');
EXEC sp_TaoDonHang @MaKhachHang = 2, @MaNhanVien = 2, @MaKenh = 1, @LoaiPhucVu = N'Mang đi',
                   @SoThuTuMangDi = 105, @ChiTiet = @Ct, @MaDonHang = @MaDon OUTPUT;
EXEC sp_CapNhatTrangThaiDon @MaDonHang = @MaDon, @TrangThaiMoi = N'Đã xác nhận', @MaNhanVien = 2;
EXEC sp_LapHoaDon @MaDonHang = @MaDon, @MaNhanVienLap = 2, @MaKM = 1, @PhuongThuc = N'Tiền mặt', @MaHoaDon = @MaHD OUTPUT;
SELECT * FROM HOADON WHERE MaHoaDon = @MaHD;
SELECT TOP 3 * FROM LICHSU_DIEM ORDER BY MaGDDiem DESC;   -- trigger đã tự cộng điểm
GO


--Tính tổng doanh thu tháng 11
SELECT
    MONTH(NgayLap) AS Thang,
    YEAR(NgayLap) AS Nam,
    COUNT(MaHoaDon) AS TongSoHoaDon,
    SUM(TongTienHang) AS TongTienHang,
    SUM(TienGiamGia) AS TongGiamGia,
    SUM(PhiGiaoHang) AS TongPhiGiaoHang,
    SUM(TongTienHang - TienGiamGia + PhiGiaoHang) AS TongDoanhThu
FROM HOADON
WHERE NgayLap >= '2026-11-01'
  AND NgayLap < '2026-12-01'
GROUP BY YEAR(NgayLap), MONTH(NgayLap);

--Truy xuất chi tiết doanh thu từng hóa đơn trong tháng 11
SELECT
    CAST(NgayLap AS DATE) AS Ngay,
    COUNT(MaHoaDon) AS SoHoaDon,
    SUM(TongTienHang - TienGiamGia
        + PhiGiaoHang) AS DoanhThu
FROM HOADON
WHERE NgayLap >= '2026-11-01'
  AND NgayLap < '2026-12-01'
GROUP BY CAST(NgayLap AS DATE)
ORDER BY Ngay;

--Truy xuất doanh thu theo từng ngày trong tháng 11
SELECT
    CAST(NgayLap AS DATE) AS Ngay,
    COUNT(MaHoaDon) AS SoHoaDon,
    SUM(TongTienHang - TienGiamGia
        + PhiGiaoHang) AS DoanhThu
FROM HOADON
WHERE NgayLap >= '2026-11-01'
  AND NgayLap < '2026-12-01'
GROUP BY CAST(NgayLap AS DATE)
ORDER BY Ngay;