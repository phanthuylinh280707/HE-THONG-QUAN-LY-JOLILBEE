"""Model thống kê Dashboard và báo cáo doanh thu trực tiếp từ SQL Server."""

from __future__ import annotations

from typing import Any

from utils.db import AppDBError, db_cursor, query_all, query_one, rows_to_dicts


def get_revenue_report_via_sp(tu_ngay: str, den_ngay: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Gọi dbo.sp_ThongKeDoanhThu và trả về 2 tập kết quả: (theo ngày, theo kênh đặt hàng)."""
    with db_cursor(commit=False) as cur:
        cur.execute("EXEC dbo.sp_ThongKeDoanhThu @TuNgay = ?, @DenNgay = ?;", (tu_ngay, den_ngay))
        by_day = rows_to_dicts(cur)
        by_channel: list[dict[str, Any]] = []
        if cur.nextset():
            by_channel = rows_to_dicts(cur)
        return by_day, by_channel


def get_revenue_by_period(
    tu_ngay: str,
    den_ngay: str,
    group_by: str = "day",
    channel_id: int | None = None,
) -> list[dict[str, Any]]:
    """Thống kê doanh thu theo Ngày / Tháng / Quý, có hỗ trợ lọc theo kênh đặt hàng."""
    if tu_ngay > den_ngay:
        raise AppDBError("Từ ngày phải nhỏ hơn hoặc bằng đến ngày.", code=50030)

    if group_by == "day" and channel_id is None:
        by_day, _ = get_revenue_report_via_sp(tu_ngay, den_ngay)
        for row in by_day:
            row["KyBaoCao"] = row["Ngay"]
        return by_day

    channel_filter = "AND dh.MaKenh = ?" if channel_id is not None else ""
    params: list[Any] = [tu_ngay, den_ngay]
    if channel_id is not None:
        params.append(channel_id)

    if group_by == "month":
        sql = f"""
            SELECT FORMAT(hd.NgayLap, 'MM/yyyy') AS KyBaoCao,
                   YEAR(hd.NgayLap) AS Nam,
                   MONTH(hd.NgayLap) AS KySo,
                   COUNT(*) AS SoHoaDon,
                   SUM(hd.TongTienHang) AS TongTienHang,
                   SUM(hd.TienGiamGia) AS TongGiamGia,
                   SUM(hd.PhiGiaoHang) AS TongPhiGiao,
                   SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
            FROM HOADON hd
            JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
            WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
              {channel_filter}
            GROUP BY YEAR(hd.NgayLap), MONTH(hd.NgayLap), FORMAT(hd.NgayLap, 'MM/yyyy')
            ORDER BY Nam, KySo
        """
    elif group_by == "quarter":
        sql = f"""
            SELECT CONCAT(N'Quý ', DATEPART(QUARTER, hd.NgayLap), '/', YEAR(hd.NgayLap)) AS KyBaoCao,
                   YEAR(hd.NgayLap) AS Nam,
                   DATEPART(QUARTER, hd.NgayLap) AS KySo,
                   COUNT(*) AS SoHoaDon,
                   SUM(hd.TongTienHang) AS TongTienHang,
                   SUM(hd.TienGiamGia) AS TongGiamGia,
                   SUM(hd.PhiGiaoHang) AS TongPhiGiao,
                   SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
            FROM HOADON hd
            JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
            WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
              {channel_filter}
            GROUP BY YEAR(hd.NgayLap), DATEPART(QUARTER, hd.NgayLap)
            ORDER BY Nam, KySo
        """
    else:
        sql = f"""
            SELECT CAST(hd.NgayLap AS DATE) AS Ngay,
                   CAST(hd.NgayLap AS DATE) AS KyBaoCao,
                   COUNT(*) AS SoHoaDon,
                   SUM(hd.TongTienHang) AS TongTienHang,
                   SUM(hd.TienGiamGia) AS TongGiamGia,
                   SUM(hd.PhiGiaoHang) AS TongPhiGiao,
                   SUM(hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS DoanhThu
            FROM HOADON hd
            JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
            WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
              {channel_filter}
            GROUP BY CAST(hd.NgayLap AS DATE)
            ORDER BY Ngay
        """
    return query_all(sql, tuple(params))


def get_revenue_by_category(
    tu_ngay: str,
    den_ngay: str,
    channel_id: int | None = None,
) -> list[dict[str, Any]]:
    """Doanh thu tiền hàng theo nhóm sản phẩm (LOAISP) và nhóm Combo trong kỳ."""
    channel_filter = "AND dh.MaKenh = ?" if channel_id is not None else ""
    params: list[Any] = [tu_ngay, den_ngay]
    if channel_id is not None:
        params.append(channel_id)

    sql = f"""
        SELECT COALESCE(l.TenLoaiSP, N'Combo ưu đãi') AS NhomHang,
               SUM(ct.SoLuong) AS SoLuongBan,
               SUM(ct.SoLuong * ct.DonGiaBan) AS DoanhThu
        FROM HOADON hd
        JOIN DONHANG dh    ON dh.MaDonHang = hd.MaDonHang
        JOIN CT_DONHANG ct ON ct.MaDonHang = dh.MaDonHang
        LEFT JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        LEFT JOIN LOAISP l   ON l.MaLoaiSP = sp.MaLoaiSP
        WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
          {channel_filter}
        GROUP BY COALESCE(l.TenLoaiSP, N'Combo ưu đãi')
        ORDER BY DoanhThu DESC
    """
    return query_all(sql, tuple(params))


def get_revenue_by_payment_method(
    tu_ngay: str,
    den_ngay: str,
    channel_id: int | None = None,
) -> list[dict[str, Any]]:
    """Thống kê doanh thu theo phương thức thanh toán và trạng thái đối soát."""
    channel_filter = "AND dh.MaKenh = ?" if channel_id is not None else ""
    params: list[Any] = [tu_ngay, den_ngay]
    if channel_id is not None:
        params.append(channel_id)

    sql = f"""
        SELECT tt.PhuongThuc,
               COUNT(*) AS SoGiaoDich,
               SUM(tt.SoTien) AS TongTien,
               SUM(CASE WHEN tt.TrangThai = N'Thành công' THEN tt.SoTien ELSE 0 END) AS DaThuThanhCong,
               SUM(CASE WHEN tt.TrangThai = N'Thành công' THEN tt.SoTien ELSE 0 END) AS TienThanhCong,
               SUM(CASE WHEN tt.TrangThai = N'Chờ đối soát' THEN tt.SoTien ELSE 0 END) AS ChoDoiSoat,
               SUM(CASE WHEN tt.TrangThai = N'Chờ đối soát' THEN tt.SoTien ELSE 0 END) AS TienChoDoiSoat
        FROM THANHTOAN tt
        JOIN HOADON hd  ON hd.MaHoaDon = tt.MaHoaDon
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
          AND tt.TrangThai <> N'Hoàn tiền'
          {channel_filter}
        GROUP BY tt.PhuongThuc
        ORDER BY TongTien DESC
    """
    return query_all(sql, tuple(params))


def list_revenue_invoices(
    tu_ngay: str,
    den_ngay: str,
    channel_id: int | None = None,
) -> list[dict[str, Any]]:
    """Bảng kê chi tiết hóa đơn phát sinh trong kỳ báo cáo doanh thu."""
    channel_filter = "AND dh.MaKenh = ?" if channel_id is not None else ""
    params: list[Any] = [tu_ngay, den_ngay]
    if channel_id is not None:
        params.append(channel_id)

    sql = f"""
        SELECT hd.MaHoaDon, hd.MaDonHang, hd.NgayLap,
               kd.TenKenh, dh.LoaiPhucVu,
               nv.HoTen AS NhanVienLap,
               kh.HoTen AS TenKhachHang,
               km.TenKM,
               hd.TongTienHang, hd.TienGiamGia, hd.PhiGiaoHang,
               (hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS TongThanhToan,
               tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
        FROM HOADON hd
        JOIN DONHANG dh     ON dh.MaDonHang = hd.MaDonHang
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        JOIN NHANVIEN nv    ON nv.MaNhanVien = hd.MaNhanVienLap
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        LEFT JOIN KHUYENMAI km ON km.MaKM = hd.MaKM
        OUTER APPLY (
            SELECT TOP 1 PhuongThuc, TrangThai
            FROM THANHTOAN
            WHERE MaHoaDon = hd.MaHoaDon
            ORDER BY ThoiGian DESC
        ) tt
        WHERE hd.NgayLap >= ? AND hd.NgayLap < DATEADD(DAY, 1, CAST(? AS DATE))
          {channel_filter}
        ORDER BY hd.NgayLap DESC, hd.MaHoaDon DESC
    """
    return query_all(sql, tuple(params))


def compute_period_comparisons(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tính chênh lệch (VNĐ), tỷ lệ tăng/giảm (%) và xu hướng so với kỳ liền trước."""
    enriched: list[dict[str, Any]] = []
    prev_rev: int | None = None
    for row in rows:
        item = dict(row)
        cur_rev = int(round(float(item.get("DoanhThu") or 0)))
        item["DoanhThu"] = cur_rev
        if prev_rev is None:
            item["DoanhThuKyTruoc"] = None
            item["ChenhLech"] = None
            item["TyLeTangTruongPct"] = None
            item["XuHuong"] = "base"
            item["NhanXuHuong"] = "Kỳ gốc"
        else:
            diff = cur_rev - prev_rev
            pct = round((diff / prev_rev) * 100, 1) if prev_rev > 0 else (100.0 if cur_rev > 0 else 0.0)
            item["DoanhThuKyTruoc"] = prev_rev
            item["ChenhLech"] = diff
            item["TyLeTangTruongPct"] = pct
            if diff > 0:
                item["XuHuong"] = "up"
                item["NhanXuHuong"] = "Tăng"
            elif diff < 0:
                item["XuHuong"] = "down"
                item["NhanXuHuong"] = "Giảm"
            else:
                item["XuHuong"] = "flat"
                item["NhanXuHuong"] = "Không đổi"
        enriched.append(item)
        prev_rev = cur_rev
    return enriched


def get_monthly_revenue_comparison(channel_id: int | None = None) -> list[dict[str, Any]]:
    """Bảng so sánh doanh thu tất cả các tháng theo thứ tự thời gian (kèm tăng/giảm so với tháng trước)."""
    channel_filter = "WHERE dh.MaKenh = ?" if channel_id is not None else ""
    params: tuple[Any, ...] = (channel_id,) if channel_id is not None else ()
    sql = f"""
        SELECT FORMAT(hd.NgayLap, 'MM/yyyy') AS KyBaoCao,
               YEAR(hd.NgayLap) AS Nam,
               MONTH(hd.NgayLap) AS KySo,
               COUNT(*) AS SoHoaDon,
               SUM(hd.TongTienHang) AS TongTienHang,
               SUM(hd.TienGiamGia) AS TongGiamGia,
               SUM(hd.PhiGiaoHang) AS TongPhiGiao,
               SUM(hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS DoanhThu
        FROM HOADON hd
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        {channel_filter}
        GROUP BY YEAR(hd.NgayLap), MONTH(hd.NgayLap), FORMAT(hd.NgayLap, 'MM/yyyy')
        ORDER BY Nam ASC, KySo ASC
    """
    return compute_period_comparisons(query_all(sql, params))


def get_quarterly_revenue_comparison(channel_id: int | None = None) -> list[dict[str, Any]]:
    """Bảng so sánh doanh thu tất cả các quý theo thứ tự thời gian (kèm tăng/giảm so với quý trước)."""
    channel_filter = "WHERE dh.MaKenh = ?" if channel_id is not None else ""
    params: tuple[Any, ...] = (channel_id,) if channel_id is not None else ()
    sql = f"""
        SELECT CONCAT(N'Quý ', DATEPART(QUARTER, hd.NgayLap), '/', YEAR(hd.NgayLap)) AS KyBaoCao,
               YEAR(hd.NgayLap) AS Nam,
               DATEPART(QUARTER, hd.NgayLap) AS KySo,
               COUNT(*) AS SoHoaDon,
               SUM(hd.TongTienHang) AS TongTienHang,
               SUM(hd.TienGiamGia) AS TongGiamGia,
               SUM(hd.PhiGiaoHang) AS TongPhiGiao,
               SUM(hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS DoanhThu
        FROM HOADON hd
        JOIN DONHANG dh ON dh.MaDonHang = hd.MaDonHang
        {channel_filter}
        GROUP BY YEAR(hd.NgayLap), DATEPART(QUARTER, hd.NgayLap)
        ORDER BY Nam ASC, KySo ASC
    """
    return compute_period_comparisons(query_all(sql, params))


def get_best_sellers(
    limit: int = 8,
    tu_ngay: str | None = None,
    den_ngay: str | None = None,
    only_active: bool = False,
) -> list[dict[str, Any]]:
    """Trả về danh sách các món BEST SELLER bán chạy nhất (kèm ảnh, giá, số lượng bán & tỷ trọng)."""
    where_parts = ["dh.TrangThaiDon <> N'Đã hủy'"]
    params: list[Any] = [int(limit)]
    if only_active:
        where_parts.append("sp.TrangThai = N'Đang bán'")
    if tu_ngay and den_ngay:
        where_parts.append("dh.NgayDat >= ? AND dh.NgayDat < DATEADD(DAY, 1, CAST(? AS DATE))")
        params.extend([tu_ngay, den_ngay])

    where_sql = " AND ".join(where_parts)
    rows = query_all(
        f"""
        SELECT TOP (?) sp.MaSP, sp.TenSP, sp.DonGia, sp.DonViTinh, sp.HinhAnh, sp.MoTa,
               l.TenLoaiSP,
               SUM(ct.SoLuong) AS TongSoLuong,
               SUM(ct.SoLuong * ct.DonGiaBan) AS DoanhThu,
               COUNT(DISTINCT ct.MaDonHang) AS SoDonChuaMon
        FROM CT_DONHANG ct
        JOIN DONHANG dh ON dh.MaDonHang = ct.MaDonHang
        JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        JOIN LOAISP l   ON l.MaLoaiSP = sp.MaLoaiSP
        WHERE {where_sql}
        GROUP BY sp.MaSP, sp.TenSP, sp.DonGia, sp.DonViTinh, sp.HinhAnh, sp.MoTa, l.TenLoaiSP
        ORDER BY TongSoLuong DESC, DoanhThu DESC
        """,
        tuple(params),
    )
    total_rev = sum(int(r.get("DoanhThu") or 0) for r in rows)
    total_qty = sum(int(r.get("TongSoLuong") or 0) for r in rows)
    for idx, r in enumerate(rows, start=1):
        r["Hang"] = idx
        r["TyLeDoanhThuPct"] = round((int(r.get("DoanhThu") or 0) / total_rev) * 100, 1) if total_rev > 0 else 0.0
        r["TyLeSoLuongPct"] = round((int(r.get("TongSoLuong") or 0) / total_qty) * 100, 1) if total_qty > 0 else 0.0
    return rows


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
