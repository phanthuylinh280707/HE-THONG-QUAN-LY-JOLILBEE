"""Nạp số liệu thực tế tháng 01/2027 để làm cơ sở tính Doanh thu Thu ngân, Hiệu suất,
Tăng ca (x2), Làm ngày Lễ/Tết (x3), Trực thay ca và Phạt nghỉ nhiều trong Bảng lương.

Script hoàn toàn idempotent (chạy nhiều lần không tạo dữ liệu trùng lặp).
"""

from __future__ import annotations

import os
import sys
from datetime import date

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from utils.db import db_cursor, query_all

SEED_TAG = "[SEED-PAYROLL-2027-01]"


def _ensure_shift(
    cur,
    ma_nv: int,
    ma_ca: int,
    ngay_iso: str,
    *,
    la_truong_ca: bool = False,
    trang_thai: str = "Đi làm",
    he_so: float = 1.0,
    loai_cong: str = "Ca thường",
    thay_the_id: int | None = None,
    ghi_chu: str | None = None,
) -> bool:
    cur.execute(
        "SELECT MaPhanCong FROM PHANCONG_CA WHERE MaNhanVien = ? AND MaCa = ? AND NgayLam = ?",
        (ma_nv, ma_ca, ngay_iso),
    )
    row = cur.fetchone()
    if row:
        # Chỉ cập nhật hệ số / trạng thái nếu chưa có ghi chú đặc biệt và cần đồng bộ dữ liệu mẫu
        if trang_thai != "Đi làm" or he_so > 1.0:
            cur.execute(
                """
                UPDATE PHANCONG_CA
                SET TrangThaiCa = ?, HeSoLuong = ?, LoaiCong = ?,
                    MaNhanVienThayThe = COALESCE(?, MaNhanVienThayThe),
                    GhiChu = COALESCE(?, GhiChu)
                WHERE MaPhanCong = ?
                """,
                (trang_thai, he_so, loai_cong, thay_the_id, ghi_chu, int(row[0])),
            )
        return False

    cur.execute(
        """
        INSERT INTO PHANCONG_CA
            (MaNhanVien, MaCa, NgayLam, LaTruongCa, TrangThaiCa, HeSoLuong, LoaiCong, MaNhanVienThayThe, GhiChu)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ma_nv,
            ma_ca,
            ngay_iso,
            1 if la_truong_ca else 0,
            trang_thai,
            he_so,
            loai_cong,
            thay_the_id,
            ghi_chu,
        ),
    )
    return True


def seed_realistic_payroll_data() -> dict[str, int]:
    emps = query_all(
        """
        SELECT nv.MaNhanVien, nv.TenDangNhap, nv.HoTen, cv.TenChucVu
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TrangThai = N'Đang làm việc'
        """
    )
    by_user = {e["TenDangNhap"]: int(e["MaNhanVien"]) for e in emps}

    # Lấy đơn giá sản phẩm đang bán để thỏa mãn trigger trg_CT_DONHANG_KiemTra
    products = query_all(
        "SELECT TOP 5 MaSP, DonGia FROM SANPHAM WHERE TrangThai = N'Đang bán' ORDER BY MaSP"
    )
    if not products:
        raise RuntimeError("Không có sản phẩm đang bán trong SANPHAM.")
    sp_prices = [(int(p["MaSP"]), int(p["DonGia"])) for p in products]

    # Lấy 1 nhà cung cấp cho phiếu nhập kho mẫu
    ncc_rows = query_all("SELECT TOP 1 MaNCC FROM NCC ORDER BY MaNCC")
    ma_ncc = int(ncc_rows[0]["MaNCC"]) if ncc_rows else 1

    shifts_added = 0
    orders_added = 0
    imports_added = 0

    with db_cursor(commit=True) as cur:
        # ------------------------------------------------------------------
        # 1. Lịch ca tháng 01/2027: Ca thường (x1), Tăng ca (x2), Ngày lễ 01/01 (x3),
        #    Trực thay ca và Xin nghỉ (có người nghỉ 1-2 buổi và 3-4 buổi để phạt rõ ràng)
        # ------------------------------------------------------------------
        # Kế hoạch chi tiết cho từng nhân viên:
        # (username, list_of_normal_days, overtime_days, holiday_ca_list, substitute_slots, leave_slots_with_sub)
        # Lưu ý: mọi ngày đều nằm trong 2027-01-01 .. 2027-01-31
        plans = [
            # 🏆 TOP 1 CHĂM CHỈ: Võ Minh Tuấn (nv06 - Bếp) — 15 ca (2 lễ x3, 3 tăng ca x2, 3 trực thay, 0 nghỉ)
            ("nv06", [2, 3, 4, 6, 7, 8, 10, 12, 14, 16], [(5, 2), (11, 2), (18, 2)], [(1, 1), (1, 2)],
             [(15, 1, "Trực thay nv07 (Bếp)"), (20, 2, "Trực thay nv19 (Bếp)"), (22, 1, "Trực thay nv19 (Bếp)")], []),

            # 🥈 TOP 2 CHĂM CHỈ + TOP 1 DOANH THU THU NGÂN: Trần Thị Mai (nv02) — 14 ca (2 lễ x3, 2 tăng ca x2, 2 trực thay, 0 nghỉ)
            ("nv02", [2, 3, 5, 6, 8, 9, 11, 13, 15, 17], [(7, 2), (14, 2)], [(1, 1), (1, 2)],
             [(16, 1, "Trực thay nv15 (Thu ngân)"), (21, 2, "Trực thay nv14 (Thu ngân)")], []),

            # 🥉 TOP 3 CHĂM CHỈ: Phạm Quốc Bảo (nv04 - Phục vụ) — 14 ca (1 lễ x3, 2 tăng ca x2, 2 trực thay, 0 nghỉ)
            ("nv04", [2, 4, 5, 7, 8, 10, 12, 14, 16, 18, 20], [(9, 2), (15, 2)], [(1, 1)],
             [(17, 1, "Trực thay nv17 (Phục vụ)"), (23, 2, "Trực thay nv17 (Phục vụ)")], []),

            # Các nhân viên đạt chuẩn chuyên cần (>=10 ca, 0 nghỉ)
            ("nv01", [2, 3, 4, 6, 7, 9, 11, 13, 15, 17], [(10, 2)], [(1, 1)], [], []),
            ("nv13", [3, 5, 6, 8, 10, 12, 14, 16, 18, 20], [(19, 2)], [(1, 2)], [], []),
            ("nv03", [2, 4, 6, 8, 10, 12, 14, 16, 18, 20], [(11, 2), (19, 2)], [(1, 1)], [(22, 2, "Trực thay nv15 (Thu ngân)")], []),
            ("nv05", [3, 5, 7, 9, 11, 13, 15, 17, 19, 21], [(12, 2)], [(1, 2)], [(24, 1, "Trực thay nv17 (Phục vụ)")], []),
            ("nv08", [2, 4, 5, 7, 9, 11, 13, 15, 17, 19], [(8, 2), (16, 2)], [(1, 1)], [(21, 1, "Trực thay kiểm kho")], []),
            ("nv20", [3, 5, 6, 8, 10, 12, 14, 16, 18, 20], [(15, 2)], [(1, 2)], [], []),
            ("nv09", [2, 3, 5, 7, 9, 11, 13, 15, 17, 19], [(10, 2), (18, 2)], [(1, 1)], [(22, 1, "Trực thay nv10 (Giao hàng)")], []),
            ("nv21", [3, 4, 6, 8, 10, 12, 14, 16, 18, 20], [(14, 2)], [(1, 2)], [(23, 1, "Trực thay nv22 (Giao hàng)"), (25, 2, "Trực thay nv22 (Giao hàng)")], []),
            ("nv11", [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22], [(13, 2)], [(1, 1)], [], []),
            ("nv16", [2, 5, 8, 11, 14, 17, 19, 21, 23, 25], [(16, 2)], [], [], []),
            ("nv18", [3, 6, 9, 12, 15, 18, 20, 22, 24, 26], [(17, 2)], [], [(27, 2, "Trực thay nv19 (Bếp)")], []),

            # Nhân viên nghỉ trong mức miễn phạt (1-2 buổi nghỉ)
            ("nv14", [2, 4, 6, 8, 10, 12, 14, 16, 18], [(9, 2)], [(1, 2)], [], [(21, 2, "nv02", "Xin nghỉ việc gia đình")]),
            ("nv15", [3, 5, 7, 9, 11, 13, 15, 17], [(10, 2)], [], [], [(16, 1, "nv02", "Xin nghỉ khám bệnh"), (22, 2, "nv03", "Xin nghỉ có phép")]),
            ("nv07", [2, 4, 6, 8, 10, 12, 14, 16], [(7, 2)], [], [], [(15, 1, "nv06", "Xin nghỉ ốm"), (24, 2, "nv06", "Xin nghỉ việc riêng")]),
            ("nv10", [3, 5, 7, 9, 11, 13, 15, 17, 19], [(12, 2)], [], [], [(22, 1, "nv09", "Xin nghỉ sửa xe")]),

            # Nhân viên nghỉ nhiều VƯỢT định mức (>2 buổi -> PHẠT -200.000đ / buổi vượt)
            # nv17 (Vũ Thảo Vy - Phục vụ): 4 buổi nghỉ -> vượt 2 -> phạt 400.000đ
            ("nv17", [2, 4, 6, 8, 10, 12, 14], [], [], [], [
                (17, 1, "nv04", "Xin nghỉ buổi 1"),
                (23, 2, "nv04", "Xin nghỉ buổi 2"),
                (24, 1, "nv05", "Xin nghỉ buổi 3 (vượt mức)"),
                (26, 2, "nv04", "Xin nghỉ buổi 4 (vượt mức)"),
            ]),
            # nv19 (Ngô Minh Khôi - Bếp): 3 buổi nghỉ -> vượt 1 -> phạt 200.000đ
            ("nv19", [3, 5, 7, 9, 11, 13, 15, 17], [(8, 2)], [], [], [
                (20, 2, "nv06", "Xin nghỉ buổi 1"),
                (22, 1, "nv06", "Xin nghỉ buổi 2"),
                (27, 2, "nv18", "Xin nghỉ buổi 3 (vượt mức)"),
            ]),
            # nv22 (Lý Gia Huy - Giao hàng): 3 buổi nghỉ -> vượt 1 -> phạt 200.000đ
            ("nv22", [2, 5, 8, 11, 14, 17, 19], [], [], [], [
                (23, 1, "nv21", "Xin nghỉ buổi 1"),
                (25, 2, "nv21", "Xin nghỉ buổi 2"),
                (28, 1, "nv09", "Xin nghỉ buổi 3 (vượt mức)"),
            ]),
        ]

        for uname, normal_days, ot_slots, hol_slots, sub_slots, leave_slots in plans:
            eid = by_user.get(uname)
            if not eid:
                continue
            is_cashier = uname in ("nv02", "nv03", "nv14", "nv15")

            # Ca lễ Tết Dương lịch 01/01 (x3)
            for d_num, ca_id in hol_slots:
                if _ensure_shift(
                    cur, eid, ca_id, f"2027-01-{d_num:02d}",
                    la_truong_ca=is_cashier,
                    trang_thai="Đi làm",
                    he_so=3.0,
                    loai_cong="Ngày lễ / Tết (x3)",
                    ghi_chu=f"{SEED_TAG} Trực Tết Dương lịch x3",
                ):
                    shifts_added += 1

            # Ca thường (x1)
            for idx, d_num in enumerate(normal_days):
                ca_id = 1 if idx % 2 == 0 else 2
                if _ensure_shift(
                    cur, eid, ca_id, f"2027-01-{d_num:02d}",
                    la_truong_ca=is_cashier,
                    trang_thai="Đi làm",
                    he_so=1.0,
                    loai_cong="Ca thường",
                ):
                    shifts_added += 1

            # Ca tăng ca (x2)
            for d_num, ca_id in ot_slots:
                if _ensure_shift(
                    cur, eid, ca_id, f"2027-01-{d_num:02d}",
                    la_truong_ca=is_cashier,
                    trang_thai="Đi làm",
                    he_so=2.0,
                    loai_cong="Tăng ca (x2)",
                    ghi_chu=f"{SEED_TAG} Tăng ca cao điểm Tết x2",
                ):
                    shifts_added += 1

            # Ca trực thay đồng nghiệp (TrangThaiCa = 'Trực thay', vẫn hưởng công + thưởng trực thay)
            for d_num, ca_id, note in sub_slots:
                if _ensure_shift(
                    cur, eid, ca_id, f"2027-01-{d_num:02d}",
                    la_truong_ca=is_cashier,
                    trang_thai="Trực thay",
                    he_so=1.0,
                    loai_cong="Ca thường",
                    ghi_chu=f"{SEED_TAG} {note}",
                ):
                    shifts_added += 1

            # Buổi xin nghỉ (có ghi rõ người trực thay)
            for d_num, ca_id, sub_user, reason in leave_slots:
                sub_id = by_user.get(sub_user)
                if _ensure_shift(
                    cur, eid, ca_id, f"2027-01-{d_num:02d}",
                    la_truong_ca=False,
                    trang_thai="Xin nghỉ",
                    he_so=1.0,
                    loai_cong="Ca thường",
                    thay_the_id=sub_id,
                    ghi_chu=f"{SEED_TAG} {reason}",
                ):
                    shifts_added += 1

        # ------------------------------------------------------------------
        # 2. Dữ liệu hóa đơn tháng 01/2027 cho RIÊNG KHỐI THU NGÂN (nv02, nv03, nv14, nv15)
        #    đồng thời ghi nhận số đơn Phục vụ tiếp nhận & số đơn Giao hàng giao thành công
        # ------------------------------------------------------------------
        cur.execute("SELECT COUNT(*) FROM DONHANG WHERE CHARINDEX(?, ISNULL(GhiChu, N'')) > 0", (SEED_TAG,))
        existing_seeded_orders = int(cur.fetchone()[0] or 0)

        if existing_seeded_orders == 0:
            # Danh sách đơn mẫu: (thu_ngan_user, phuc_vu_hoac_tn_user, shipper_user_or_None, ngay_day, qty_multiplier)
            # Giá món sp_prices[0] ~ 39.000đ, sp_prices[1] ~ 42.000đ -> 1 bộ ~ 200k-950k để phân bậc mốc 5tr & 15tr rõ ràng!
            cashier_order_plan = [
                # nv02 Trần Thị Mai — 18 đơn (~16.5tr -> vượt mốc 15tr!)
                ("nv02", "nv04", "nv09", 18, 10),
                # nv03 Lê Thị Hoa — 14 đơn (~11.0tr -> vượt mốc 5tr!)
                ("nv03", "nv05", "nv21", 14, 9),
                # nv14 Nguyễn Thị Kim Anh — 10 đơn (~6.8tr -> vượt mốc 5tr!)
                ("nv14", "nv16", "nv10", 10, 8),
                # nv15 Trần Bảo Ngọc — 6 đơn (~3.6tr -> hoa hồng 2%)
                ("nv15", "nv17", "nv22", 6, 7),
            ]
            sp1_id, sp1_price = sp_prices[0]
            sp2_id, sp2_price = sp_prices[1] if len(sp_prices) > 1 else sp_prices[0]

            for cashier_u, server_u, shipper_u, count_orders, qty_scale in cashier_order_plan:
                tn_id = by_user.get(cashier_u)
                sv_id = by_user.get(server_u) or tn_id
                sh_id = by_user.get(shipper_u)
                if not tn_id:
                    continue

                for i in range(count_orders):
                    day_num = 2 + (i % 24)
                    dt_str = f"2027-01-{day_num:02d} {10 + (i % 9):02d}:{(i * 7) % 60:02d}:00"
                    is_delivery = (i % 2 == 0) and (sh_id is not None)
                    loai_pv = "Giao hàng tận nơi" if is_delivery else "Ăn tại quán"
                    so_ban = None if is_delivery else (1 + (i % 12))
                    ma_kenh = 2 if is_delivery else 1
                    phi_giao = 15000 if is_delivery else 0

                    # Người tiếp nhận đơn: Phục vụ (khi ăn tại quán) hoặc Thu ngân (khi online)
                    ma_nv_don = sv_id if not is_delivery else tn_id

                    cur.execute(
                        """
                        INSERT INTO DONHANG
                            (MaKhachHang, MaNhanVien, MaKenh, NgayDat, LoaiPhucVu, SoBan, SoThuTuMangDi, TrangThaiDon, GhiChu)
                        OUTPUT INSERTED.MaDonHang
                        VALUES (NULL, ?, ?, ?, ?, ?, NULL, N'Đã phục vụ/Đã giao', ?)
                        """,
                        (ma_nv_don, ma_kenh, dt_str, loai_pv, so_ban, f"{SEED_TAG} Đơn {cashier_u} #{i + 1}"),
                    )
                    ma_dh = int(cur.fetchone()[0])

                    q1 = qty_scale + (i % 3)
                    q2 = max(2, qty_scale - 1)
                    cur.execute(
                        """
                        INSERT INTO CT_DONHANG (MaDonHang, STT, MaSP, MaCombo, SoLuong, DonGiaBan, GhiChuMon)
                        VALUES (?, 1, ?, NULL, ?, ?, NULL),
                               (?, 2, ?, NULL, ?, ?, NULL)
                        """,
                        (ma_dh, sp1_id, q1, sp1_price, ma_dh, sp2_id, q2, sp2_price),
                    )
                    tong_hang = q1 * sp1_price + q2 * sp2_price
                    tien_vat = round(tong_hang * 0.08)
                    tong_tt = tong_hang + tien_vat + phi_giao

                    if is_delivery:
                        cur.execute(
                            """
                            INSERT INTO GIAOHANG
                                (MaDonHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiGiao, PhiGiaoHang, MaNhanVienGiao, ThoiGianGiaoThucTe)
                            VALUES (?, N'Khách đặt Tết 2027', '0905123456', N'TP Huế', ?, ?, ?)
                            """,
                            (ma_dh, phi_giao, sh_id, dt_str),
                        )

                    cur.execute(
                        """
                        INSERT INTO HOADON
                            (MaDonHang, MaNhanVienLap, MaKM, NgayLap, TongTienHang, TienGiamGia, PhiGiaoHang, ThueVATPhanTram, TienThueVAT)
                        OUTPUT INSERTED.MaHoaDon
                        VALUES (?, ?, NULL, ?, ?, 0, ?, 8, ?)
                        """,
                        (ma_dh, tn_id, dt_str, tong_hang, phi_giao, tien_vat),
                    )
                    ma_hd = int(cur.fetchone()[0])

                    cur.execute(
                        """
                        INSERT INTO THANHTOAN (MaHoaDon, PhuongThuc, SoTien, ThoiGian, MaThamChieu, TrangThai)
                        VALUES (?, N'Tiền mặt', ?, ?, ?, N'Thành công')
                        """,
                        (ma_hd, tong_tt, dt_str, f"SEED27-{ma_hd}"),
                    )
                    orders_added += 1

        # ------------------------------------------------------------------
        # 3. Phiếu nhập kho tháng 01/2027 cho Nhân viên kho (nv08, nv20) để có chỉ số hiệu suất kho
        # ------------------------------------------------------------------
        cur.execute("SELECT COUNT(*) FROM PHIEUNHAPKHO WHERE CHARINDEX(?, ISNULL(GhiChu, N'')) > 0", (SEED_TAG,))
        existing_seeded_imports = int(cur.fetchone()[0] or 0)
        if existing_seeded_imports == 0:
            ql_id = by_user.get("nv01", 1)
            for kho_u, n_phieu in [("nv08", 6), ("nv20", 4)]:
                kho_id = by_user.get(kho_u)
                if not kho_id:
                    continue
                for k in range(n_phieu):
                    dt_str = f"2027-01-{3 + k * 3:02d}"
                    cur.execute(
                        """
                        INSERT INTO PHIEUNHAPKHO (NgayNhap, MaNCC, MaNhanVienNhap, MaNhanVienDuyet, TrangThaiDuyet, NgayDuyet, GhiChu)
                        VALUES (?, ?, ?, ?, N'Đã duyệt', ?, ?)
                        """,
                        (dt_str, ma_ncc, kho_id, ql_id, dt_str, f"{SEED_TAG} Nhập lô định kỳ {kho_u} #{k + 1}"),
                    )
                    imports_added += 1

    return {
        "shifts_added": shifts_added,
        "orders_added": orders_added,
        "imports_added": imports_added,
    }


if __name__ == "__main__":
    res = seed_realistic_payroll_data()
    print("Da nap du lieu co so thang 01/2027:", res)
