"""Model lập hóa đơn (sp_LapHoaDon), thanh toán, đối soát đối tác và in hóa đơn."""

from __future__ import annotations

from typing import Any

from utils.db import AppDBError, db_cursor, execute_write, query_all, query_one


def create_invoice_via_sp(
    ma_don_hang: int,
    ma_nhan_vien_lap: int,
    phuong_thuc: str,
    ma_km: int | None = None,
    ma_tham_chieu: str | None = None,
) -> int:
    """Gọi dbo.sp_LapHoaDon (tự kiểm tra đơn/khuyến mãi/ưu đãi hạng thành viên và tạo THANHTOAN)."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            SET NOCOUNT ON;
            DECLARE @MaHD INT;
            EXEC dbo.sp_LapHoaDon
                @MaDonHang = ?,
                @MaNhanVienLap = ?,
                @MaKM = ?,
                @PhuongThuc = ?,
                @MaThamChieu = ?,
                @MaHoaDon = @MaHD OUTPUT;
            SELECT @MaHD AS MaHoaDon;
            """,
            (ma_don_hang, ma_nhan_vien_lap, ma_km, phuong_thuc, ma_tham_chieu or None),
        )
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        if not row or row[0] is None:
            raise AppDBError("Không thể lập hóa đơn cho đơn hàng này.")
        return int(row[0])


def list_invoices(search: str | None = None) -> list[dict[str, Any]]:
    where = ""
    params: tuple[Any, ...] = ()
    if search:
        s = search.strip()
        if s.isdigit():
            where = "WHERE hd.MaHoaDon = ? OR hd.MaDonHang = ?"
            params = (int(s), int(s))
        else:
            where = "WHERE kh.HoTen LIKE ? OR kh.SoDienThoai LIKE ? OR nv.HoTen LIKE ?"
            like = f"%{s}%"
            params = (like, like, like)

    return query_all(
        f"""
        SELECT hd.MaHoaDon, hd.MaDonHang, hd.NgayLap,
               hd.TongTienHang, hd.TienGiamGia, hd.PhiGiaoHang,
               (hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS TongThanhToan,
               nv.HoTen AS NhanVienLap,
               km.TenKM,
               kd.TenKenh, dh.LoaiPhucVu,
               kh.HoTen AS TenKhachHang, kh.SoDienThoai AS SDTKhach,
               tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
        FROM HOADON hd
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        JOIN NHANVIEN nv ON nv.MaNhanVien = hd.MaNhanVienLap
        LEFT JOIN KHUYENMAI km ON km.MaKM = hd.MaKM
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        OUTER APPLY (
            SELECT TOP 1 PhuongThuc, TrangThai
            FROM THANHTOAN
            WHERE MaHoaDon = hd.MaHoaDon
            ORDER BY ThoiGian DESC
        ) tt
        {where}
        ORDER BY hd.NgayLap DESC, hd.MaHoaDon DESC
        """,
        params,
    )


def get_invoice_for_print(ma_hoa_don: int) -> dict[str, Any] | None:
    inv = query_one(
        """
        SELECT hd.MaHoaDon, hd.MaDonHang, hd.NgayLap,
               hd.TongTienHang, hd.TienGiamGia, hd.PhiGiaoHang,
               (hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS TongThanhToan,
               nv.HoTen AS NhanVienLap, km.TenKM,
               dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi, dh.GhiChu,
               kd.TenKenh,
               kh.HoTen AS TenKhachHang, kh.SoDienThoai AS SDTKhach,
               h.TenHang, t.DiemTichLuy
        FROM HOADON hd
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        JOIN NHANVIEN nv ON nv.MaNhanVien = hd.MaNhanVienLap
        LEFT JOIN KHUYENMAI km ON km.MaKM = hd.MaKM
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        WHERE hd.MaHoaDon = ?
        """,
        (ma_hoa_don,),
    )
    if not inv:
        return None
    inv["ChiTiet"] = query_all(
        """
        SELECT STT, TenMon, SoLuong, DonGiaBan, ThanhTien, GhiChuMon
        FROM vw_ChiTietDonHang
        WHERE MaDonHang = ?
        ORDER BY STT
        """,
        (int(inv["MaDonHang"]),),
    )
    inv["GiaoHang"] = query_one("SELECT * FROM GIAOHANG WHERE MaDonHang = ?", (int(inv["MaDonHang"]),))
    inv["ThanhToan"] = query_all(
        "SELECT * FROM THANHTOAN WHERE MaHoaDon = ? ORDER BY ThoiGian ASC",
        (ma_hoa_don,),
    )
    inv["DiemCong"] = query_one(
        "SELECT SoDiem FROM LICHSU_DIEM WHERE MaHoaDon = ? AND LyDo = N'Tích điểm'",
        (ma_hoa_don,),
    )
    return inv


def list_payments(status: str | None = None) -> list[dict[str, Any]]:
    where = "WHERE tt.TrangThai = ?" if status else ""
    params = (status,) if status else ()
    return query_all(
        f"""
        SELECT tt.MaThanhToan, tt.MaHoaDon, hd.MaDonHang, tt.PhuongThuc, tt.SoTien,
               tt.ThoiGian, tt.MaThamChieu, tt.TrangThai,
               kd.TenKenh, kh.HoTen AS TenKhachHang, kh.SoDienThoai
        FROM THANHTOAN tt
        JOIN HOADON hd ON hd.MaHoaDon = tt.MaHoaDon
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        {where}
        ORDER BY CASE tt.TrangThai WHEN N'Chờ đối soát' THEN 0 ELSE 1 END, tt.ThoiGian DESC
        """,
        params,
    )


def update_payment_status(ma_thanh_toan: int, trang_thai_moi: str) -> None:
    """Cập nhật trạng thái thanh toán (VD: Chờ đối soát -> Thành công sẽ kích hoạt trg_THANHTOAN_TichDiem)."""
    execute_write(
        "UPDATE THANHTOAN SET TrangThai = ? WHERE MaThanhToan = ?",
        (trang_thai_moi, ma_thanh_toan),
    )
