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


def list_recipes_grouped_by_dish(
    category_id: int | None = None,
    search: str | None = None,
    only_shortage: bool = False,
) -> list[dict[str, Any]]:
    """Trả về công thức định lượng cụ thể gom nhóm theo từng món ăn kèm tồn kho thực tế và ước tính số phần làm được."""
    where_sp = ["sp.TrangThai = N'Đang bán'"]
    params: list[Any] = []
    if category_id:
        where_sp.append("sp.MaLoaiSP = ?")
        params.append(category_id)
    if search:
        where_sp.append("(sp.TenSP LIKE ? OR lsp.TenLoaiSP LIKE ?)")
        like = f"%{search.strip()}%"
        params.extend([like, like])

    dishes = query_all(
        f"""
        SELECT sp.MaSP, sp.TenSP, sp.DonViTinh, sp.DonGia, sp.MoTa, sp.HinhAnh,
               sp.MaLoaiSP AS MaLoai, lsp.TenLoaiSP AS TenLoai
        FROM SANPHAM sp
        JOIN LOAISP lsp ON lsp.MaLoaiSP = sp.MaLoaiSP
        WHERE {' AND '.join(where_sp)}
        ORDER BY lsp.MaLoaiSP, sp.TenSP
        """,
        tuple(params),
    )
    if not dishes:
        return []

    recipe_rows = query_all(
        """
        SELECT ct.MaSP, ct.MaNL, ct.DinhMuc,
               nl.TenNL, nl.NhomNL, nl.DonViTinh AS DonViNL, nl.TonToiThieu, nl.GhiChuBaoQuan,
               ISNULL(v.TonKho, 0) AS TonKho
        FROM CONGTHUC ct
        JOIN NGUYENLIEU nl ON nl.MaNL = ct.MaNL
        LEFT JOIN vw_TonKhoNguyenLieu v ON v.MaNL = ct.MaNL
        ORDER BY ct.MaSP, nl.TenNL
        """
    )

    by_sp: dict[int, list[dict[str, Any]]] = {}
    for row in recipe_rows:
        dinh_muc = float(row["DinhMuc"] or 0)
        ton_kho = float(row["TonKho"] or 0)
        ton_min = float(row["TonToiThieu"] or 0)
        max_servings = int(ton_kho // dinh_muc) if dinh_muc > 0 else 0
        is_out = dinh_muc > 0 and ton_kho < dinh_muc
        is_low = (not is_out) and (ton_kho < ton_min)
        suggested_qty = round(max(ton_min - ton_kho, dinh_muc * 20, 1.0), 2)
        item = dict(row)
        item["DinhMucNum"] = dinh_muc
        item["TonKhoNum"] = ton_kho
        item["TonToiThieuNum"] = ton_min
        item["MaxServings"] = max_servings
        item["IsOutOfStock"] = is_out
        item["IsLowStock"] = is_low
        item["SuggestedQty"] = suggested_qty
        if is_out:
            item["StockStatus"] = {"code": "out", "label": "Hết / Không đủ 1 phần", "badge": "danger"}
        elif is_low:
            item["StockStatus"] = {"code": "low", "label": "Sắp hết (dưới tối thiểu)", "badge": "warning text-dark"}
        else:
            item["StockStatus"] = {"code": "ok", "label": "Đủ chế biến", "badge": "success"}
        by_sp.setdefault(int(row["MaSP"]), []).append(item)

    result: list[dict[str, Any]] = []
    for sp in dishes:
        ing_list = by_sp.get(int(sp["MaSP"]), [])
        out_count = sum(1 for i in ing_list if i["IsOutOfStock"])
        low_count = sum(1 for i in ing_list if i["IsLowStock"])
        dish_max = min((i["MaxServings"] for i in ing_list), default=None)
        if only_shortage and out_count == 0 and low_count == 0:
            continue
        dish = dict(sp)
        dish["Ingredients"] = ing_list
        dish["MaxServings"] = dish_max
        dish["OutCount"] = out_count
        dish["LowCount"] = low_count
        if not ing_list:
            dish["DishStatus"] = {"code": "none", "label": "Chưa khai báo công thức", "badge": "secondary"}
        elif out_count > 0:
            dish["DishStatus"] = {"code": "out", "label": f"Thiếu {out_count} NL (không đủ nấu)", "badge": "danger"}
        elif low_count > 0:
            dish["DishStatus"] = {"code": "low", "label": f"{low_count} NL sắp hết", "badge": "warning text-dark"}
        else:
            dish["DishStatus"] = {"code": "ok", "label": f"Đủ NL (~{dish_max} phần)", "badge": "success"}
        result.append(dish)

    result.sort(key=lambda d: (0 if d["OutCount"] > 0 else (1 if d["LowCount"] > 0 else 2), d["TenLoai"], d["TenSP"]))
    return result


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


def list_orders_for_fefo_export(limit: int = 30) -> list[dict[str, Any]]:
    """Danh sách đơn hàng gần đây chưa hủy để xuất kho tự động theo định mức FEFO."""
    return query_all(
        """
        SELECT TOP (?) dh.MaDonHang, dh.NgayDat, dh.TrangThaiDon, dh.LoaiPhucVu,
               ISNULL(kh.HoTen, N'Khách vãng lai') AS KhachHang
        FROM DONHANG dh
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        WHERE dh.TrangThaiDon <> N'Đã hủy'
        ORDER BY dh.MaDonHang DESC
        """,
        (limit,),
    )


def list_products_with_recipes() -> list[dict[str, Any]]:
    """Danh sách sản phẩm đã khai báo công thức định mức (CONGTHUC)."""
    return query_all(
        """
        SELECT DISTINCT sp.MaSP, sp.TenSP, sp.DonViTinh
        FROM SANPHAM sp
        JOIN CONGTHUC c ON c.MaSP = sp.MaSP
        ORDER BY sp.TenSP
        """
    )


def create_export_by_recipe_fefo(
    ma_nv_kho: int,
    ma_don_hang: int | None = None,
    ma_sp: int | None = None,
    so_luong_sp: int = 1,
    nguoi_nhan: str | None = None,
    ly_do_xuat: str | None = None,
) -> dict[str, Any]:
    """Gọi sp_XuatKhoTheoDinhMucFEFO để tự động tính định mức CONGTHUC và xuất lô FEFO."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            DECLARE @OutPX INT;
            EXEC dbo.sp_XuatKhoTheoDinhMucFEFO
                @MaDonHang     = ?,
                @MaSP          = ?,
                @SoLuongSP     = ?,
                @MaNhanVienKho = ?,
                @NguoiNhan     = ?,
                @LyDoXuat      = ?,
                @MaPhieuXuat   = @OutPX OUTPUT;
            SELECT @OutPX AS MaPhieuXuat;
            """,
            (
                int(ma_don_hang) if ma_don_hang is not None else None,
                int(ma_sp) if ma_sp is not None else None,
                int(so_luong_sp),
                int(ma_nv_kho),
                (nguoi_nhan or "").strip() or None,
                (ly_do_xuat or "").strip() or None,
            ),
        )
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        if not row or row[0] is None:
            raise AppDBError("Không thể tạo phiếu xuất kho tự động theo định mức FEFO.")
        ma_px = int(row[0])

    details = query_all(
        """
        SELECT ct.MaLo, ct.SoLuongXuat, nl.TenNL, nl.DonViTinh, lo.HanSuDung
        FROM CT_PHIEUXUATKHO ct
        JOIN CT_PHIEUNHAPKHO lo ON lo.MaLo = ct.MaLo
        JOIN NGUYENLIEU nl ON nl.MaNL = lo.MaNL
        WHERE ct.MaPhieuXuat = ?
        ORDER BY lo.HanSuDung ASC, ct.MaLo ASC
        """,
        (ma_px,),
    )
    return {"MaPhieuXuat": ma_px, "ChiTiet": details}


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


# --- Chu trình Bếp <-> Kho: Yêu cầu bổ sung nguyên liệu (YEUCAU_BOSUNG_NL) ---


_REPLENISH_TABLE_READY = False


def ensure_replenishment_table() -> None:
    """Đảm bảo bảng YEUCAU_BOSUNG_NL tồn tại (tự tạo an toàn nếu môi trường chưa chạy migration)."""
    global _REPLENISH_TABLE_READY
    if _REPLENISH_TABLE_READY:
        return
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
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
            END
            """
        )
    _REPLENISH_TABLE_READY = True


def allocate_fefo_lots(lots: list[dict[str, Any]], required_qty: float) -> list[tuple[int, float]]:
    """Phân bổ số lượng xuất theo nguyên tắc FEFO (lô còn hạn sớm nhất xuất trước)."""
    if required_qty <= 0:
        raise AppDBError("Số lượng xuất bổ sung phải lớn hơn 0.")
    remaining = round(float(required_qty), 4)
    allocations: list[tuple[int, float]] = []
    for lot in lots:
        avail = round(float(lot.get("ConLai") or 0), 4)
        if avail <= 0:
            continue
        take = round(min(avail, remaining), 2)
        if take <= 0:
            continue
        allocations.append((int(lot["MaLo"]), take))
        remaining = round(remaining - take, 4)
        if remaining <= 0.0001:
            break
    if remaining > 0.0001:
        total_avail = round(sum(max(0.0, float(l.get("ConLai") or 0)) for l in lots), 2)
        raise AppDBError(
            f"Kho không đủ tồn khả dụng còn hạn để xuất đủ {required_qty:g} (hiện chỉ còn {total_avail:g}). "
            "Vui lòng chuyển trạng thái 'Chờ nhập hàng NCC' để lập phiếu nhập bổ sung."
        )
    return allocations


def list_replenishment_requests(
    status: str | None = None,
    only_open: bool = False,
) -> list[dict[str, Any]]:
    """Liệt kê phiếu yêu cầu bổ sung nguyên liệu giữa Bếp và Kho kèm tồn kho hiện tại và NCC chính."""
    ensure_replenishment_table()
    where: list[str] = []
    params: list[Any] = []
    if status:
        where.append("yc.TrangThai = ?")
        params.append(status)
    elif only_open:
        where.append("yc.TrangThai NOT IN (N'Bếp đã nhận đủ', N'Đã hủy')")
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    return query_all(
        f"""
        SELECT yc.MaYeuCau, yc.MaNL, yc.MaSP, yc.SoLuongYeuCau, yc.MucDoUuTien, yc.TrangThai,
               yc.MaNhanVienBep, yc.MaNhanVienKho, yc.MaPhieuXuat,
               yc.LyDo, yc.PhanHoiKho, yc.ThoiGianYeuCau, yc.ThoiGianXuLy, yc.ThoiGianHoanTat,
               nl.TenNL, nl.DonViTinh, nl.TonToiThieu, nl.NhomNL,
               sp.TenSP,
               nvb.HoTen AS NhanVienBep,
               nvk.HoTen AS NhanVienKho,
               px.TrangThai AS TrangThaiPhieuXuat,
               ISNULL(v.TonKho, 0) AS TonKhoHienTai,
               (SELECT TOP 1 ncc.MaNCC
                FROM CUNG_CAP cc
                JOIN NCC ncc ON ncc.MaNCC = cc.MaNCC
                WHERE cc.MaNL = yc.MaNL
                ORDER BY cc.LaNCCChinh DESC, cc.MaNCC ASC) AS MaNCCChinh,
               (SELECT TOP 1 ncc.TenNCC
                FROM CUNG_CAP cc
                JOIN NCC ncc ON ncc.MaNCC = cc.MaNCC
                WHERE cc.MaNL = yc.MaNL
                ORDER BY cc.LaNCCChinh DESC, cc.MaNCC ASC) AS TenNCCChinh
        FROM dbo.YEUCAU_BOSUNG_NL yc
        JOIN NGUYENLIEU nl ON nl.MaNL = yc.MaNL
        LEFT JOIN SANPHAM sp ON sp.MaSP = yc.MaSP
        JOIN NHANVIEN nvb ON nvb.MaNhanVien = yc.MaNhanVienBep
        LEFT JOIN NHANVIEN nvk ON nvk.MaNhanVien = yc.MaNhanVienKho
        LEFT JOIN PHIEUXUATKHO px ON px.MaPhieuXuat = yc.MaPhieuXuat
        LEFT JOIN vw_TonKhoNguyenLieu v ON v.MaNL = yc.MaNL
        {where_sql}
        ORDER BY
            CASE yc.TrangThai
                WHEN N'Chờ kho xử lý' THEN 0
                WHEN N'Đang chuẩn bị xuất' THEN 1
                WHEN N'Chờ nhập hàng NCC' THEN 2
                WHEN N'Đã xuất sang bếp' THEN 3
                WHEN N'Bếp đã nhận đủ' THEN 4
                ELSE 5
            END,
            CASE yc.MucDoUuTien WHEN N'Khẩn cấp' THEN 0 ELSE 1 END,
            yc.MaYeuCau DESC
        """,
        tuple(params),
    )


def count_replenishment_summary() -> dict[str, int]:
    """Đếm nhanh các phiếu đang chờ kho xử lý và đang chờ bếp xác nhận để hiện badge cảnh báo."""
    ensure_replenishment_table()
    row = query_one(
        """
        SELECT
            SUM(CASE WHEN TrangThai IN (N'Chờ kho xử lý', N'Đang chuẩn bị xuất', N'Chờ nhập hàng NCC') THEN 1 ELSE 0 END) AS ChoKhoXuLy,
            SUM(CASE WHEN TrangThai = N'Chờ kho xử lý' AND MucDoUuTien = N'Khẩn cấp' THEN 1 ELSE 0 END) AS KhanCap,
            SUM(CASE WHEN TrangThai = N'Đã xuất sang bếp' THEN 1 ELSE 0 END) AS ChoBepXacNhan,
            SUM(CASE WHEN TrangThai = N'Chờ nhập hàng NCC' THEN 1 ELSE 0 END) AS ChoNhapNCC
        FROM dbo.YEUCAU_BOSUNG_NL
        """
    )
    if not row:
        return {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}
    return {
        "ChoKhoXuLy": int(row["ChoKhoXuLy"] or 0),
        "KhanCap": int(row["KhanCap"] or 0),
        "ChoBepXacNhan": int(row["ChoBepXacNhan"] or 0),
        "ChoNhapNCC": int(row["ChoNhapNCC"] or 0),
    }


def create_replenishment_request(
    ma_nl: int,
    so_luong: float,
    muc_do_uu_tien: str,
    ma_nv_bep: int,
    ly_do: str | None = None,
    ma_sp: int | None = None,
) -> int:
    """Bước 1: Nhân viên bếp tạo yêu cầu bổ sung nguyên liệu gửi thẳng sang bộ phận Kho."""
    ensure_replenishment_table()
    if so_luong <= 0:
        raise AppDBError("Số lượng nguyên liệu yêu cầu phải lớn hơn 0.")
    if muc_do_uu_tien not in ("Khẩn cấp", "Bình thường"):
        muc_do_uu_tien = "Khẩn cấp"
    return execute_insert_identity(
        """
        INSERT INTO dbo.YEUCAU_BOSUNG_NL
            (MaNL, MaSP, SoLuongYeuCau, MucDoUuTien, TrangThai, MaNhanVienBep, LyDo)
        VALUES (?, ?, ?, ?, N'Chờ kho xử lý', ?, ?)
        """,
        (int(ma_nl), int(ma_sp) if ma_sp else None, round(float(so_luong), 2), muc_do_uu_tien, int(ma_nv_bep), (ly_do or "").strip() or None),
    )


def warehouse_update_replenishment_status(
    ma_yeu_cau: int,
    trang_thai_moi: str,
    ma_nv_kho: int,
    phan_hoi_kho: str | None = None,
) -> None:
    """Bước 2A/2B: Nhân viên kho tiếp nhận chuẩn bị xuất hoặc báo hết trong kho (chờ nhập hàng NCC)."""
    ensure_replenishment_table()
    if trang_thai_moi not in ("Đang chuẩn bị xuất", "Chờ nhập hàng NCC", "Đã hủy"):
        raise AppDBError("Trạng thái cập nhật của kho không hợp lệ.")
    row = query_one("SELECT TrangThai FROM dbo.YEUCAU_BOSUNG_NL WHERE MaYeuCau = ?", (ma_yeu_cau,))
    if not row:
        raise AppDBError(f"Không tìm thấy phiếu yêu cầu #{ma_yeu_cau}.")
    if row["TrangThai"] in ("Bếp đã nhận đủ", "Đã hủy"):
        raise AppDBError("Phiếu yêu cầu đã kết thúc, không thể thay đổi trạng thái.")
    if trang_thai_moi == "Đã hủy" and row["TrangThai"] == "Đã xuất sang bếp":
        raise AppDBError("Phiếu đã lập phiếu xuất kho sang bếp, không thể hủy.")

    execute_write(
        """
        UPDATE dbo.YEUCAU_BOSUNG_NL
        SET TrangThai = ?,
            MaNhanVienKho = ?,
            PhanHoiKho = COALESCE(?, PhanHoiKho),
            ThoiGianXuLy = GETDATE(),
            ThoiGianHoanTat = CASE WHEN ? = N'Đã hủy' THEN GETDATE() ELSE ThoiGianHoanTat END
        WHERE MaYeuCau = ?
        """,
        (trang_thai_moi, int(ma_nv_kho), (phan_hoi_kho or "").strip() or None, trang_thai_moi, int(ma_yeu_cau)),
    )


def warehouse_fulfill_replenishment_fefo(
    ma_yeu_cau: int,
    ma_nv_kho: int,
    phan_hoi_kho: str | None = None,
    custom_ma_lo: int | None = None,
    so_luong_thuc_xuat: float | None = None,
) -> int:
    """Bước 3: Nhân viên kho xuất nguyên liệu sang bếp theo lô FEFO (tự động lập PHIEUXUATKHO & CT_PHIEUXUATKHO)."""
    ensure_replenishment_table()
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT yc.MaYeuCau, yc.MaNL, yc.SoLuongYeuCau, yc.TrangThai,
                   nl.TenNL, nl.DonViTinh, nvb.HoTen AS NhanVienBep
            FROM dbo.YEUCAU_BOSUNG_NL yc
            JOIN NGUYENLIEU nl ON nl.MaNL = yc.MaNL
            JOIN NHANVIEN nvb ON nvb.MaNhanVien = yc.MaNhanVienBep
            WHERE yc.MaYeuCau = ?
            """,
            (int(ma_yeu_cau),),
        )
        req = cur.fetchone()
        if not req:
            raise AppDBError(f"Không tìm thấy phiếu yêu cầu #{ma_yeu_cau}.")
        if req[3] not in ("Chờ kho xử lý", "Đang chuẩn bị xuất", "Chờ nhập hàng NCC"):
            raise AppDBError(f"Phiếu #{ma_yeu_cau} đang ở trạng thái '{req[3]}', không thể xuất kho lại.")

        ma_nl = int(req[1])
        qty_needed = round(float(so_luong_thuc_xuat if so_luong_thuc_xuat and so_luong_thuc_xuat > 0 else req[2]), 2)
        ten_nl = req[4]
        nv_bep = req[6]

        if custom_ma_lo:
            cur.execute(
                """
                SELECT v.MaLo, v.ConLai, v.HanSuDung
                FROM vw_TonKhoTheoLo v
                WHERE v.MaLo = ? AND v.MaNL = ? AND v.ConLai > 0
                """,
                (int(custom_ma_lo), ma_nl),
            )
            lot_row = cur.fetchone()
            if not lot_row:
                raise AppDBError("Lô đã chọn không hợp lệ, chưa duyệt hoặc không còn tồn cho nguyên liệu này.")
            hsd = lot_row[2].date() if isinstance(lot_row[2], datetime) else lot_row[2]
            if hsd < date.today():
                raise AppDBError(f"Lô #{custom_ma_lo} ({ten_nl}) đã hết hạn ({hsd.strftime('%d/%m/%Y')}), không thể xuất cho bếp!")
            if float(lot_row[1]) < qty_needed:
                raise AppDBError(f"Lô #{custom_ma_lo} chỉ còn {float(lot_row[1]):g}, không đủ xuất {qty_needed:g}.")
            allocations = [(int(custom_ma_lo), qty_needed)]
        else:
            cur.execute(
                """
                SELECT v.MaLo, v.ConLai, v.HanSuDung
                FROM vw_TonKhoTheoLo v
                WHERE v.MaNL = ? AND v.ConLai > 0 AND v.HanSuDung >= CAST(GETDATE() AS DATE)
                ORDER BY v.HanSuDung ASC, v.MaLo ASC
                """,
                (ma_nl,),
            )
            lot_dicts = [{"MaLo": int(r[0]), "ConLai": float(r[1]), "HanSuDung": r[2]} for r in cur.fetchall()]
            allocations = allocate_fefo_lots(lot_dicts, qty_needed)

        ly_do_xuat = f"Bổ sung bếp theo yêu cầu #{ma_yeu_cau}"
        cur.execute(
            """
            INSERT INTO PHIEUXUATKHO (LyDoXuat, MaNhanVienKho, NguoiNhan, TrangThai)
            VALUES (?, ?, ?, N'Phiếu tạm');
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ly_do_xuat, int(ma_nv_kho), nv_bep),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_px = int(cur.fetchone()[0])

        for ma_lo, qty_take in allocations:
            cur.execute(
                "INSERT INTO CT_PHIEUXUATKHO (MaPhieuXuat, MaLo, SoLuongXuat) VALUES (?, ?, ?)",
                (ma_px, int(ma_lo), float(qty_take)),
            )

        lot_summary = ", ".join(f"Lô #{ml} ({q:g})" for ml, q in allocations)
        note = (phan_hoi_kho or "").strip() or f"Đã xuất theo FEFO: {lot_summary}"
        cur.execute(
            """
            UPDATE dbo.YEUCAU_BOSUNG_NL
            SET TrangThai = N'Đã xuất sang bếp',
                MaNhanVienKho = ?,
                MaPhieuXuat = ?,
                PhanHoiKho = ?,
                ThoiGianXuLy = GETDATE()
            WHERE MaYeuCau = ?
            """,
            (int(ma_nv_kho), ma_px, note, int(ma_yeu_cau)),
        )
        return ma_px


def kitchen_confirm_replenishment_received(ma_yeu_cau: int, ma_nv_bep: int) -> None:
    """Bước 4: Nhân viên bếp xác nhận đã nhận đủ nguyên liệu từ kho -> hoàn tất phiếu & chốt PHIEUXUATKHO."""
    ensure_replenishment_table()
    with db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT TrangThai, MaPhieuXuat FROM dbo.YEUCAU_BOSUNG_NL WHERE MaYeuCau = ?",
            (int(ma_yeu_cau),),
        )
        row = cur.fetchone()
        if not row:
            raise AppDBError(f"Không tìm thấy phiếu yêu cầu #{ma_yeu_cau}.")
        if row[0] != "Đã xuất sang bếp":
            raise AppDBError("Chỉ xác nhận nhận đủ khi kho đã chuyển trạng thái 'Đã xuất sang bếp'.")

        cur.execute(
            """
            UPDATE dbo.YEUCAU_BOSUNG_NL
            SET TrangThai = N'Bếp đã nhận đủ',
                ThoiGianHoanTat = GETDATE()
            WHERE MaYeuCau = ?
            """,
            (int(ma_yeu_cau),),
        )
        if row[1] is not None:
            cur.execute(
                "UPDATE PHIEUXUATKHO SET TrangThai = N'Đã xác nhận' WHERE MaPhieuXuat = ?",
                (int(row[1]),),
            )


def cancel_replenishment_request(ma_yeu_cau: int, ly_do_huy: str | None = None) -> None:
    """Cho phép Bếp hủy phiếu yêu cầu khi kho chưa xuất hàng."""
    ensure_replenishment_table()
    row = query_one("SELECT TrangThai FROM dbo.YEUCAU_BOSUNG_NL WHERE MaYeuCau = ?", (int(ma_yeu_cau),))
    if not row:
        raise AppDBError(f"Không tìm thấy phiếu yêu cầu #{ma_yeu_cau}.")
    if row["TrangThai"] in ("Đã xuất sang bếp", "Bếp đã nhận đủ", "Đã hủy"):
        raise AppDBError("Không thể hủy phiếu đã xuất kho hoặc đã hoàn tất.")
    execute_write(
        """
        UPDATE dbo.YEUCAU_BOSUNG_NL
        SET TrangThai = N'Đã hủy',
            PhanHoiKho = COALESCE(?, N'Bếp đã hủy yêu cầu'),
            ThoiGianHoanTat = GETDATE()
        WHERE MaYeuCau = ?
        """,
        ((ly_do_huy or "").strip() or None, int(ma_yeu_cau)),
    )


def get_global_urgent_alerts(warn_days: int = 3) -> dict[str, Any]:
    """Tổng hợp tất cả cảnh báo khẩn cấp (Yêu cầu bếp khẩn, Lô hết hạn / sắp hết hạn, Nguyên liệu hết / dưới tồn)
    để hiển thị nổi bật cỡ lớn giữa màn hình cho Quản lý, Nhân viên kho và Nhân viên bếp.
    """
    expired_lots = list_expired_lots()
    expiring_lots = list_expiring_lots(days=warn_days)
    low_stock = list_low_stock_alerts()
    pending_reqs = [
        r for r in list_replenishment_requests()
        if r.get("TrangThai") in ("Chờ kho xử lý", "Đang chuẩn bị xuất", "Chờ nhập hàng NCC")
    ]
    urgent_reqs = [r for r in pending_reqs if r.get("MucDoUuTien") == "Khẩn cấp"]
    out_of_stock = [s for s in low_stock if float(s.get("TonHienTai") or 0) <= 0]

    total_count = len(urgent_reqs) + len(expired_lots) + len(expiring_lots) + len(low_stock)
    sig_parts = [
        f"u:{len(urgent_reqs)}:{','.join(str(r['MaYeuCau']) for r in urgent_reqs[:5])}",
        f"ex:{len(expired_lots)}:{','.join(str(l['MaLo']) for l in expired_lots[:5])}",
        f"soon:{len(expiring_lots)}",
        f"low:{len(low_stock)}",
    ]
    return {
        "has_alerts": total_count > 0,
        "total_count": total_count,
        "urgent_requests": urgent_reqs,
        "pending_requests_count": len(pending_reqs),
        "expired_lots": expired_lots,
        "expiring_lots": expiring_lots,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "signature": "|".join(sig_parts),
    }
