"""Model quản lý nguyên vật liệu, nhà cung cấp, công thức, nhập – xuất kho theo lô và hao hụt."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from utils.db import AppDBError, db_cursor, execute_insert_identity, execute_write, query_all, query_one


# --- Tồn kho & Cảnh báo ---


def classify_expiry_status(days_left: int | None, warn_days: int = 7) -> dict[str, str]:
    """Phân loại điều kiện hạn sử dụng thành 4 mức cảnh báo trực quan."""
    if days_left is None:
        return {"code": "none", "label": "Chưa có lô tồn", "badge": "secondary", "row_class": ""}
    if days_left < 0:
        return {
            "code": "expired",
            "label": f"Đã hết hạn ({abs(days_left)} ngày)",
            "badge": "danger",
            "row_class": "table-danger",
        }
    if days_left == 0:
        return {
            "code": "urgent",
            "label": "Hết hạn hôm nay",
            "badge": "danger",
            "row_class": "table-danger",
        }
    if days_left <= 3:
        return {
            "code": "urgent",
            "label": f"Khẩn cấp (còn {days_left} ngày)",
            "badge": "danger",
            "row_class": "table-warning",
        }
    if days_left <= warn_days:
        return {
            "code": "warning",
            "label": f"Sắp hết hạn (còn {days_left} ngày)",
            "badge": "warning text-dark",
            "row_class": "table-warning",
        }
    return {
        "code": "safe",
        "label": f"Còn hạn ({days_left} ngày)",
        "badge": "success",
        "row_class": "",
    }


def list_stock_by_ingredient(ref_date: str | None = None, warn_days: int = 7) -> list[dict[str, Any]]:
    rows = query_all(
        """
        DECLARE @Ngay DATE = COALESCE(?, CAST(GETDATE() AS DATE));
        SELECT v.MaNL, v.TenNL, nl.NhomNL, v.DonViTinh, v.TonToiThieu, v.TonKho,
               nl.GhiChuBaoQuan,
               ISNULL((SELECT SUM(lo.SoLuongNhap) FROM vw_TonKhoTheoLo lo WHERE lo.MaNL = v.MaNL), 0) AS TongNhap,
               ISNULL((SELECT SUM(lo.DaXuat)      FROM vw_TonKhoTheoLo lo WHERE lo.MaNL = v.MaNL), 0) AS DaXuat,
               ISNULL((SELECT SUM(lo.HaoHut)      FROM vw_TonKhoTheoLo lo WHERE lo.MaNL = v.MaNL), 0) AS HaoHut,
               ISNULL((
                   SELECT SUM(
                       CASE
                           WHEN ct.MaSP IS NOT NULL THEN ct.SoLuong * c1.DinhMuc
                           ELSE ct.SoLuong * cb.SoLuong * c2.DinhMuc
                       END
                   )
                   FROM CT_DONHANG ct
                   JOIN DONHANG dh ON dh.MaDonHang = ct.MaDonHang
                   LEFT JOIN CONGTHUC c1 ON c1.MaSP = ct.MaSP AND c1.MaNL = v.MaNL
                   LEFT JOIN CT_COMBO cb ON cb.MaCombo = ct.MaCombo
                   LEFT JOIN CONGTHUC c2 ON c2.MaSP = cb.MaSP AND c2.MaNL = v.MaNL
                   WHERE dh.TrangThaiDon <> N'Đã hủy'
                     AND (c1.MaNL IS NOT NULL OR c2.MaNL IS NOT NULL)
               ), 0) AS TieuHaoTheoDon,
               COALESCE(
                   (SELECT MIN(lo.HanSuDung)
                    FROM vw_TonKhoTheoLo lo
                    WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0 AND lo.HanSuDung >= @Ngay),
                   (SELECT MIN(lo.HanSuDung)
                    FROM vw_TonKhoTheoLo lo
                    WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0)
               ) AS HanSuDungGanNhat,
               DATEDIFF(DAY, @Ngay, COALESCE(
                   (SELECT MIN(lo.HanSuDung)
                    FROM vw_TonKhoTheoLo lo
                    WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0 AND lo.HanSuDung >= @Ngay),
                   (SELECT MIN(lo.HanSuDung)
                    FROM vw_TonKhoTheoLo lo
                    WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0)
               )) AS SoNgayConLai,
               (SELECT COUNT(*)
                FROM vw_TonKhoTheoLo lo
                WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0 AND lo.HanSuDung < @Ngay) AS SoLoHetHan,
               (SELECT COUNT(*)
                FROM vw_TonKhoTheoLo lo
                WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0
                  AND lo.HanSuDung >= @Ngay AND lo.HanSuDung <= DATEADD(DAY, ?, @Ngay)) AS SoLoSapHetHan
        FROM vw_TonKhoNguyenLieu v
        JOIN NGUYENLIEU nl ON nl.MaNL = v.MaNL
        ORDER BY
            CASE WHEN (SELECT COUNT(*) FROM vw_TonKhoTheoLo lo WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0 AND lo.HanSuDung < @Ngay) > 0 THEN 0
                 WHEN (SELECT COUNT(*) FROM vw_TonKhoTheoLo lo WHERE lo.MaNL = v.MaNL AND lo.ConLai > 0 AND lo.HanSuDung >= @Ngay AND lo.HanSuDung <= DATEADD(DAY, ?, @Ngay)) > 0 THEN 1
                 WHEN v.TonKho < v.TonToiThieu THEN 2
                 ELSE 3 END,
            v.TenNL
        """,
        (ref_date, warn_days, warn_days),
    )
    for r in rows:
        days_val = int(r["SoNgayConLai"]) if r.get("SoNgayConLai") is not None else None
        r["ExpiryInfo"] = classify_expiry_status(days_val, warn_days=warn_days)
        ton_kho = float(r.get("TonKho") or 0)
        ton_min = float(r.get("TonToiThieu") or 0)
        r["DaDungThucTe"] = float(r.get("DaXuat") or 0) + float(r.get("HaoHut") or 0)
        r["ThieuSoVoiToiThieu"] = max(0.0, ton_min - ton_kho)
        r["TyLeTonPct"] = int(min(100, round((ton_kho / ton_min) * 100))) if ton_min > 0 else 100
    return rows


def list_stock_by_lot(
    only_remaining: bool = False,
    ref_date: str | None = None,
    warn_days: int = 7,
) -> list[dict[str, Any]]:
    where = "WHERE v.ConLai > 0" if only_remaining else ""
    rows = query_all(
        f"""
        DECLARE @Ngay DATE = COALESCE(?, CAST(GETDATE() AS DATE));
        SELECT v.MaLo, v.MaNL, v.TenNL, v.DonViTinh, v.HanSuDung,
               v.SoLuongNhap, v.DaXuat, v.HaoHut, v.ConLai,
               DATEDIFF(DAY, @Ngay, v.HanSuDung) AS SoNgayConLai
        FROM vw_TonKhoTheoLo v
        {where}
        ORDER BY v.HanSuDung ASC, v.MaLo ASC
        """,
        (ref_date,),
    )
    for r in rows:
        days_val = int(r["SoNgayConLai"]) if r.get("SoNgayConLai") is not None else None
        r["ExpiryInfo"] = classify_expiry_status(days_val, warn_days=warn_days)
    return rows


def list_expired_lots(ref_date: str | None = None) -> list[dict[str, Any]]:
    """Cảnh báo các lô nguyên liệu ĐÃ HẾT HẠN nhưng vẫn còn tồn kho (ConLai > 0)."""
    return query_all(
        """
        DECLARE @Ngay DATE = COALESCE(?, CAST(GETDATE() AS DATE));
        SELECT v.MaLo, v.MaNL, v.TenNL, v.DonViTinh, v.HanSuDung, v.ConLai,
               DATEDIFF(DAY, v.HanSuDung, @Ngay) AS SoNgayQuaHan
        FROM vw_TonKhoTheoLo v
        WHERE v.ConLai > 0
          AND v.HanSuDung < @Ngay
        ORDER BY v.HanSuDung ASC, v.MaLo ASC
        """,
        (ref_date,),
    )


def list_low_stock_alerts(ref_date: str | None = None) -> list[dict[str, Any]]:
    """Nguyên liệu có tồn kho (lô còn hạn) thấp hơn TonToiThieu."""
    return query_all(
        """
        DECLARE @Ngay DATE = COALESCE(?, CAST(GETDATE() AS DATE));
        SELECT nl.MaNL, nl.TenNL, nl.DonViTinh, nl.TonToiThieu,
               (SELECT ISNULL(SUM(v.ConLai), 0)
                FROM vw_TonKhoTheoLo v
                WHERE v.MaNL = nl.MaNL AND v.HanSuDung >= @Ngay) AS TonHienTai
        FROM NGUYENLIEU nl
        WHERE nl.TonToiThieu > (SELECT ISNULL(SUM(v.ConLai), 0)
                                FROM vw_TonKhoTheoLo v
                                WHERE v.MaNL = nl.MaNL AND v.HanSuDung >= @Ngay)
        ORDER BY nl.TenNL
        """,
        (ref_date,),
    )


def list_expiring_lots(days: int = 7, ref_date: str | None = None) -> list[dict[str, Any]]:
    """Cảnh báo lô nguyên liệu còn tồn sắp hết hạn trong vòng `days` ngày."""
    return query_all(
        """
        DECLARE @Ngay DATE = COALESCE(?, CAST(GETDATE() AS DATE));
        SELECT v.MaLo, v.TenNL, v.DonViTinh, v.HanSuDung, v.ConLai,
               DATEDIFF(DAY, @Ngay, v.HanSuDung) AS SoNgayConLai
        FROM vw_TonKhoTheoLo v
        WHERE v.ConLai > 0
          AND v.HanSuDung >= @Ngay
          AND v.HanSuDung <= DATEADD(DAY, ?, @Ngay)
        ORDER BY v.HanSuDung ASC
        """,
        (ref_date, days),
    )


# --- Nguyên vật liệu ---


def list_ingredients() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT MaNL, TenNL, NhomNL, DonViTinh, TonToiThieu, GhiChuBaoQuan
        FROM NGUYENLIEU
        ORDER BY NhomNL, TenNL
        """
    )


def create_ingredient(ten_nl: str, nhom_nl: str, dvt: str, ton_toi_thieu: float, ghi_chu: str | None) -> int:
    return execute_insert_identity(
        """
        INSERT INTO NGUYENLIEU (TenNL, NhomNL, DonViTinh, TonToiThieu, GhiChuBaoQuan)
        VALUES (?, ?, ?, ?, ?)
        """,
        (ten_nl.strip(), nhom_nl, dvt.strip(), ton_toi_thieu, ghi_chu or None),
    )


def update_ingredient(ma_nl: int, ten_nl: str, nhom_nl: str, dvt: str, ton_toi_thieu: float, ghi_chu: str | None) -> None:
    execute_write(
        """
        UPDATE NGUYENLIEU
        SET TenNL = ?, NhomNL = ?, DonViTinh = ?, TonToiThieu = ?, GhiChuBaoQuan = ?
        WHERE MaNL = ?
        """,
        (ten_nl.strip(), nhom_nl, dvt.strip(), ton_toi_thieu, ghi_chu or None, ma_nl),
    )


# --- Nhà cung cấp & Quan hệ cung cấp ---


def list_suppliers() -> list[dict[str, Any]]:
    return query_all("SELECT * FROM NCC ORDER BY MaNCC DESC")


def create_supplier(
    ten_ncc: str,
    dia_chi: str,
    sdt: str,
    nguoi_lien_he: str | None,
    dieu_khoan: str | None,
    ghi_chu: str | None,
) -> int:
    return execute_insert_identity(
        """
        INSERT INTO NCC (TenNCC, DiaChi, SoDienThoai, NguoiLienHe, DieuKhoanThanhToan, GhiChu)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ten_ncc.strip(), dia_chi.strip(), sdt.strip(), nguoi_lien_he or None, dieu_khoan or None, ghi_chu or None),
    )


def list_supplies() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT cc.MaNCC, ncc.TenNCC, cc.MaNL, nl.TenNL, nl.DonViTinh,
               cc.GiaThamKhao, cc.LaNCCChinh, cc.HopDongTuNgay, cc.HopDongDenNgay
        FROM CUNG_CAP cc
        JOIN NCC ncc ON ncc.MaNCC = cc.MaNCC
        JOIN NGUYENLIEU nl ON nl.MaNL = cc.MaNL
        ORDER BY nl.TenNL, cc.LaNCCChinh DESC
        """
    )


def upsert_supply(
    ma_ncc: int,
    ma_nl: int,
    gia_tham_khao: int,
    la_chinh: bool,
    tu_ngay: str | None,
    den_ngay: str | None,
) -> None:
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT 1 FROM CUNG_CAP WHERE MaNCC = ? AND MaNL = ?", (ma_ncc, ma_nl))
        if cur.fetchone():
            cur.execute(
                """
                UPDATE CUNG_CAP
                SET GiaThamKhao = ?, LaNCCChinh = ?, HopDongTuNgay = ?, HopDongDenNgay = ?
                WHERE MaNCC = ? AND MaNL = ?
                """,
                (gia_tham_khao, 1 if la_chinh else 0, tu_ngay or None, den_ngay or None, ma_ncc, ma_nl),
            )
        else:
            cur.execute(
                """
                INSERT INTO CUNG_CAP (MaNCC, MaNL, GiaThamKhao, LaNCCChinh, HopDongTuNgay, HopDongDenNgay)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ma_ncc, ma_nl, gia_tham_khao, 1 if la_chinh else 0, tu_ngay or None, den_ngay or None),
            )


# --- Công thức chế biến ---


def list_recipes() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT ct.MaSP, sp.TenSP, sp.DonViTinh AS DonViSP,
               ct.MaNL, nl.TenNL, nl.DonViTinh AS DonViNL, ct.DinhMuc
        FROM CONGTHUC ct
        JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        JOIN NGUYENLIEU nl ON nl.MaNL = ct.MaNL
        ORDER BY sp.TenSP, nl.TenNL
        """
    )


def upsert_recipe(ma_sp: int, ma_nl: int, dinh_muc: float) -> None:
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT 1 FROM CONGTHUC WHERE MaSP = ? AND MaNL = ?", (ma_sp, ma_nl))
        if cur.fetchone():
            cur.execute("UPDATE CONGTHUC SET DinhMuc = ? WHERE MaSP = ? AND MaNL = ?", (dinh_muc, ma_sp, ma_nl))
        else:
            cur.execute("INSERT INTO CONGTHUC (MaSP, MaNL, DinhMuc) VALUES (?, ?, ?)", (ma_sp, ma_nl, dinh_muc))


def delete_recipe(ma_sp: int, ma_nl: int) -> None:
    execute_write("DELETE FROM CONGTHUC WHERE MaSP = ? AND MaNL = ?", (ma_sp, ma_nl))


# --- Phiếu nhập kho theo lô ---


def list_import_receipts() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT pn.MaPhieuNhap, pn.NgayNhap, pn.TrangThaiDuyet, pn.NgayDuyet, pn.GhiChu,
               ncc.TenNCC,
               nvn.HoTen AS NhanVienNhap,
               nvd.HoTen AS NhanVienDuyet,
               (SELECT COUNT(*) FROM CT_PHIEUNHAPKHO ct WHERE ct.MaPhieuNhap = pn.MaPhieuNhap) AS SoLo,
               (SELECT MIN(ct.HanSuDung) FROM CT_PHIEUNHAPKHO ct WHERE ct.MaPhieuNhap = pn.MaPhieuNhap) AS HanSuDungSomNhat,
               (SELECT ISNULL(SUM(ct.SoLuongNhap * ct.DonGiaNhap), 0)
                FROM CT_PHIEUNHAPKHO ct WHERE ct.MaPhieuNhap = pn.MaPhieuNhap) AS TongGiaTri
        FROM PHIEUNHAPKHO pn
        JOIN NCC ncc ON ncc.MaNCC = pn.MaNCC
        JOIN NHANVIEN nvn ON nvn.MaNhanVien = pn.MaNhanVienNhap
        LEFT JOIN NHANVIEN nvd ON nvd.MaNhanVien = pn.MaNhanVienDuyet
        ORDER BY CASE pn.TrangThaiDuyet WHEN N'Chờ duyệt' THEN 0 ELSE 1 END, pn.MaPhieuNhap DESC
        """
    )


def get_import_receipt(ma_phieu_nhap: int) -> dict[str, Any] | None:
    pn = query_one(
        """
        SELECT pn.*, ncc.TenNCC, nvn.HoTen AS NhanVienNhap, nvd.HoTen AS NhanVienDuyet
        FROM PHIEUNHAPKHO pn
        JOIN NCC ncc ON ncc.MaNCC = pn.MaNCC
        JOIN NHANVIEN nvn ON nvn.MaNhanVien = pn.MaNhanVienNhap
        LEFT JOIN NHANVIEN nvd ON nvd.MaNhanVien = pn.MaNhanVienDuyet
        WHERE pn.MaPhieuNhap = ?
        """,
        (ma_phieu_nhap,),
    )
    if not pn:
        return None
    pn["ChiTiet"] = query_all(
        """
        SELECT ct.MaLo, ct.MaNL, nl.TenNL, nl.DonViTinh, ct.SoLuongNhap, ct.DonGiaNhap,
               (ct.SoLuongNhap * ct.DonGiaNhap) AS ThanhTien,
               ct.NgaySanXuat, ct.HanSuDung
        FROM CT_PHIEUNHAPKHO ct
        JOIN NGUYENLIEU nl ON nl.MaNL = ct.MaNL
        WHERE ct.MaPhieuNhap = ?
        ORDER BY ct.MaLo
        """,
        (ma_phieu_nhap,),
    )
    pn["TongGiaTri"] = sum(float(i["ThanhTien"]) for i in pn["ChiTiet"])
    return pn


def validate_lot_dates(
    ngay_nhap: str | date | None,
    ngay_sx: str | date | None,
    han_sd: str | date | None,
) -> tuple[str | None, str]:
    """Kiểm tra hợp lệ Ngày sản xuất & Ngày hết hạn của lô hàng nhập kho."""
    if not han_sd:
        raise AppDBError("Vui lòng nhập ngày hết hạn (Hạn sử dụng) cho từng lô hàng.")

    def _parse(val: str | date | None, label: str) -> date | None:
        if val is None or val == "":
            return None
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, date):
            return val
        try:
            return datetime.strptime(str(val).strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise AppDBError(f"{label} không đúng định dạng YYYY-MM-DD.") from exc

    d_nhap = _parse(ngay_nhap, "Ngày nhập") or date.today()
    d_sx = _parse(ngay_sx, "Ngày sản xuất")
    d_hsd = _parse(han_sd, "Ngày hết hạn")
    assert d_hsd is not None

    if d_sx is not None and d_hsd <= d_sx:
        raise AppDBError("Ngày hết hạn (Hạn sử dụng) phải lớn hơn Ngày sản xuất.")
    if d_hsd < d_nhap:
        raise AppDBError("Không thể nhập lô hàng đã hết hạn sử dụng (Hạn sử dụng nhỏ hơn Ngày nhập).")

    return (d_sx.isoformat() if d_sx else None, d_hsd.isoformat())


def create_import_receipt(
    ma_ncc: int,
    ma_nv_nhap: int,
    ngay_nhap: str | None,
    ghi_chu: str | None,
    lots: list[dict[str, Any]],
) -> int:
    if not lots:
        raise AppDBError("Phiếu nhập kho phải có ít nhất một lô nguyên liệu.")

    validated_lots: list[dict[str, Any]] = []
    for lot in lots:
        nsx_clean, hsd_clean = validate_lot_dates(ngay_nhap, lot.get("NgaySanXuat"), lot.get("HanSuDung"))
        validated_lots.append(
            {
                "MaNL": int(lot["MaNL"]),
                "SoLuongNhap": float(lot["SoLuongNhap"]),
                "DonGiaNhap": int(lot["DonGiaNhap"]),
                "NgaySanXuat": nsx_clean,
                "HanSuDung": hsd_clean,
            }
        )

    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO PHIEUNHAPKHO (NgayNhap, MaNCC, MaNhanVienNhap, TrangThaiDuyet, GhiChu)
            VALUES (COALESCE(?, CAST(GETDATE() AS DATE)), ?, ?, N'Chờ duyệt', ?);
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ngay_nhap or None, ma_ncc, ma_nv_nhap, ghi_chu or None),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_pn = int(cur.fetchone()[0])

        for lot in validated_lots:
            cur.execute(
                """
                INSERT INTO CT_PHIEUNHAPKHO
                    (MaPhieuNhap, MaNL, SoLuongNhap, DonGiaNhap, NgaySanXuat, HanSuDung)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    ma_pn,
                    lot["MaNL"],
                    lot["SoLuongNhap"],
                    lot["DonGiaNhap"],
                    lot["NgaySanXuat"],
                    lot["HanSuDung"],
                ),
            )
        return ma_pn


def update_import_lot_dates(
    ma_phieu_nhap: int,
    ma_lo: int,
    ngay_sx: str | None,
    han_sd: str,
) -> None:
    """Cập nhật Ngày SX & Ngày hết hạn cho lô thuộc phiếu nhập đang ở trạng thái Chờ duyệt."""
    pn = query_one(
        "SELECT NgayNhap, TrangThaiDuyet FROM PHIEUNHAPKHO WHERE MaPhieuNhap = ?",
        (ma_phieu_nhap,),
    )
    if not pn:
        raise AppDBError("Không tìm thấy phiếu nhập kho.")
    if pn["TrangThaiDuyet"] != "Chờ duyệt":
        raise AppDBError("Chỉ được sửa ngày hết hạn khi phiếu nhập đang ở trạng thái Chờ duyệt.")

    nsx_clean, hsd_clean = validate_lot_dates(pn["NgayNhap"], ngay_sx, han_sd)
    updated = execute_write(
        """
        UPDATE CT_PHIEUNHAPKHO
        SET NgaySanXuat = ?, HanSuDung = ?
        WHERE MaLo = ? AND MaPhieuNhap = ?
        """,
        (nsx_clean, hsd_clean, ma_lo, ma_phieu_nhap),
    )
    if updated == 0:
        raise AppDBError("Không tìm thấy lô hàng trong phiếu nhập này.")


def approve_import_receipt(ma_phieu_nhap: int, ma_nv_duyet: int, trang_thai: str) -> None:
    if trang_thai not in ("Đã duyệt", "Từ chối"):
        raise AppDBError("Trạng thái duyệt không hợp lệ.")
    execute_write(
        """
        UPDATE PHIEUNHAPKHO
        SET TrangThaiDuyet = ?, MaNhanVienDuyet = ?, NgayDuyet = CAST(GETDATE() AS DATE)
        WHERE MaPhieuNhap = ? AND TrangThaiDuyet = N'Chờ duyệt'
        """,
        (trang_thai, ma_nv_duyet, ma_phieu_nhap),
    )


# --- Phiếu xuất kho ---


def list_export_receipts() -> list[dict[str, Any]]:
    receipts = query_all(
        """
        SELECT px.MaPhieuXuat, px.NgayXuat, px.LyDoXuat, px.NguoiNhan, px.TrangThai,
               nv.HoTen AS NhanVienKho
        FROM PHIEUXUATKHO px
        JOIN NHANVIEN nv ON nv.MaNhanVien = px.MaNhanVienKho
        ORDER BY px.MaPhieuXuat DESC
        """
    )
    if not receipts:
        return receipts
    details = query_all(
        """
        SELECT ct.MaPhieuXuat, ct.MaLo, ct.SoLuongXuat, nl.TenNL, nl.DonViTinh, lo.HanSuDung
        FROM CT_PHIEUXUATKHO ct
        JOIN CT_PHIEUNHAPKHO lo ON lo.MaLo = ct.MaLo
        JOIN NGUYENLIEU nl ON nl.MaNL = lo.MaNL
        ORDER BY ct.MaPhieuXuat, ct.MaLo
        """
    )
    by_px: dict[int, list[dict[str, Any]]] = {}
    for d in details:
        by_px.setdefault(int(d["MaPhieuXuat"]), []).append(d)
    for r in receipts:
        r["ChiTiet"] = by_px.get(int(r["MaPhieuXuat"]), [])
    return receipts


def create_export_receipt(
    ly_do_xuat: str,
    ma_nv_kho: int,
    nguoi_nhan: str | None,
    items: list[tuple[int, float]],
) -> int:
    """Lập phiếu xuất kho theo lô — chặn lô đã hết hạn & trigger tự chặn lô chưa duyệt/vượt tồn."""
    if not items:
        raise AppDBError("Phiếu xuất kho phải có ít nhất một lô nguyên liệu.")
    with db_cursor(commit=True) as cur:
        # Kiểm tra điều kiện hạn sử dụng của từng lô trước khi xuất
        for ma_lo, _so_luong in items:
            cur.execute(
                """
                SELECT lo.HanSuDung, nl.TenNL
                FROM CT_PHIEUNHAPKHO lo
                JOIN NGUYENLIEU nl ON nl.MaNL = lo.MaNL
                WHERE lo.MaLo = ?
                """,
                (int(ma_lo),),
            )
            lot_row = cur.fetchone()
            if lot_row and lot_row[0] is not None:
                hsd = lot_row[0].date() if isinstance(lot_row[0], datetime) else lot_row[0]
                if hsd < date.today():
                    raise AppDBError(
                        f"Lô #{ma_lo} ({lot_row[1]}) đã hết hạn sử dụng ({hsd.strftime('%d/%m/%Y')}), "
                        "không được xuất kho! Vui lòng chuyển sang mục Ghi nhận hao hụt (Quá hạn)."
                    )

        cur.execute(
            """
            INSERT INTO PHIEUXUATKHO (LyDoXuat, MaNhanVienKho, NguoiNhan, TrangThai)
            VALUES (?, ?, ?, N'Phiếu tạm');
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ly_do_xuat.strip(), ma_nv_kho, nguoi_nhan or None),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_px = int(cur.fetchone()[0])

        for ma_lo, so_luong in items:
            cur.execute(
                "INSERT INTO CT_PHIEUXUATKHO (MaPhieuXuat, MaLo, SoLuongXuat) VALUES (?, ?, ?)",
                (ma_px, int(ma_lo), float(so_luong)),
            )
        return ma_px


def confirm_export_receipt(ma_phieu_xuat: int) -> None:
    execute_write(
        "UPDATE PHIEUXUATKHO SET TrangThai = N'Đã xác nhận' WHERE MaPhieuXuat = ?",
        (ma_phieu_xuat,),
    )


# --- Hao hụt ---


def list_losses() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT hh.MaHaoHut, hh.MaLo, hh.SoLuongHaoHut, hh.LyDo, hh.NgayGhiNhan,
               nl.TenNL, nl.DonViTinh, lo.HanSuDung,
               nvg.HoTen AS NguoiGhiNhan,
               nvd.HoTen AS NguoiDuyet
        FROM HAOHUT hh
        JOIN CT_PHIEUNHAPKHO lo ON lo.MaLo = hh.MaLo
        JOIN NGUYENLIEU nl ON nl.MaNL = lo.MaNL
        JOIN NHANVIEN nvg ON nvg.MaNhanVien = hh.MaNhanVienGhiNhan
        LEFT JOIN NHANVIEN nvd ON nvd.MaNhanVien = hh.MaNhanVienDuyet
        ORDER BY CASE WHEN hh.MaNhanVienDuyet IS NULL THEN 0 ELSE 1 END, hh.MaHaoHut DESC
        """
    )


def create_loss(ma_lo: int, so_luong: float, ly_do: str, ma_nv_ghi: int) -> int:
    # Kiểm tra lô thuộc phiếu đã duyệt và không ghi hao hụt vượt tồn còn lại
    lot = query_one("SELECT ConLai FROM vw_TonKhoTheoLo WHERE MaLo = ?", (ma_lo,))
    if not lot:
        raise AppDBError("Lô nguyên liệu chưa được duyệt nhập kho nên không thể ghi nhận hao hụt.", code=50050)
    if float(so_luong) > float(lot["ConLai"]):
        raise AppDBError("Số lượng hao hụt vượt quá tồn kho còn lại của lô.", code=50051)
    return execute_insert_identity(
        """
        INSERT INTO HAOHUT (MaLo, SoLuongHaoHut, LyDo, MaNhanVienGhiNhan)
        VALUES (?, ?, ?, ?)
        """,
        (ma_lo, so_luong, ly_do, ma_nv_ghi),
    )


def approve_loss(ma_hao_hut: int, ma_nv_duyet: int) -> None:
    execute_write(
        "UPDATE HAOHUT SET MaNhanVienDuyet = ? WHERE MaHaoHut = ? AND MaNhanVienDuyet IS NULL",
        (ma_nv_duyet, ma_hao_hut),
    )
