"""Model quản lý sơ đồ bàn ăn trực quan tại quán (BAN_AN) cho Phục vụ & Thu ngân."""

from __future__ import annotations

from typing import Any

from config import TABLE_STATUSES
from utils.db import AppDBError, db_cursor, execute_write, query_all, query_one

_TABLE_READY = False


def ensure_tables_schema() -> None:
    """Tự khởi tạo bảng BAN_AN và 20 bàn mặc định nếu môi trường chưa chạy migration."""
    global _TABLE_READY
    if _TABLE_READY:
        return
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            IF OBJECT_ID('dbo.BAN_AN', 'U') IS NULL
            BEGIN
                CREATE TABLE dbo.BAN_AN (
                    SoBan            INT NOT NULL,
                    TenBan           NVARCHAR(30) NOT NULL,
                    KhuVuc           NVARCHAR(60) NOT NULL,
                    SoChoNgoi        INT NOT NULL DEFAULT 4,
                    TrangThai        NVARCHAR(25) NOT NULL DEFAULT N'Trống',
                    MaDonHangHienTai INT NULL,
                    GhiChu           NVARCHAR(200) NULL,
                    CapNhatBoi       INT NULL,
                    CapNhatLuc       DATETIME NOT NULL DEFAULT GETDATE(),
                    CONSTRAINT PK_BAN_AN PRIMARY KEY (SoBan),
                    CONSTRAINT FK_BAN_AN_DonHang FOREIGN KEY (MaDonHangHienTai) REFERENCES dbo.DONHANG(MaDonHang),
                    CONSTRAINT FK_BAN_AN_NhanVien FOREIGN KEY (CapNhatBoi) REFERENCES dbo.NHANVIEN(MaNhanVien),
                    CONSTRAINT CK_BAN_AN_SoChoNgoi CHECK (SoChoNgoi > 0),
                    CONSTRAINT CK_BAN_AN_TrangThai CHECK (TrangThai IN (N'Trống', N'Đang phục vụ', N'Chờ dọn', N'Đã giữ chỗ'))
                );
            END
            """
        )
        cur.execute("SELECT COUNT(*) FROM dbo.BAN_AN")
        if int(cur.fetchone()[0]) == 0:
            seed_rows = [
                (1, "Bàn 01", "Tầng 1 — Khu gần quầy", 2),
                (2, "Bàn 02", "Tầng 1 — Khu gần quầy", 2),
                (3, "Bàn 03", "Tầng 1 — Khu gần quầy", 4),
                (4, "Bàn 04", "Tầng 1 — Khu gần quầy", 4),
                (5, "Bàn 05", "Tầng 1 — Khu gần quầy", 4),
                (6, "Bàn 06", "Tầng 1 — Khu gần quầy", 4),
                (7, "Bàn 07", "Tầng 1 — Khu gần quầy", 4),
                (8, "Bàn 08", "Tầng 1 — Khu gần quầy", 4),
                (9, "Bàn 09", "Tầng 1 — Khu cửa sổ", 2),
                (10, "Bàn 10", "Tầng 1 — Khu cửa sổ", 2),
                (11, "Bàn 11", "Tầng 1 — Khu cửa sổ", 4),
                (12, "Bàn 12", "Tầng 1 — Khu cửa sổ", 4),
                (13, "Bàn 13", "Tầng 1 — Khu cửa sổ", 4),
                (14, "Bàn 14", "Tầng 1 — Khu cửa sổ", 4),
                (15, "Bàn 15", "Tầng 2 — Khu gia đình & nhóm", 6),
                (16, "Bàn 16", "Tầng 2 — Khu gia đình & nhóm", 6),
                (17, "Bàn 17", "Tầng 2 — Khu gia đình & nhóm", 6),
                (18, "Bàn 18", "Tầng 2 — Khu gia đình & nhóm", 8),
                (19, "Bàn 19", "Tầng 2 — Khu gia đình & nhóm", 8),
                (20, "Bàn 20", "Tầng 2 — Khu gia đình & nhóm", 8),
            ]
            for so_ban, ten_ban, khu_vuc, cho_ngoi in seed_rows:
                cur.execute(
                    "INSERT INTO dbo.BAN_AN (SoBan, TenBan, KhuVuc, SoChoNgoi, TrangThai) VALUES (?, ?, ?, ?, N'Trống')",
                    (so_ban, ten_ban, khu_vuc, cho_ngoi),
                )
    _TABLE_READY = True


def list_tables() -> list[dict[str, Any]]:
    """Trả về danh sách tất cả bàn ăn tại cơ sở kèm đơn hàng hiện tại và nhân viên cập nhật."""
    ensure_tables_schema()
    return query_all(
        """
        SELECT b.SoBan, b.TenBan, b.KhuVuc, b.SoChoNgoi, b.TrangThai,
               b.MaDonHangHienTai, b.GhiChu, b.CapNhatLuc,
               nv.HoTen AS NguoiCapNhat,
               dh.TrangThaiDon AS TrangThaiDonHienTai,
               kh.HoTen AS TenKhachHang
        FROM dbo.BAN_AN b
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = b.CapNhatBoi
        LEFT JOIN DONHANG dh ON dh.MaDonHang = b.MaDonHangHienTai
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        ORDER BY b.SoBan ASC
        """
    )


def group_tables_by_zone(tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gom bàn theo từng khu vực (giống sơ đồ khu ghế rạp chiếu phim)."""
    zones: list[dict[str, Any]] = []
    by_zone: dict[str, list[dict[str, Any]]] = {}
    for t in tables:
        z = t["KhuVuc"]
        if z not in by_zone:
            by_zone[z] = []
            zones.append({"KhuVuc": z, "Tables": by_zone[z]})
        by_zone[z].append(t)
    return zones


def summarize_tables(tables: list[dict[str, Any]]) -> dict[str, int]:
    """Thống kê nhanh số bàn theo 4 trạng thái."""
    summary = {"Tong": len(tables), "Trong": 0, "DangPhucVu": 0, "ChoDon": 0, "DaGiuCho": 0}
    for t in tables:
        st = t.get("TrangThai")
        if st == "Trống":
            summary["Trong"] += 1
        elif st == "Đang phục vụ":
            summary["DangPhucVu"] += 1
        elif st == "Chờ dọn":
            summary["ChoDon"] += 1
        elif st == "Đã giữ chỗ":
            summary["DaGiuCho"] += 1
    return summary


def update_table_status(
    so_ban: int,
    trang_thai: str,
    actor_id: int | None = None,
    ma_don_hang: int | None = None,
    ghi_chu: str | None = None,
    clear_order: bool = False,
) -> None:
    """Cập nhật trạng thái bàn ăn (Phục vụ báo Trống/Chờ dọn, Thu ngân xếp khách/giữ chỗ)."""
    ensure_tables_schema()
    if trang_thai not in TABLE_STATUSES:
        raise AppDBError("Trạng thái bàn không hợp lệ.")
    existing = query_one("SELECT SoBan FROM dbo.BAN_AN WHERE SoBan = ?", (int(so_ban),))
    if not existing:
        raise AppDBError(f"Không tìm thấy bàn số {so_ban} trong sơ đồ cơ sở.")

    if trang_thai in ("Trống", "Chờ dọn") or clear_order:
        execute_write(
            """
            UPDATE dbo.BAN_AN
            SET TrangThai = ?,
                MaDonHangHienTai = NULL,
                GhiChu = ?,
                CapNhatBoi = COALESCE(?, CapNhatBoi),
                CapNhatLuc = GETDATE()
            WHERE SoBan = ?
            """,
            (trang_thai, (ghi_chu or "").strip() or None, actor_id, int(so_ban)),
        )
    else:
        execute_write(
            """
            UPDATE dbo.BAN_AN
            SET TrangThai = ?,
                MaDonHangHienTai = COALESCE(?, MaDonHangHienTai),
                GhiChu = COALESCE(?, GhiChu),
                CapNhatBoi = COALESCE(?, CapNhatBoi),
                CapNhatLuc = GETDATE()
            WHERE SoBan = ?
            """,
            (trang_thai, ma_don_hang, (ghi_chu or "").strip() or None, actor_id, int(so_ban)),
        )


def occupy_table_for_order(so_ban: int | None, ma_don_hang: int, actor_id: int | None = None) -> None:
    """Tự động đánh dấu bàn 'Đang phục vụ' khi tạo đơn Ăn tại quán trên bàn thuộc sơ đồ."""
    if not so_ban:
        return
    try:
        ensure_tables_schema()
        execute_write(
            """
            UPDATE dbo.BAN_AN
            SET TrangThai = N'Đang phục vụ',
                MaDonHangHienTai = ?,
                GhiChu = N'Đang phục vụ đơn #' + CAST(? AS NVARCHAR(20)),
                CapNhatBoi = COALESCE(?, CapNhatBoi),
                CapNhatLuc = GETDATE()
            WHERE SoBan = ?
            """,
            (int(ma_don_hang), int(ma_don_hang), actor_id, int(so_ban)),
        )
    except Exception:
        pass


def sync_table_after_order_status(ma_don_hang: int, new_status: str, actor_id: int | None = None) -> None:
    """Khi đơn Ăn tại quán hủy -> trả bàn Trống; khi đã phục vụ -> chuyển Chờ dọn để Phục vụ dọn & bấm Trống."""
    if new_status not in ("Đã phục vụ/Đã giao", "Đã hủy"):
        return
    try:
        ensure_tables_schema()
        target_state = "Trống" if new_status == "Đã hủy" else "Chờ dọn"
        note = "Đơn đã hủy — bàn trống" if new_status == "Đã hủy" else f"Đơn #{ma_don_hang} đã phục vụ xong — chờ Phục vụ dọn bàn"
        execute_write(
            """
            UPDATE dbo.BAN_AN
            SET TrangThai = ?,
                MaDonHangHienTai = NULL,
                GhiChu = ?,
                CapNhatBoi = COALESCE(?, CapNhatBoi),
                CapNhatLuc = GETDATE()
            WHERE MaDonHangHienTai = ?
            """,
            (target_state, note, actor_id, int(ma_don_hang)),
        )
    except Exception:
        pass
