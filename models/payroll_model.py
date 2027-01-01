"""Model thống kê doanh thu từng nhân viên theo tháng & Bảng lương - thưởng - phạt (chỉ Quản lý)."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from utils.db import execute_write, query_all

# Quy định thưởng / phạt chuẩn cửa hàng Jollibee 156 Nguyễn Huệ, Huế
MAX_FREE_LEAVES_PER_MONTH = 2       # Miễn phạt tối đa 2 buổi xin nghỉ / tháng
LEAVE_PENALTY_PER_DAY = 200000      # Phạt 200.000đ cho mỗi buổi xin nghỉ vượt quá 2 buổi
ATTENDANCE_MIN_SHIFTS = 10          # Đủ >= 10 ca/tháng và 0 buổi nghỉ -> thưởng chuyên cần
ATTENDANCE_BONUS_VND = 500000       # Thưởng chuyên cần 500.000đ
REVENUE_COMMISSION_RATE = 0.02      # Thưởng 2% doanh thu hóa đơn nhân viên phụ trách

# Ngày lễ cố định & Tết Nguyên Đán 2027 (áp dụng x3 lương)
FIXED_HOLIDAYS_MD = {
    (1, 1): "Tết Dương lịch",
    (4, 30): "Ngày Giải phóng miền Nam 30/4",
    (5, 1): "Ngày Quốc tế Lao động 1/5",
    (9, 2): "Ngày Quốc khánh 2/9",
}
TET_2027_DATES = {
    date(2027, 2, 5): "29 Tết Nguyên Đán",
    date(2027, 2, 6): "Mùng 1 Tết Nguyên Đán",
    date(2027, 2, 7): "Mùng 2 Tết Nguyên Đán",
    date(2027, 2, 8): "Mùng 3 Tết Nguyên Đán",
    date(2027, 2, 9): "Mùng 4 Tết Nguyên Đán",
    date(2027, 2, 10): "Mùng 5 Tết Nguyên Đán",
}

SHIFT_PAY_TYPES: list[dict[str, Any]] = [
    {"loai": "Ca thường", "he_so": 1.0, "label": "Ca thường (×1 lương)"},
    {"loai": "Tăng ca (x2)", "he_so": 2.0, "label": "Tăng ca (×2 lương)"},
    {"loai": "Ngày lễ / Tết (x3)", "he_so": 3.0, "label": "Làm ngày Lễ / Tết (×3 lương)"},
]


def detect_holiday(d: date) -> tuple[bool, str | None]:
    """Kiểm tra ngày d có phải ngày Lễ / Tết được tính ×3 lương hay không."""
    if d in TET_2027_DATES:
        return True, TET_2027_DATES[d]
    if (d.month, d.day) in FIXED_HOLIDAYS_MD:
        return True, FIXED_HOLIDAYS_MD[(d.month, d.day)]
    return False, None


def resolve_month_bounds(month_str: str | None = None) -> tuple[str, str, str]:
    """Trả về (month_yyyy_mm, first_day_iso, last_day_iso)."""
    today = date.today()
    year, month = today.year, today.month
    if month_str:
        parts = month_str.strip().split("-")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            y, m = int(parts[0]), int(parts[1])
            if 2020 <= y <= 2100 and 1 <= m <= 12:
                year, month = y, m
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}", f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last_day:02d}"


def compute_employee_payroll(
    luong_theo_ca: int,
    ca_thuong: int,
    ca_tang_ca_x2: int,
    ca_le_tet_x3: int,
    so_buoi_nghi: int,
    doanh_thu_thang: int,
) -> dict[str, int]:
    """Hàm tính thuần bảng lương - thưởng - phạt theo đúng quy định cửa hàng."""
    base = max(0, int(luong_theo_ca))
    luong_thuong = int(ca_thuong) * base
    luong_x2 = int(ca_tang_ca_x2) * base * 2
    luong_x3 = int(ca_le_tet_x3) * base * 3
    tong_luong_ca = luong_thuong + luong_x2 + luong_x3

    tong_ca_lam = int(ca_thuong) + int(ca_tang_ca_x2) + int(ca_le_tet_x3)
    thuong_chuyen_can = ATTENDANCE_BONUS_VND if (tong_ca_lam >= ATTENDANCE_MIN_SHIFTS and int(so_buoi_nghi) == 0) else 0

    dt = max(0, int(doanh_thu_thang))
    hoa_hong = int(round(dt * REVENUE_COMMISSION_RATE / 1000.0) * 1000) if dt > 0 else 0
    thuong_moc = 800000 if dt >= 15000000 else (300000 if dt >= 5000000 else 0)
    thuong_doanh_thu = hoa_hong + thuong_moc

    so_buoi_vuot = max(0, int(so_buoi_nghi) - MAX_FREE_LEAVES_PER_MONTH)
    phat_nghi_nhieu = so_buoi_vuot * LEAVE_PENALTY_PER_DAY

    thuc_linh = max(0, tong_luong_ca + thuong_chuyen_can + thuong_doanh_thu - phat_nghi_nhieu)
    return {
        "TongCaLam": tong_ca_lam,
        "LuongCaThuong": luong_thuong,
        "LuongTangCaX2": luong_x2,
        "LuongNgayLeX3": luong_x3,
        "TongLuongCa": tong_luong_ca,
        "ThuongChuyenCan": thuong_chuyen_can,
        "ThuongDoanhThu": thuong_doanh_thu,
        "TongThuong": thuong_chuyen_can + thuong_doanh_thu,
        "SoBuoiNghiVuot": so_buoi_vuot,
        "PhatNghiNhieu": phat_nghi_nhieu,
        "ThucLinh": thuc_linh,
    }


def get_monthly_staff_revenue_and_payroll(month_str: str | None = None) -> dict[str, Any]:
    """Tổng hợp doanh thu từng nhân viên & bảng lương - thưởng - phạt trong tháng (chỉ Quản lý xem)."""
    month_key, start_iso, end_iso = resolve_month_bounds(month_str)

    employees = query_all(
        """
        SELECT nv.MaNhanVien, nv.HoTen, nv.TenDangNhap, nv.TrangThai,
               cv.MaChucVu, cv.TenChucVu, ISNULL(cv.LuongTheoCa, 220000) AS LuongTheoCa
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TrangThai = N'Đang làm việc'
        ORDER BY cv.MaChucVu ASC, nv.MaNhanVien ASC
        """
    )

    # 1. Thống kê chấm công theo hệ số x1 / x2 / x3 và số buổi xin nghỉ trong tháng
    shift_stats = query_all(
        """
        SELECT pc.MaNhanVien,
               SUM(CASE WHEN ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ' AND ISNULL(pc.HeSoLuong, 1.0) = 1.0 THEN 1 ELSE 0 END) AS CaThuong,
               SUM(CASE WHEN ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ' AND ISNULL(pc.HeSoLuong, 1.0) = 2.0 THEN 1 ELSE 0 END) AS CaTangCaX2,
               SUM(CASE WHEN ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ' AND ISNULL(pc.HeSoLuong, 1.0) = 3.0 THEN 1 ELSE 0 END) AS CaLeTetX3,
               SUM(CASE WHEN ISNULL(pc.TrangThaiCa, N'Đi làm') = N'Xin nghỉ' THEN 1 ELSE 0 END) AS SoBuoiNghi,
               SUM(CASE WHEN ISNULL(pc.TrangThaiCa, N'Đi làm') = N'Trực thay' THEN 1 ELSE 0 END) AS SoCaTrucThay
        FROM PHANCONG_CA pc
        WHERE pc.NgayLam BETWEEN ? AND ?
        GROUP BY pc.MaNhanVien
        """,
        (start_iso, end_iso),
    )
    shift_map = {int(r["MaNhanVien"]): r for r in shift_stats}

    # 2. Thống kê doanh thu từng nhân viên trong tháng (ưu tiên nhân viên lập hóa đơn, tiếp nhận đơn & giao hàng)
    rev_rows = query_all(
        """
        SELECT nv.MaNhanVien,
               (SELECT COUNT(*)
                FROM DONHANG dh
                WHERE dh.MaNhanVien = nv.MaNhanVien
                  AND dh.TrangThaiDon <> N'Đã hủy'
                  AND CAST(dh.NgayDat AS DATE) BETWEEN ? AND ?) AS SoDonTiepNhan,
               (SELECT COUNT(*)
                FROM HOADON hd
                WHERE hd.MaNhanVienLap = nv.MaNhanVien
                  AND CAST(hd.NgayLap AS DATE) BETWEEN ? AND ?) AS SoHoaDonLap,
               (SELECT COUNT(*)
                FROM GIAOHANG gh
                JOIN DONHANG dh2 ON dh2.MaDonHang = gh.MaDonHang
                WHERE gh.MaNhanVienGiao = nv.MaNhanVien
                  AND dh2.TrangThaiDon = N'Đã phục vụ/Đã giao'
                  AND CAST(dh2.NgayDat AS DATE) BETWEEN ? AND ?) AS SoDonGiao,
               ISNULL((
                   SELECT SUM(hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang)
                   FROM HOADON hd
                   JOIN DONHANG dh3 ON dh3.MaDonHang = hd.MaDonHang
                   WHERE (hd.MaNhanVienLap = nv.MaNhanVien OR dh3.MaNhanVien = nv.MaNhanVien)
                     AND dh3.TrangThaiDon <> N'Đã hủy'
                     AND CAST(hd.NgayLap AS DATE) BETWEEN ? AND ?
               ), 0) AS DoanhThuThang
        FROM NHANVIEN nv
        WHERE nv.TrangThai = N'Đang làm việc'
        """,
        (start_iso, end_iso, start_iso, end_iso, start_iso, end_iso, start_iso, end_iso),
    )
    rev_map = {int(r["MaNhanVien"]): r for r in rev_rows}

    total_store_rev = sum(int(r.get("DoanhThuThang") or 0) for r in rev_rows)

    rows: list[dict[str, Any]] = []
    totals = {
        "TongDoanhThu": 0,
        "TongHoaDon": 0,
        "TongLuongCa": 0,
        "TongLuongX2": 0,
        "TongLuongX3": 0,
        "TongThuong": 0,
        "TongPhat": 0,
        "TongThucLinh": 0,
        "SoNVPhatNghi": 0,
    }

    for emp in employees:
        eid = int(emp["MaNhanVien"])
        st = shift_map.get(eid, {})
        rv = rev_map.get(eid, {})

        ca_thuong = int(st.get("CaThuong") or 0)
        ca_x2 = int(st.get("CaTangCaX2") or 0)
        ca_x3 = int(st.get("CaLeTetX3") or 0)
        so_nghi = int(st.get("SoBuoiNghi") or 0)
        truc_thay = int(st.get("SoCaTrucThay") or 0)

        doanh_thu = int(rv.get("DoanhThuThang") or 0)
        so_don = int(rv.get("SoDonTiepNhan") or 0)
        so_hd = int(rv.get("SoHoaDonLap") or 0)
        so_giao = int(rv.get("SoDonGiao") or 0)

        pay = compute_employee_payroll(
            luong_theo_ca=int(emp["LuongTheoCa"] or 220000),
            ca_thuong=ca_thuong,
            ca_tang_ca_x2=ca_x2,
            ca_le_tet_x3=ca_x3,
            so_buoi_nghi=so_nghi,
            doanh_thu_thang=doanh_thu,
        )
        share_pct = round((doanh_thu / total_store_rev) * 100, 1) if total_store_rev > 0 else 0.0

        row = {
            "MaNhanVien": eid,
            "HoTen": emp["HoTen"],
            "TenDangNhap": emp["TenDangNhap"],
            "TenChucVu": emp["TenChucVu"],
            "LuongTheoCa": int(emp["LuongTheoCa"] or 220000),
            "CaThuong": ca_thuong,
            "CaTangCaX2": ca_x2,
            "CaLeTetX3": ca_x3,
            "SoBuoiNghi": so_nghi,
            "SoCaTrucThay": truc_thay,
            "SoDonTiepNhan": so_don,
            "SoHoaDonLap": so_hd,
            "SoDonGiao": so_giao,
            "DoanhThuThang": doanh_thu,
            "TyLeDongGopPct": share_pct,
            **pay,
        }
        rows.append(row)

        totals["TongDoanhThu"] += doanh_thu
        totals["TongHoaDon"] += so_hd
        totals["TongLuongCa"] += pay["TongLuongCa"]
        totals["TongLuongX2"] += pay["LuongTangCaX2"]
        totals["TongLuongX3"] += pay["LuongNgayLeX3"]
        totals["TongThuong"] += pay["TongThuong"]
        totals["TongPhat"] += pay["PhatNghiNhieu"]
        totals["TongThucLinh"] += pay["ThucLinh"]
        if pay["PhatNghiNhieu"] > 0:
            totals["SoNVPhatNghi"] += 1

    # Xếp hạng top doanh thu nhân viên (cho biểu đồ)
    top_revenue = sorted(rows, key=lambda x: (-x["DoanhThuThang"], -x["SoHoaDonLap"], x["HoTen"]))
    return {
        "month": month_key,
        "start_date": start_iso,
        "end_date": end_iso,
        "rows": rows,
        "top_revenue": top_revenue,
        "totals": totals,
        "rules": {
            "max_free_leaves": MAX_FREE_LEAVES_PER_MONTH,
            "leave_penalty": LEAVE_PENALTY_PER_DAY,
            "attendance_min_shifts": ATTENDANCE_MIN_SHIFTS,
            "attendance_bonus": ATTENDANCE_BONUS_VND,
            "commission_pct": int(REVENUE_COMMISSION_RATE * 100),
        },
    }


def update_shift_pay_type(ma_phan_cong: int, loai_cong: str) -> None:
    """Cập nhật loại công cho 1 ca: Ca thường (x1), Tăng ca (x2) hoặc Ngày lễ / Tết (x3)."""
    mapping = {item["loai"]: item["he_so"] for item in SHIFT_PAY_TYPES}
    if loai_cong not in mapping:
        raise ValueError("Loại công ca làm không hợp lệ.")
    execute_write(
        "UPDATE PHANCONG_CA SET LoaiCong = ?, HeSoLuong = ? WHERE MaPhanCong = ?",
        (loai_cong, float(mapping[loai_cong]), int(ma_phan_cong)),
    )
