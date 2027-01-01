"""Model thống kê Doanh thu Khối Thu ngân, Hiệu suất các bộ phận khác & Bảng lương - thưởng - phạt (chỉ Quản lý).

Quy tắc phân tách thưởng minh bạch:
- Chỉ Khối Thu ngân (trực tiếp lập hóa đơn bán hàng) mới tính Doanh thu & Thưởng doanh số.
- Các bộ phận khác (Bếp, Phục vụ, Kho, Giao hàng, Quản lý, Bảo vệ) hưởng Thưởng Hiệu suất vận hành
  theo đóng góp thực tế của bộ phận + Thưởng hỗ trợ Trực thay ca.
- Toàn chi nhánh đều được chấm Điểm Chăm chỉ và trao Giải "Nhân viên Chăm chỉ nhất tháng" (Top 1/2/3).
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from config import (
    ROLE_CASHIER,
    ROLE_DELIVERY,
    ROLE_KITCHEN,
    ROLE_MANAGER,
    ROLE_SERVER,
    ROLE_WAREHOUSE,
)
from utils.db import execute_write, query_all

# Quy định thưởng / phạt chuẩn cửa hàng Jollibee 156 Nguyễn Huệ, Huế
MAX_FREE_LEAVES_PER_MONTH = 2       # Miễn phạt tối đa 2 buổi xin nghỉ / tháng
LEAVE_PENALTY_PER_DAY = 200000      # Phạt 200.000đ cho mỗi buổi xin nghỉ vượt quá 2 buổi
ATTENDANCE_MIN_SHIFTS = 10          # Đủ >= 10 ca/tháng và 0 buổi nghỉ -> thưởng chuyên cần
ATTENDANCE_BONUS_VND = 500000       # Thưởng chuyên cần 500.000đ
REVENUE_COMMISSION_RATE = 0.02      # Thu ngân: thưởng 2% doanh thu hóa đơn lập trong tháng
SUBSTITUTE_SHIFT_BONUS_VND = 100000 # Thưởng +100.000đ cho mỗi ca đi trực thay đồng nghiệp

# Giải thưởng "Nhân viên Chăm chỉ nhất tháng" (Top 1 / 2 / 3 có >=10 ca và 0 buổi nghỉ)
DILIGENCE_AWARDS: list[tuple[int, str, int]] = [
    (1, "🏆 Chăm chỉ nhất tháng", 1000000),
    (2, "🥈 Chăm chỉ hạng nhì", 600000),
    (3, "🥉 Chăm chỉ hạng ba", 400000),
]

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


def compute_diligence_score(
    tong_ca_lam: int,
    ca_tang_ca_x2: int,
    ca_le_tet_x3: int,
    so_ca_truc_thay: int,
    so_buoi_nghi: int,
) -> int:
    """Tính Điểm Chăm chỉ minh bạch để xếp hạng 'Nhân viên Chăm chỉ nhất tháng'."""
    score = (
        int(tong_ca_lam) * 10
        + int(ca_tang_ca_x2) * 5
        + int(ca_le_tet_x3) * 8
        + int(so_ca_truc_thay) * 10
        - int(so_buoi_nghi) * 15
    )
    return max(0, score)


def compute_employee_payroll(
    luong_theo_ca: int,
    ca_thuong: int,
    ca_tang_ca_x2: int,
    ca_le_tet_x3: int,
    so_buoi_nghi: int,
    doanh_thu_thang: int = 0,
    *,
    ten_chuc_vu: str = ROLE_CASHIER,
    so_ca_truc_thay: int = 0,
    so_don_tiep_nhan: int = 0,
    so_don_giao: int = 0,
    so_phieu_kho: int = 0,
    thuong_cham_chi_nhat: int = 0,
) -> dict[str, Any]:
    """Hàm tính thuần bảng lương - thưởng tách bộ phận - thưởng chăm chỉ - phạt nghỉ nhiều."""
    base = max(0, int(luong_theo_ca))
    luong_thuong = int(ca_thuong) * base
    luong_x2 = int(ca_tang_ca_x2) * base * 2
    luong_x3 = int(ca_le_tet_x3) * base * 3
    tong_luong_ca = luong_thuong + luong_x2 + luong_x3

    tong_ca_lam = int(ca_thuong) + int(ca_tang_ca_x2) + int(ca_le_tet_x3)
    truc_thay = max(0, int(so_ca_truc_thay))
    thuong_truc_thay = truc_thay * SUBSTITUTE_SHIFT_BONUS_VND

    # 1. Phân tách cơ chế thưởng theo chức vụ:
    #    - CHỈ Thu ngân mới tính Thưởng Doanh thu (vì Thu ngân trực tiếp lập hóa đơn bán hàng).
    #    - Các bộ phận khác hưởng Thưởng Hiệu suất công việc theo bộ phận.
    la_khoi_doanh_thu = (ten_chuc_vu == ROLE_CASHIER)
    thuong_doanh_thu = 0
    thuong_hieu_suat = 0
    co_so_hieu_suat = ""

    if la_khoi_doanh_thu:
        dt = max(0, int(doanh_thu_thang))
        hoa_hong = int(round(dt * REVENUE_COMMISSION_RATE / 1000.0) * 1000) if dt > 0 else 0
        thuong_moc = 800000 if dt >= 15000000 else (300000 if dt >= 5000000 else 0)
        thuong_doanh_thu = hoa_hong + thuong_moc
        thuong_hieu_suat = thuong_truc_thay
        moc_txt = " + mốc 15Tr" if dt >= 15000000 else (" + mốc 5Tr" if dt >= 5000000 else "")
        co_so_hieu_suat = f"2% DT{moc_txt}" + (f" · {truc_thay} trực thay" if truc_thay > 0 else "")
    elif ten_chuc_vu == ROLE_SERVER:
        thuong_hieu_suat = int(so_don_tiep_nhan) * 15000 + tong_ca_lam * 35000 + thuong_truc_thay
        co_so_hieu_suat = f"{so_don_tiep_nhan} đơn phục vụ · {tong_ca_lam} ca"
        if truc_thay > 0:
            co_so_hieu_suat += f" · {truc_thay} trực thay"
    elif ten_chuc_vu == ROLE_KITCHEN:
        bonus_moc_bep = 200000 if tong_ca_lam >= 12 and int(so_buoi_nghi) == 0 else 0
        thuong_hieu_suat = tong_ca_lam * 50000 + bonus_moc_bep + thuong_truc_thay
        co_so_hieu_suat = f"{tong_ca_lam} ca bếp đạt chuẩn"
        if bonus_moc_bep > 0:
            co_so_hieu_suat += " + vượt chuẩn"
        if truc_thay > 0:
            co_so_hieu_suat += f" · {truc_thay} trực thay"
    elif ten_chuc_vu == ROLE_WAREHOUSE:
        thuong_hieu_suat = int(so_phieu_kho) * 60000 + tong_ca_lam * 40000 + thuong_truc_thay
        co_so_hieu_suat = f"{so_phieu_kho} phiếu nhập/xuất · {tong_ca_lam} ca"
        if truc_thay > 0:
            co_so_hieu_suat += f" · {truc_thay} trực thay"
    elif ten_chuc_vu == ROLE_DELIVERY:
        thuong_hieu_suat = int(so_don_giao) * 25000 + tong_ca_lam * 30000 + thuong_truc_thay
        co_so_hieu_suat = f"{so_don_giao} đơn giao thành công · {tong_ca_lam} ca"
        if truc_thay > 0:
            co_so_hieu_suat += f" · {truc_thay} trực thay"
    elif ten_chuc_vu == ROLE_MANAGER:
        thuong_hieu_suat = tong_ca_lam * 60000 + thuong_truc_thay
        co_so_hieu_suat = f"{tong_ca_lam} ca điều hành chi nhánh"
    else:
        # Bảo vệ & bộ phận hỗ trợ khác
        thuong_hieu_suat = tong_ca_lam * 35000 + thuong_truc_thay
        co_so_hieu_suat = f"{tong_ca_lam} ca trực an toàn"

    # 2. Thưởng chuyên cần cơ bản + Giải Chăm chỉ nhất tháng
    thuong_chuyen_can = ATTENDANCE_BONUS_VND if (tong_ca_lam >= ATTENDANCE_MIN_SHIFTS and int(so_buoi_nghi) == 0) else 0
    thuong_cham_chi = max(0, int(thuong_cham_chi_nhat))
    diem_cham_chi = compute_diligence_score(tong_ca_lam, ca_tang_ca_x2, ca_le_tet_x3, truc_thay, so_buoi_nghi)

    # 3. Phạt nghỉ nhiều (> 2 buổi nghỉ / tháng -> -200.000đ mỗi buổi vượt)
    so_buoi_vuot = max(0, int(so_buoi_nghi) - MAX_FREE_LEAVES_PER_MONTH)
    phat_nghi_nhieu = so_buoi_vuot * LEAVE_PENALTY_PER_DAY

    tong_thuong = thuong_doanh_thu + thuong_hieu_suat + thuong_chuyen_can + thuong_cham_chi
    thuc_linh = max(0, tong_luong_ca + tong_thuong - phat_nghi_nhieu)
    return {
        "LaKhoiDoanhThu": la_khoi_doanh_thu,
        "TongCaLam": tong_ca_lam,
        "LuongCaThuong": luong_thuong,
        "LuongTangCaX2": luong_x2,
        "LuongNgayLeX3": luong_x3,
        "TongLuongCa": tong_luong_ca,
        "ThuongTrucThay": thuong_truc_thay,
        "ThuongDoanhThu": thuong_doanh_thu,
        "ThuongHieuSuat": thuong_hieu_suat,
        "CoSoHieuSuat": co_so_hieu_suat,
        "ThuongChuyenCan": thuong_chuyen_can,
        "ThuongChamChiNhat": thuong_cham_chi,
        "DiemChamChi": diem_cham_chi,
        "TongThuong": tong_thuong,
        "SoBuoiNghiVuot": so_buoi_vuot,
        "PhatNghiNhieu": phat_nghi_nhieu,
        "ThucLinh": thuc_linh,
    }


def get_monthly_staff_revenue_and_payroll(month_str: str | None = None) -> dict[str, Any]:
    """Tổng hợp Doanh thu Khối Thu ngân, Hiệu suất các bộ phận khác & Bảng lương (CHỈ QUẢN LÝ)."""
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

    # 1. Thống kê chấm công theo hệ số x1 / x2 / x3, số ca trực thay & số buổi xin nghỉ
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

    # 2. Thống kê chỉ số đóng góp thực tế của từng bộ phận trong tháng:
    #    - Thu ngân: Doanh thu & Số hóa đơn lập (HOADON.MaNhanVienLap)
    #    - Phục vụ: Số đơn tiếp nhận (DONHANG.MaNhanVien)
    #    - Giao hàng: Số đơn giao thành công (GIAOHANG.MaNhanVienGiao)
    #    - Kho: Tổng phiếu nhập kho + xuất kho xử lý
    perf_rows = query_all(
        """
        SELECT nv.MaNhanVien,
               (SELECT COUNT(*)
                FROM DONHANG dh
                WHERE dh.MaNhanVien = nv.MaNhanVien
                  AND dh.TrangThaiDon <> N'Đã hủy'
                  AND CAST(dh.NgayDat AS DATE) BETWEEN ? AND ?) AS SoDonTiepNhan,
               (SELECT COUNT(*)
                FROM HOADON hd
                JOIN DONHANG dh0 ON dh0.MaDonHang = hd.MaDonHang
                WHERE hd.MaNhanVienLap = nv.MaNhanVien
                  AND dh0.TrangThaiDon <> N'Đã hủy'
                  AND CAST(hd.NgayLap AS DATE) BETWEEN ? AND ?) AS SoHoaDonLap,
               (SELECT COUNT(*)
                FROM GIAOHANG gh
                JOIN DONHANG dh2 ON dh2.MaDonHang = gh.MaDonHang
                WHERE gh.MaNhanVienGiao = nv.MaNhanVien
                  AND dh2.TrangThaiDon = N'Đã phục vụ/Đã giao'
                  AND CAST(dh2.NgayDat AS DATE) BETWEEN ? AND ?) AS SoDonGiao,
               (
                   (SELECT COUNT(*) FROM PHIEUNHAPKHO pn
                    WHERE pn.MaNhanVienNhap = nv.MaNhanVien
                      AND CAST(pn.NgayNhap AS DATE) BETWEEN ? AND ?)
                   +
                   (SELECT COUNT(*) FROM PHIEUXUATKHO px
                    WHERE px.MaNhanVienKho = nv.MaNhanVien
                      AND CAST(px.NgayXuat AS DATE) BETWEEN ? AND ?)
               ) AS SoPhieuKho,
               ISNULL((
                   SELECT SUM(hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang)
                   FROM HOADON hd
                   JOIN DONHANG dh3 ON dh3.MaDonHang = hd.MaDonHang
                   WHERE hd.MaNhanVienLap = nv.MaNhanVien
                     AND dh3.TrangThaiDon <> N'Đã hủy'
                     AND CAST(hd.NgayLap AS DATE) BETWEEN ? AND ?
               ), 0) AS DoanhThuHoaDon
        FROM NHANVIEN nv
        WHERE nv.TrangThai = N'Đang làm việc'
        """,
        (
            start_iso, end_iso,
            start_iso, end_iso,
            start_iso, end_iso,
            start_iso, end_iso,
            start_iso, end_iso,
            start_iso, end_iso,
        ),
    )
    perf_map = {int(r["MaNhanVien"]): r for r in perf_rows}

    # Tính tổng doanh thu của riêng Khối Thu ngân để tính % đóng góp
    cashier_ids = {int(e["MaNhanVien"]) for e in employees if e["TenChucVu"] == ROLE_CASHIER}
    total_cashier_rev = sum(
        int(perf_map.get(cid, {}).get("DoanhThuHoaDon") or 0) for cid in cashier_ids
    )

    # Bước A: Xác định Top 3 "Nhân viên Chăm chỉ nhất tháng" (đủ >=10 ca & 0 buổi nghỉ)
    diligence_candidates: list[tuple[int, int, int, int, int, int]] = []
    for emp in employees:
        eid = int(emp["MaNhanVien"])
        st = shift_map.get(eid, {})
        c1 = int(st.get("CaThuong") or 0)
        c2 = int(st.get("CaTangCaX2") or 0)
        c3 = int(st.get("CaLeTetX3") or 0)
        nghi = int(st.get("SoBuoiNghi") or 0)
        tt = int(st.get("SoCaTrucThay") or 0)
        tong_ca = c1 + c2 + c3
        if tong_ca >= ATTENDANCE_MIN_SHIFTS and nghi == 0:
            score = compute_diligence_score(tong_ca, c2, c3, tt, nghi)
            diligence_candidates.append((score, tong_ca, tt, c2, c3, -eid))

    diligence_candidates.sort(reverse=True)
    award_by_emp: dict[int, tuple[int, str, int]] = {}
    for idx, cand in enumerate(diligence_candidates[: len(DILIGENCE_AWARDS)]):
        eid = -cand[5]
        award_by_emp[eid] = DILIGENCE_AWARDS[idx]

    # Bước B: Tổng hợp bảng lương chi tiết từng nhân viên
    rows: list[dict[str, Any]] = []
    totals = {
        "TongDoanhThu": 0,
        "TongHoaDon": 0,
        "TongCaLam": 0,
        "TongCaTangCa": 0,
        "TongCaLeTet": 0,
        "TongCaTrucThay": 0,
        "TongBuoiNghi": 0,
        "TongLuongCa": 0,
        "TongLuongX2": 0,
        "TongLuongX3": 0,
        "TongThuongDoanhThu": 0,
        "TongThuongHieuSuat": 0,
        "TongThuongChamChi": 0,
        "TongThuong": 0,
        "TongPhat": 0,
        "TongThucLinh": 0,
        "SoNVPhatNghi": 0,
    }

    for emp in employees:
        eid = int(emp["MaNhanVien"])
        role_name = emp["TenChucVu"]
        st = shift_map.get(eid, {})
        rv = perf_map.get(eid, {})

        ca_thuong = int(st.get("CaThuong") or 0)
        ca_x2 = int(st.get("CaTangCaX2") or 0)
        ca_x3 = int(st.get("CaLeTetX3") or 0)
        so_nghi = int(st.get("SoBuoiNghi") or 0)
        truc_thay = int(st.get("SoCaTrucThay") or 0)

        # Chỉ Khối Thu ngân ghi nhận Doanh thu bán hàng
        is_cashier = (role_name == ROLE_CASHIER)
        doanh_thu = int(rv.get("DoanhThuHoaDon") or 0) if is_cashier else 0
        so_hd = int(rv.get("SoHoaDonLap") or 0) if is_cashier else 0
        so_don = int(rv.get("SoDonTiepNhan") or 0)
        so_giao = int(rv.get("SoDonGiao") or 0)
        so_phieu_kho = int(rv.get("SoPhieuKho") or 0)

        rank_no, rank_badge, award_vnd = award_by_emp.get(eid, (0, "", 0))

        pay = compute_employee_payroll(
            luong_theo_ca=int(emp["LuongTheoCa"] or 220000),
            ca_thuong=ca_thuong,
            ca_tang_ca_x2=ca_x2,
            ca_le_tet_x3=ca_x3,
            so_buoi_nghi=so_nghi,
            doanh_thu_thang=doanh_thu,
            ten_chuc_vu=role_name,
            so_ca_truc_thay=truc_thay,
            so_don_tiep_nhan=so_don,
            so_don_giao=so_giao,
            so_phieu_kho=so_phieu_kho,
            thuong_cham_chi_nhat=award_vnd,
        )
        share_pct = round((doanh_thu / total_cashier_rev) * 100, 1) if (is_cashier and total_cashier_rev > 0) else 0.0

        row = {
            "MaNhanVien": eid,
            "HoTen": emp["HoTen"],
            "TenDangNhap": emp["TenDangNhap"],
            "TenChucVu": role_name,
            "LuongTheoCa": int(emp["LuongTheoCa"] or 220000),
            "CaThuong": ca_thuong,
            "CaTangCaX2": ca_x2,
            "CaLeTetX3": ca_x3,
            "SoBuoiNghi": so_nghi,
            "SoCaTrucThay": truc_thay,
            "SoDonTiepNhan": so_don,
            "SoHoaDonLap": so_hd,
            "SoDonGiao": so_giao,
            "SoPhieuKho": so_phieu_kho,
            "DoanhThuThang": doanh_thu,
            "TyLeDongGopPct": share_pct,
            "HangChamChi": rank_no,
            "DanhHieuChamChi": rank_badge,
            **pay,
        }
        rows.append(row)

        totals["TongDoanhThu"] += doanh_thu
        totals["TongHoaDon"] += so_hd
        totals["TongCaLam"] += pay["TongCaLam"]
        totals["TongCaTangCa"] += ca_x2
        totals["TongCaLeTet"] += ca_x3
        totals["TongCaTrucThay"] += truc_thay
        totals["TongBuoiNghi"] += so_nghi
        totals["TongLuongCa"] += pay["TongLuongCa"]
        totals["TongLuongX2"] += pay["LuongTangCaX2"]
        totals["TongLuongX3"] += pay["LuongNgayLeX3"]
        totals["TongThuongDoanhThu"] += pay["ThuongDoanhThu"]
        totals["TongThuongHieuSuat"] += pay["ThuongHieuSuat"]
        totals["TongThuongChamChi"] += pay["ThuongChuyenCan"] + pay["ThuongChamChiNhat"]
        totals["TongThuong"] += pay["TongThuong"]
        totals["TongPhat"] += pay["PhatNghiNhieu"]
        totals["TongThucLinh"] += pay["ThucLinh"]
        if pay["PhatNghiNhieu"] > 0:
            totals["SoNVPhatNghi"] += 1

    # Xếp hạng Doanh thu RIÊNG Khối Thu ngân (cho biểu đồ doanh thu)
    cashier_revenue = sorted(
        [r for r in rows if r["LaKhoiDoanhThu"]],
        key=lambda x: (-x["DoanhThuThang"], -x["SoHoaDonLap"], x["HoTen"]),
    )
    # Xếp hạng Điểm Chăm chỉ & Hiệu suất toàn bộ nhân sự
    top_diligence = sorted(
        rows,
        key=lambda x: (
            -x["DiemChamChi"],
            -x["TongCaLam"],
            -x["SoCaTrucThay"],
            x["SoBuoiNghi"],
            x["HoTen"],
        ),
    )

    return {
        "month": month_key,
        "start_date": start_iso,
        "end_date": end_iso,
        "rows": rows,
        "cashier_revenue": cashier_revenue,
        "top_revenue": cashier_revenue,  # giữ tương thích ngược
        "top_diligence": top_diligence,
        "diligence_winners": [r for r in top_diligence if r["HangChamChi"] > 0],
        "totals": totals,
        "rules": {
            "max_free_leaves": MAX_FREE_LEAVES_PER_MONTH,
            "leave_penalty": LEAVE_PENALTY_PER_DAY,
            "attendance_min_shifts": ATTENDANCE_MIN_SHIFTS,
            "attendance_bonus": ATTENDANCE_BONUS_VND,
            "commission_pct": int(REVENUE_COMMISSION_RATE * 100),
            "substitute_bonus": SUBSTITUTE_SHIFT_BONUS_VND,
            "diligence_awards": DILIGENCE_AWARDS,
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
