"""Model thống kê Dashboard và báo cáo doanh thu trực tiếp từ SQL Server."""

from __future__ import annotations

from typing import Any

from utils.db import db_cursor, query_all, query_one, rows_to_dicts


def get_revenue_report_via_sp(tu_ngay: str, den_ngay: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Gọi dbo.sp_ThongKeDoanhThu và trả về 2 tập kết quả: (theo ngày, theo kênh đặt hàng)."""
    with db_cursor(commit=False) as cur:
        cur.execute("EXEC dbo.sp_ThongKeDoanhThu @TuNgay = ?, @DenNgay = ?;", (tu_ngay, den_ngay))
        by_day = rows_to_dicts(cur)
        by_channel: list[dict[str, Any]] = []
        if cur.nextset():
            by_channel = rows_to_dicts(cur)
        return by_day, by_channel


def get_top_selling_products(tu_ngay: str, den_ngay: str, limit: int = 5) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT TOP (?) sp.MaSP, sp.TenSP, l.TenLoaiSP,
               SUM(ct.SoLuong) AS TongSoLuong,
               SUM(ct.SoLuong * ct.DonGiaBan) AS DoanhThu
        FROM CT_DONHANG ct
        JOIN DONHANG dh ON dh.MaDonHang = ct.MaDonHang
        JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        JOIN LOAISP l   ON l.MaLoaiSP = sp.MaLoaiSP
        WHERE dh.TrangThaiDon <> N'Đã hủy'
          AND dh.NgayDat >= ? AND dh.NgayDat < DATEADD(DAY, 1, CAST(? AS DATE))
        GROUP BY sp.MaSP, sp.TenSP, l.TenLoaiSP
        ORDER BY TongSoLuong DESC, DoanhThu DESC
        """,
        (limit, tu_ngay, den_ngay),
    )


def get_top_selling_combos(tu_ngay: str, den_ngay: str, limit: int = 5) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT TOP (?) cb.MaCombo, cb.TenCombo,
               SUM(ct.SoLuong) AS TongSoLuong,
               SUM(ct.SoLuong * ct.DonGiaBan) AS DoanhThu
        FROM CT_DONHANG ct
        JOIN DONHANG dh ON dh.MaDonHang = ct.MaDonHang
        JOIN COMBO cb   ON cb.MaCombo = ct.MaCombo
        WHERE dh.TrangThaiDon <> N'Đã hủy'
          AND dh.NgayDat >= ? AND dh.NgayDat < DATEADD(DAY, 1, CAST(? AS DATE))
        GROUP BY cb.MaCombo, cb.TenCombo
        ORDER BY TongSoLuong DESC, DoanhThu DESC
        """,
        (limit, tu_ngay, den_ngay),
    )


def get_revenue_by_payment_method(tu_ngay: str, den_ngay: str) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT tt.PhuongThuc,
               COUNT(*) AS SoGiaoDich,
               SUM(CASE WHEN tt.TrangThai = N'Thành công' THEN tt.SoTien ELSE 0 END) AS TienThanhCong,
               SUM(CASE WHEN tt.TrangThai = N'Chờ đối soát' THEN tt.SoTien ELSE 0 END) AS TienChoDoiSoat,
               SUM(tt.SoTien) AS TongTien
        FROM THANHTOAN tt
        JOIN HOADON hd ON hd.MaHoaDon = tt.MaHoaDon
        WHERE tt.TrangThai <> N'Hoàn tiền'
          AND hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
        GROUP BY tt.PhuongThuc
        ORDER BY TongTien DESC
        """,
        (tu_ngay, den_ngay),
    )


def get_default_report_date_range() -> tuple[str, str]:
    """Lấy khoảng ngày mặc định có dữ liệu hóa đơn (hữu ích cho bộ dữ liệu mẫu 23–25/11/2026)."""
    row = query_one(
        """
        SELECT CONVERT(VARCHAR(10), MIN(CAST(NgayLap AS DATE)), 23) AS MinNgay,
               CONVERT(VARCHAR(10), MAX(CAST(NgayLap AS DATE)), 23) AS MaxNgay
        FROM HOADON
        """
    )
    if row and row["MinNgay"] and row["MaxNgay"]:
        return str(row["MinNgay"]), str(row["MaxNgay"])
    return "2026-11-23", "2026-11-25"


def get_kpi_counters() -> dict[str, Any]:
    row = query_one(
        """
        SELECT
            (SELECT COUNT(*) FROM DONHANG WHERE TrangThaiDon NOT IN (N'Đã phục vụ/Đã giao', N'Đã hủy')) AS DonDangXuLy,
            (SELECT COUNT(*) FROM HOADON) AS TongHoaDon,
            (SELECT ISNULL(SUM(DoanhThu), 0) FROM vw_DoanhThuNgay) AS TongDoanhThu,
            (SELECT COUNT(*) FROM KHACHHANG) AS TongKhachHang,
            (SELECT COUNT(*) FROM PHANHOI WHERE TrangThaiXuLy <> N'Đã xử lý') AS PhanHoiChuaXong,
            (SELECT COUNT(*) FROM PHIEUNHAPKHO WHERE TrangThaiDuyet = N'Chờ duyệt') AS PhieuNhapChoDuyet,
            (SELECT COUNT(*) FROM THANHTOAN WHERE TrangThai = N'Chờ đối soát') AS ThanhToanChoDoiSoat
        """
    )
    return row or {}
