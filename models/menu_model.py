"""Model quản lý loại sản phẩm, sản phẩm, combo và chương trình khuyến mãi."""

from __future__ import annotations

from typing import Any

from utils.db import db_cursor, execute_insert_identity, execute_write, query_all, query_one


def list_categories() -> list[dict[str, Any]]:
    return query_all("SELECT MaLoaiSP, TenLoaiSP, MoTa FROM LOAISP ORDER BY MaLoaiSP")


def create_category(ten_loai: str, mo_ta: str | None) -> int:
    return execute_insert_identity(
        "INSERT INTO LOAISP (TenLoaiSP, MoTa) VALUES (?, ?)",
        (ten_loai.strip(), mo_ta or None),
    )


def list_products(
    search: str | None = None,
    category_id: int | None = None,
    sort: str | None = None,
    only_active: bool = True,
) -> list[dict[str, Any]]:
    where = []
    params: list[Any] = []
    if only_active:
        where.append("sp.TrangThai = N'Đang bán'")
    if category_id:
        where.append("sp.MaLoaiSP = ?")
        params.append(category_id)
    if search:
        where.append("(sp.TenSP LIKE ? OR sp.MoTa LIKE ?)")
        like = f"%{search.strip()}%"
        params.extend([like, like])

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    order_map = {
        "price_asc": "sp.DonGia ASC, sp.TenSP ASC",
        "price_desc": "sp.DonGia DESC, sp.TenSP ASC",
        "name": "sp.TenSP ASC",
    }
    order_sql = order_map.get(sort or "", "l.MaLoaiSP ASC, sp.DonGia DESC, sp.MaSP ASC")

    sql = f"""
        SELECT sp.MaSP, sp.TenSP, sp.MaLoaiSP, l.TenLoaiSP, sp.DonViTinh,
               sp.DonGia, sp.MoTa, sp.HinhAnh, sp.TrangThai
        FROM SANPHAM sp
        JOIN LOAISP l ON l.MaLoaiSP = sp.MaLoaiSP
        {where_sql}
        ORDER BY {order_sql}
    """
    return query_all(sql, tuple(params))


def get_product(sp_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT sp.MaSP, sp.TenSP, sp.MaLoaiSP, l.TenLoaiSP, sp.DonViTinh,
               sp.DonGia, sp.MoTa, sp.HinhAnh, sp.TrangThai
        FROM SANPHAM sp
        JOIN LOAISP l ON l.MaLoaiSP = sp.MaLoaiSP
        WHERE sp.MaSP = ?
    """
    return query_one(sql, (sp_id,))


def create_product(
    ten_sp: str,
    ma_loai: int,
    don_vi_tinh: str,
    don_gia: int,
    mo_ta: str | None,
    hinh_anh: str | None,
) -> int:
    sql = """
        INSERT INTO SANPHAM (TenSP, MaLoaiSP, DonViTinh, DonGia, MoTa, HinhAnh, TrangThai)
        VALUES (?, ?, ?, ?, ?, ?, N'Đang bán')
    """
    return execute_insert_identity(sql, (ten_sp, ma_loai, don_vi_tinh, don_gia, mo_ta or None, hinh_anh or None))


def update_product(
    sp_id: int,
    ten_sp: str,
    ma_loai: int,
    don_vi_tinh: str,
    don_gia: int,
    mo_ta: str | None,
    hinh_anh: str | None,
) -> None:
    sql = """
        UPDATE SANPHAM
        SET TenSP = ?, MaLoaiSP = ?, DonViTinh = ?, DonGia = ?, MoTa = ?, HinhAnh = ?
        WHERE MaSP = ?
    """
    execute_write(sql, (ten_sp, ma_loai, don_vi_tinh, don_gia, mo_ta or None, hinh_anh or None, sp_id))


def toggle_product_status(sp_id: int) -> None:
    execute_write(
        """
        UPDATE SANPHAM
        SET TrangThai = CASE WHEN TrangThai = N'Đang bán' THEN N'Ngừng bán' ELSE N'Đang bán' END
        WHERE MaSP = ?
        """,
        (sp_id,),
    )


def update_product_image(sp_id: int, hinh_anh: str) -> int:
    """Cập nhật nhanh đường dẫn hình ảnh của sản phẩm mà không thay đổi đơn giá hay thông tin khác."""
    return execute_write(
        "UPDATE SANPHAM SET HinhAnh = ? WHERE MaSP = ?",
        (hinh_anh.strip(), sp_id),
    )


def list_combos(search: str | None = None, only_active: bool = True) -> list[dict[str, Any]]:
    where = []
    params: list[Any] = []
    if only_active:
        where.append("cb.TrangThai = N'Đang bán'")
    if search:
        where.append("(cb.TenCombo LIKE ? OR cb.MoTa LIKE ?)")
        like = f"%{search.strip()}%"
        params.extend([like, like])
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    combos = query_all(
        f"""
        SELECT cb.MaCombo, cb.TenCombo, cb.GiaCombo, cb.MoTa, cb.HinhAnh, cb.TrangThai
        FROM COMBO cb
        {where_sql}
        ORDER BY cb.TrangThai DESC, cb.MaCombo ASC
        """,
        tuple(params),
    )
    if not combos:
        return combos

    items = query_all(
        """
        SELECT ct.MaCombo, ct.MaSP, ct.SoLuong, sp.TenSP, sp.DonGia, sp.DonViTinh
        FROM CT_COMBO ct
        JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        ORDER BY ct.MaCombo, sp.TenSP
        """
    )
    by_combo: dict[int, list[dict[str, Any]]] = {}
    for it in items:
        by_combo.setdefault(int(it["MaCombo"]), []).append(it)

    for cb in combos:
        cb["ChiTiet"] = by_combo.get(int(cb["MaCombo"]), [])
        cb["GiaLeTong"] = sum(int(i["DonGia"]) * int(i["SoLuong"]) for i in cb["ChiTiet"])
    return combos


def get_combo(combo_id: int) -> dict[str, Any] | None:
    cb = query_one(
        "SELECT MaCombo, TenCombo, GiaCombo, MoTa, HinhAnh, TrangThai FROM COMBO WHERE MaCombo = ?",
        (combo_id,),
    )
    if not cb:
        return None
    cb["ChiTiet"] = query_all(
        """
        SELECT ct.MaSP, ct.SoLuong, sp.TenSP, sp.DonGia, sp.DonViTinh,
               sp.TrangThai, sp.MaLoaiSP, sp.HinhAnh, l.TenLoaiSP
        FROM CT_COMBO ct
        JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        JOIN LOAISP l   ON l.MaLoaiSP = sp.MaLoaiSP
        WHERE ct.MaCombo = ?
        ORDER BY sp.MaLoaiSP, sp.MaSP
        """,
        (combo_id,),
    )
    cb["GiaLeTong"] = sum(int(i["DonGia"]) * int(i["SoLuong"]) for i in cb["ChiTiet"])
    return cb


_COMBO_GROUP_TITLES: dict[str, str] = {
    "Gà rán": "CHỌN GÀ",
    "Mì Ý": "CHỌN MÌ Ý",
    "Cơm": "CHỌN CƠM",
    "Hamburger": "CHỌN BURGER",
    "Khoai tây chiên": "CHỌN KHOAI",
    "Đồ uống": "CHỌN NƯỚC",
    "Kem": "CHỌN TRÁNG MIỆNG",
}


def build_combo_option_groups(combo: dict[str, Any]) -> list[dict[str, Any]]:
    """Tạo các nhóm tùy chọn (CHỌN GÀ, CHỌN KHOAI, CHỌN NƯỚC...) từ CT_COMBO và SANPHAM đang bán."""
    chi_tiet = combo.get("ChiTiet") or []
    if not chi_tiet:
        return []

    active_products = list_products(only_active=True)
    by_category: dict[int, list[dict[str, Any]]] = {}
    for sp in active_products:
        by_category.setdefault(int(sp["MaLoaiSP"]), []).append(sp)

    groups: list[dict[str, Any]] = []
    for idx, ct in enumerate(chi_tiet, start=1):
        ma_loai = int(ct.get("MaLoaiSP") or 0)
        ten_loai = str(ct.get("TenLoaiSP") or "Món ăn")
        qty = int(ct.get("SoLuong") or 1)
        default_sp_id = int(ct["MaSP"])
        default_price = int(ct.get("DonGia") or 0)

        title = _COMBO_GROUP_TITLES.get(ten_loai, f"CHỌN {ten_loai.upper()}")
        if qty > 1:
            title = f"{title} ({qty} PHẦN)"

        candidates = list(by_category.get(ma_loai, []))
        # Bảo đảm món mặc định của combo luôn xuất hiện đầu tiên trong nhóm
        if not any(int(c["MaSP"]) == default_sp_id for c in candidates):
            candidates.insert(0, ct)
        else:
            candidates.sort(key=lambda c: (0 if int(c["MaSP"]) == default_sp_id else 1, int(c["DonGia"])))

        options = []
        for cand in candidates:
            is_default = int(cand["MaSP"]) == default_sp_id
            diff = max(0, int(cand["DonGia"]) - default_price)
            options.append(
                {
                    "MaSP": int(cand["MaSP"]),
                    "TenSP": cand["TenSP"],
                    "HinhAnh": cand.get("HinhAnh"),
                    "DonGia": int(cand["DonGia"]),
                    "IsDefault": is_default,
                    "PriceDiff": diff,
                }
            )

        groups.append(
            {
                "Key": f"g{idx}",
                "Title": title,
                "Label": title.capitalize(),
                "Quantity": qty,
                "DefaultMaSP": default_sp_id,
                "DefaultTenSP": ct["TenSP"],
                "Options": options,
            }
        )
    return groups


def create_combo(
    ten_combo: str,
    gia_combo: int,
    mo_ta: str | None,
    hinh_anh: str | None,
    items: list[tuple[int, int]],
) -> int:
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO COMBO (TenCombo, GiaCombo, MoTa, HinhAnh, TrangThai)
            VALUES (?, ?, ?, ?, N'Đang bán');
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ten_combo, gia_combo, mo_ta or None, hinh_anh or None),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_combo = int(cur.fetchone()[0])
        for ma_sp, so_luong in items:
            cur.execute(
                "INSERT INTO CT_COMBO (MaCombo, MaSP, SoLuong) VALUES (?, ?, ?)",
                (ma_combo, ma_sp, so_luong),
            )
        return ma_combo


def update_combo(
    combo_id: int,
    ten_combo: str,
    gia_combo: int,
    mo_ta: str | None,
    hinh_anh: str | None,
    items: list[tuple[int, int]] | None = None,
) -> None:
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            UPDATE COMBO
            SET TenCombo = ?, GiaCombo = ?, MoTa = ?, HinhAnh = ?
            WHERE MaCombo = ?
            """,
            (ten_combo, gia_combo, mo_ta or None, hinh_anh or None, combo_id),
        )
        if items is not None:
            cur.execute("DELETE FROM CT_COMBO WHERE MaCombo = ?", (combo_id,))
            for ma_sp, so_luong in items:
                cur.execute(
                    "INSERT INTO CT_COMBO (MaCombo, MaSP, SoLuong) VALUES (?, ?, ?)",
                    (combo_id, ma_sp, so_luong),
                )


def toggle_combo_status(combo_id: int) -> None:
    execute_write(
        """
        UPDATE COMBO
        SET TrangThai = CASE WHEN TrangThai = N'Đang bán' THEN N'Ngừng bán' ELSE N'Đang bán' END
        WHERE MaCombo = ?
        """,
        (combo_id,),
    )


# --- Khuyến mãi ---


def _has_giam_toi_da_column() -> bool:
    """Kiểm tra CSDL hiện tại đã có cột KHUYENMAI.GiamToiDa hay chưa (tương thích ngược)."""
    row = query_one("SELECT COL_LENGTH('dbo.KHUYENMAI', 'GiamToiDa') AS ColLen")
    return bool(row and row.get("ColLen") is not None)


def _has_ma_code_column() -> bool:
    """Kiểm tra CSDL hiện tại đã có cột KHUYENMAI.MaCode hay chưa."""
    row = query_one("SELECT COL_LENGTH('dbo.KHUYENMAI', 'MaCode') AS ColLen")
    return bool(row and row.get("ColLen") is not None)


def sync_expired_promotions() -> int:
    """Tự động khóa các mã khuyến mãi đã hết hạn (NgayKetThuc < hôm nay) và mở mã đến ngày bắt đầu."""
    locked = execute_write(
        """
        UPDATE KHUYENMAI
        SET TrangThai = N'Đã kết thúc'
        WHERE NgayKetThuc < CAST(GETDATE() AS DATE)
          AND TrangThai <> N'Đã kết thúc'
        """
    )
    execute_write(
        """
        UPDATE KHUYENMAI
        SET TrangThai = N'Đang diễn ra'
        WHERE CAST(GETDATE() AS DATE) BETWEEN NgayBatDau AND NgayKetThuc
          AND TrangThai = N'Chưa bắt đầu'
        """
    )
    return locked


def list_promotions(only_active: bool = False) -> list[dict[str, Any]]:
    sync_expired_promotions()
    where = "WHERE km.TrangThai = N'Đang diễn ra' AND CAST(GETDATE() AS DATE) BETWEEN km.NgayBatDau AND km.NgayKetThuc" if only_active else ""
    max_col = "km.GiamToiDa" if _has_giam_toi_da_column() else "CAST(NULL AS DECIMAL(12,0)) AS GiamToiDa"
    code_col = "km.MaCode" if _has_ma_code_column() else "CAST(NULL AS VARCHAR(30)) AS MaCode"
    promos = query_all(
        f"""
        SELECT km.MaKM, {code_col}, km.TenKM, km.LoaiKM, km.MucUuDai, km.DonViUuDai,
               km.GiaTriDonToiThieu, {max_col}, km.NgayBatDau, km.NgayKetThuc,
               km.MaNhanVienDuyet, nv.HoTen AS NguoiDuyet, km.TrangThai
        FROM KHUYENMAI km
        JOIN NHANVIEN nv ON nv.MaNhanVien = km.MaNhanVienDuyet
        {where}
        ORDER BY CASE km.TrangThai WHEN N'Đang diễn ra' THEN 0 WHEN N'Chưa bắt đầu' THEN 1 ELSE 2 END,
                 km.NgayBatDau DESC, km.MaKM DESC
        """
    )
    if not promos:
        return promos

    details = query_all(
        """
        SELECT ct.MaCTKM, ct.MaKM, ct.MaSP, ct.MaCombo, ct.LaQuaTang,
               COALESCE(sp.TenSP, cb.TenCombo) AS TenDoiTuong
        FROM CT_KHUYENMAI ct
        LEFT JOIN SANPHAM sp ON sp.MaSP = ct.MaSP
        LEFT JOIN COMBO cb   ON cb.MaCombo = ct.MaCombo
        """
    )
    by_km: dict[int, list[dict[str, Any]]] = {}
    for d in details:
        by_km.setdefault(int(d["MaKM"]), []).append(d)
    for km in promos:
        km["ChiTiet"] = by_km.get(int(km["MaKM"]), [])
        if not km.get("MaCode"):
            km["MaCode"] = f"KM{int(km['MaKM'])}"
    return promos


def list_invoice_promotions() -> list[dict[str, Any]]:
    """Danh sách khuyến mãi loại 'Giảm giá hóa đơn' (tự khóa các mã hết hạn trước khi trả về)."""
    sync_expired_promotions()
    max_col = "GiamToiDa" if _has_giam_toi_da_column() else "CAST(NULL AS DECIMAL(12,0)) AS GiamToiDa"
    code_col = "MaCode" if _has_ma_code_column() else "CAST(NULL AS VARCHAR(30)) AS MaCode"
    return query_all(
        f"""
        SELECT MaKM, {code_col}, TenKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, {max_col},
               NgayBatDau, NgayKetThuc, TrangThai
        FROM KHUYENMAI
        WHERE LoaiKM = N'Giảm giá hóa đơn'
        ORDER BY CASE TrangThai WHEN N'Đang diễn ra' THEN 0 WHEN N'Chưa bắt đầu' THEN 1 ELSE 2 END, MaKM DESC
        """
    )


def create_promotion(
    ten_km: str,
    loai_km: str,
    muc_uu_dai: float,
    don_vi: str,
    gia_tri_toi_thieu: int | None,
    ngay_bat_dau: str,
    ngay_ket_thuc: str,
    ma_nv_duyet: int,
    trang_thai: str,
    giam_toi_da: int | None = None,
    ma_code: str | None = None,
) -> int:
    clean_code = (ma_code or "").strip().upper()[:30] or None
    has_cap = _has_giam_toi_da_column()
    has_code = _has_ma_code_column()
    if has_cap and has_code:
        sql = """
            INSERT INTO KHUYENMAI
                (MaCode, TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa,
                 NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        return execute_insert_identity(
            sql,
            (
                clean_code,
                ten_km,
                loai_km,
                muc_uu_dai,
                don_vi,
                gia_tri_toi_thieu,
                giam_toi_da,
                ngay_bat_dau,
                ngay_ket_thuc,
                ma_nv_duyet,
                trang_thai,
            ),
        )
    if has_cap:
        sql = """
            INSERT INTO KHUYENMAI
                (TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa,
                 NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        return execute_insert_identity(
            sql,
            (
                ten_km,
                loai_km,
                muc_uu_dai,
                don_vi,
                gia_tri_toi_thieu,
                giam_toi_da,
                ngay_bat_dau,
                ngay_ket_thuc,
                ma_nv_duyet,
                trang_thai,
            ),
        )

    sql = """
        INSERT INTO KHUYENMAI
            (TenKM, LoaiKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu,
             NgayBatDau, NgayKetThuc, MaNhanVienDuyet, TrangThai)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    return execute_insert_identity(
        sql,
        (ten_km, loai_km, muc_uu_dai, don_vi, gia_tri_toi_thieu, ngay_bat_dau, ngay_ket_thuc, ma_nv_duyet, trang_thai),
    )


def update_promotion_max_discount(km_id: int, giam_toi_da: int | None) -> None:
    """Cập nhật mức giảm tối đa cho một chương trình khuyến mãi."""
    if not _has_giam_toi_da_column():
        raise ValueError("CSDL chưa có cột GiamToiDa. Hãy chạy tệp migrations/add_giam_toi_da.sql trước.")
    execute_write("UPDATE KHUYENMAI SET GiamToiDa = ? WHERE MaKM = ?", (giam_toi_da, km_id))


def update_promotion_status(km_id: int, trang_thai: str) -> None:
    execute_write("UPDATE KHUYENMAI SET TrangThai = ? WHERE MaKM = ?", (trang_thai, km_id))


def add_promotion_item(km_id: int, ma_sp: int | None, ma_combo: int | None, la_qua_tang: bool) -> int:
    return execute_insert_identity(
        "INSERT INTO CT_KHUYENMAI (MaKM, MaSP, MaCombo, LaQuaTang) VALUES (?, ?, ?, ?)",
        (km_id, ma_sp, ma_combo, 1 if la_qua_tang else 0),
    )


def remove_promotion_item(ctkm_id: int) -> None:
    execute_write("DELETE FROM CT_KHUYENMAI WHERE MaCTKM = ?", (ctkm_id,))
