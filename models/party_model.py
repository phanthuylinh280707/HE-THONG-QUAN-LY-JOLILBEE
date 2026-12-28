"""Model quản lý đặt lịch Phòng VIP & tổ chức tiệc tại cửa hàng (DAT_TIEC_VIP, CT_DAT_TIEC_MON)."""

from __future__ import annotations

from datetime import date
from typing import Any

from utils.db import AppDBError, db_cursor, execute_write, query_all, query_one
from utils.party import PARTY_BOOKING_STATUSES, PARTY_DEPOSIT_STATUSES, calculate_party_quote

_PARTY_TABLES_READY = False


def ensure_party_tables() -> None:
    global _PARTY_TABLES_READY
    if _PARTY_TABLES_READY:
        return
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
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
            END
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
            END
            """
        )
    _PARTY_TABLES_READY = True


def create_party_booking(
    ten_khach: str,
    sdt: str,
    email: str | None,
    room_code: str,
    ngay_to_chuc: str,
    gio_bat_dau: str,
    thoi_luong_gio: int,
    so_khach: int,
    loai_su_kien: str,
    service_codes: list[str],
    food_items: list[dict[str, Any]],
    ty_le_coc: int,
    phuong_thuc_coc: str,
    luu_y: str | None = None,
    ma_khach_hang: int | None = None,
) -> int:
    """Tạo lịch đặt Phòng VIP + chi tiết món ăn đặt trước + tính báo giá & tiền cọc bắt buộc."""
    ensure_party_tables()
    if not ten_khach.strip() or not sdt.strip():
        raise AppDBError("Vui lòng nhập đầy đủ họ tên và số điện thoại người đặt tiệc.")
    if not ngay_to_chuc:
        raise AppDBError("Vui lòng chọn ngày tổ chức tiệc.")
    try:
        ngay_date = date.fromisoformat(ngay_to_chuc)
    except ValueError as exc:
        raise AppDBError("Ngày tổ chức không hợp lệ.") from exc
    if ngay_date < date.today():
        raise AppDBError("Ngày tổ chức tiệc không được nhỏ hơn ngày hiện tại.")
    if so_khach < 5 or so_khach > 100:
        raise AppDBError("Số lượng khách đặt phòng VIP phải từ 5 đến 100 khách.")
    if not food_items:
        raise AppDBError("Vui lòng chọn ít nhất 1 món ăn hoặc combo trong thực đơn đặt tiệc.")

    quote = calculate_party_quote(room_code, service_codes, food_items, deposit_pct=ty_le_coc)
    room_name = quote["Room"]["name"]

    with db_cursor(commit=True) as cur:
        # Kiểm tra trùng lịch phòng VIP cùng ngày & khung giờ (bỏ qua đơn đã hủy)
        cur.execute(
            """
            SELECT TOP 1 MaDatTiec
            FROM dbo.DAT_TIEC_VIP
            WHERE LoaiPhong = ? AND NgayToChuc = ? AND GioBatDau = ?
              AND TrangThaiLich <> N'Đã hủy'
            """,
            (room_name, ngay_to_chuc, gio_bat_dau),
        )
        conflict = cur.fetchone()
        if conflict:
            raise AppDBError(
                f"{room_name} vào ngày {ngay_date.strftime('%d/%m/%Y')} khung {gio_bat_dau} đã có lịch đặt (#DT{conflict[0]}). "
                "Vui lòng chọn khung giờ khác hoặc phòng VIP khác."
            )

        cur.execute(
            """
            INSERT INTO dbo.DAT_TIEC_VIP (
                MaKhachHang, TenKhachHang, SoDienThoai, Email,
                LoaiPhong, NgayToChuc, GioBatDau, ThoiLuongGio, SoKhach, LoaiSuKien,
                DichVuDaChon, TienPhongVIP, TienDichVu, TienMonAn, TienThueVAT, TongBaoGia,
                TyLeCocPhanTram, SoTienCoc, PhuongThucCoc,
                TrangThaiCoc, TrangThaiLich, LuuYKhachHang
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, N'Chờ xác nhận cọc', N'Chờ xác nhận', ?);
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (
                ma_khach_hang,
                ten_khach.strip(),
                sdt.strip(),
                (email or "").strip() or None,
                room_name,
                ngay_to_chuc,
                gio_bat_dau,
                int(thoi_luong_gio),
                int(so_khach),
                loai_su_kien,
                quote["DichVuText"][:500],
                quote["TienPhongVIP"],
                quote["TienDichVu"],
                quote["TienMonAn"],
                quote["TienThueVAT"],
                quote["TongBaoGia"],
                quote["TyLeCocPhanTram"],
                quote["SoTienCoc"],
                phuong_thuc_coc,
                (luu_y or "").strip()[:500] or None,
            ),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_dt = int(cur.fetchone()[0])

        for idx, item in enumerate(food_items, 1):
            cur.execute(
                """
                INSERT INTO dbo.CT_DAT_TIEC_MON (MaDatTiec, STT, MaSP, MaCombo, TenMon, SoLuong, DonGia, GhiChuMon)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ma_dt,
                    idx,
                    item.get("MaSP"),
                    item.get("MaCombo"),
                    item["TenMon"],
                    int(item["SoLuong"]),
                    int(item["DonGia"]),
                    (item.get("GhiChuMon") or "").strip()[:255] or None,
                ),
            )
        return ma_dt


def get_party_booking(ma_dat_tiec: int) -> dict[str, Any] | None:
    ensure_party_tables()
    booking = query_one(
        """
        SELECT dt.*, nv.HoTen AS NhanVienXuLy
        FROM dbo.DAT_TIEC_VIP dt
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = dt.MaNhanVienXuLy
        WHERE dt.MaDatTiec = ?
        """,
        (int(ma_dat_tiec),),
    )
    if not booking:
        return None
    booking["MonAn"] = query_all(
        """
        SELECT STT, MaSP, MaCombo, TenMon, SoLuong, DonGia, (SoLuong * DonGia) AS ThanhTien, GhiChuMon
        FROM dbo.CT_DAT_TIEC_MON
        WHERE MaDatTiec = ?
        ORDER BY STT ASC
        """,
        (int(ma_dat_tiec),),
    )
    booking["SoTienConLai"] = max(0, int(booking["TongBaoGia"]) - int(booking["SoTienCoc"]))
    return booking


def list_party_bookings(
    status: str | None = None,
    phone_or_id: str | None = None,
) -> list[dict[str, Any]]:
    ensure_party_tables()
    where: list[str] = []
    params: list[Any] = []
    if status:
        where.append("dt.TrangThaiLich = ?")
        params.append(status)
    if phone_or_id:
        kw = phone_or_id.strip().upper().replace("DT", "").replace("#", "")
        if kw.isdigit() and len(kw) <= 6:
            where.append("(dt.MaDatTiec = ? OR dt.SoDienThoai LIKE ?)")
            params.extend([int(kw), f"%{phone_or_id.strip()}%"])
        else:
            where.append("(dt.SoDienThoai = ? OR dt.TenKhachHang LIKE ?)")
            params.extend([phone_or_id.strip(), f"%{phone_or_id.strip()}%"])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    rows = query_all(
        f"""
        SELECT dt.*, nv.HoTen AS NhanVienXuLy,
               (SELECT COUNT(*) FROM dbo.CT_DAT_TIEC_MON ct WHERE ct.MaDatTiec = dt.MaDatTiec) AS SoMon
        FROM dbo.DAT_TIEC_VIP dt
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = dt.MaNhanVienXuLy
        {where_sql}
        ORDER BY CASE dt.TrangThaiLich
                    WHEN N'Chờ xác nhận' THEN 0
                    WHEN N'Đã giữ phòng VIP' THEN 1
                    WHEN N'Đang tổ chức' THEN 2
                    WHEN N'Hoàn tất tiệc' THEN 3
                    ELSE 4 END,
                 dt.NgayToChuc ASC, dt.MaDatTiec DESC
        """,
        tuple(params),
    )
    for r in rows:
        r["SoTienConLai"] = max(0, int(r["TongBaoGia"]) - int(r["SoTienCoc"]))
    return rows


def submit_customer_deposit_ref(ma_dat_tiec: int, ma_giao_dich: str, phuong_thuc: str | None = None) -> None:
    """Khách hàng xác nhận đã chuyển tiền cọc và gửi mã giao dịch để cửa hàng kiểm tra giữ phòng."""
    ensure_party_tables()
    ref = (ma_giao_dich or "").strip()[:60]
    if not ref:
        raise AppDBError("Vui lòng nhập hoặc giữ nguyên mã giao dịch đặt cọc.")
    if phuong_thuc:
        execute_write(
            "UPDATE dbo.DAT_TIEC_VIP SET MaGiaoDichCoc = ?, PhuongThucCoc = ? WHERE MaDatTiec = ?",
            (ref, phuong_thuc, int(ma_dat_tiec)),
        )
    else:
        execute_write(
            "UPDATE dbo.DAT_TIEC_VIP SET MaGiaoDichCoc = ? WHERE MaDatTiec = ?",
            (ref, int(ma_dat_tiec)),
        )


def staff_update_party_booking(
    ma_dat_tiec: int,
    ma_nv: int,
    trang_thai_coc: str | None = None,
    trang_thai_lich: str | None = None,
) -> None:
    """Thu ngân / Quản lý xác nhận đã nhận cọc & cập nhật trạng thái giữ phòng VIP."""
    ensure_party_tables()
    if trang_thai_coc and trang_thai_coc not in PARTY_DEPOSIT_STATUSES:
        raise AppDBError("Trạng thái cọc không hợp lệ.")
    if trang_thai_lich and trang_thai_lich not in PARTY_BOOKING_STATUSES:
        raise AppDBError("Trạng thái lịch đặt tiệc không hợp lệ.")
    execute_write(
        """
        UPDATE dbo.DAT_TIEC_VIP
        SET MaNhanVienXuLy = ?,
            TrangThaiCoc = COALESCE(?, TrangThaiCoc),
            TrangThaiLich = COALESCE(?, TrangThaiLich)
        WHERE MaDatTiec = ?
        """,
        (int(ma_nv), trang_thai_coc, trang_thai_lich, int(ma_dat_tiec)),
    )
