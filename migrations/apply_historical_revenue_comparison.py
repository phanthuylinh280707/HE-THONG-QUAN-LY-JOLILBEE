"""Nạp dữ liệu doanh thu lịch sử nhiều tháng & nhiều quý trong năm 2026 (Q1, Q2, Q3, Q4/2026)
với các giai đoạn tăng/giảm tự nhiên và đa dạng món Best Seller để phục vụ:
- Bảng so sánh doanh thu giữa các Tháng (tăng/giảm % & VNĐ)
- Bảng so sánh doanh thu giữa các Quý (tăng/giảm % & VNĐ)
- Danh sách các món BEST SELLER đa dạng (Gà giòn, Gà sốt cay, Mì Ý, Cơm gà, Khoai tây, Đồ uống...)

Script hoàn toàn idempotent (chạy nhiều lần không chèn trùng) và KHÔNG ảnh hưởng số liệu tháng 11/2026 hay 01/2027.
"""

from __future__ import annotations

import os
import sys

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from utils.db import db_cursor, query_all

SEED_TAG = "[SEED-HIST-2026]"


def seed_historical_revenue_2026() -> dict[str, int]:
    products = query_all(
        "SELECT MaSP, TenSP, DonGia FROM SANPHAM WHERE TrangThai = N'Đang bán' ORDER BY MaSP"
    )
    if not products:
        raise RuntimeError("Không có sản phẩm đang bán trong SANPHAM.")
    sp_map = {int(p["MaSP"]): int(p["DonGia"]) for p in products}
    avail_ids = list(sp_map.keys())

    def pick_sp(preferred_id: int) -> tuple[int, int]:
        if preferred_id in sp_map:
            return preferred_id, sp_map[preferred_id]
        fallback = avail_ids[preferred_id % len(avail_ids)]
        return fallback, sp_map[fallback]

    cashiers = query_all(
        """
        SELECT nv.MaNhanVien
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE cv.TenChucVu = N'Thu ngân' AND nv.TrangThai = N'Đang làm việc'
        ORDER BY nv.MaNhanVien
        """
    )
    cashier_ids = [int(c["MaNhanVien"]) for c in cashiers] or [2]

    inserted = 0
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT COUNT(*) FROM DONHANG WHERE CHARINDEX(?, ISNULL(GhiChu, N'')) > 0", (SEED_TAG,))
        if int(cur.fetchone()[0] or 0) > 0:
            return {"orders_added": 0}

        # Kế hoạch doanh thu đa tháng/đa quý năm 2026 có tăng & giảm rõ rệt:
        # Q1/2026 (~15.5tr): 02/2026 (~7.2tr), 03/2026 (~8.3tr -> Tăng)
        # Q2/2026 (~24.0tr -> Tăng mạnh mùa hè): 05/2026 (~11.0tr -> Tăng), 06/2026 (~13.0tr -> Tăng)
        # Q3/2026 (~18.5tr -> Giảm nhẹ mùa mưa): 08/2026 (~10.5tr -> Giảm), 09/2026 (~8.0tr -> Giảm)
        # Q4/2026 (~28.5tr -> Tăng mạnh cuối năm, cộng với 11/2026 & 12/2026 sẵn có): 10/2026 (~20.5tr -> Tăng mạnh)
        # Q1/2027 (~37.7tr sẵn có từ 01/2027 -> Bùng nổ mùa Tết!)
        # Mỗi tuple: (year, month, num_orders, qty_scale, primary_sp_list)
        monthly_plans = [
            (2026, 2, 10, 5, [1, 4, 13, 11]),   # Q1/2026 - Tháng 02
            (2026, 3, 12, 5, [1, 2, 4, 14]),    # Q1/2026 - Tháng 03 (Tăng)
            (2026, 5, 14, 6, [1, 4, 6, 15]),    # Q2/2026 - Tháng 05 (Tăng)
            (2026, 6, 16, 6, [1, 2, 4, 11]),    # Q2/2026 - Tháng 06 (Tăng)
            (2026, 8, 13, 6, [2, 4, 6, 13]),    # Q3/2026 - Tháng 08 (Giảm)
            (2026, 9, 10, 5, [1, 4, 11, 17]),   # Q3/2026 - Tháng 09 (Giảm)
            (2026, 10, 18, 7, [1, 2, 4, 6]),    # Q4/2026 - Tháng 10 (Tăng mạnh)
        ]

        for yr, mo, num_orders, q_scale, sp_cycle in monthly_plans:
            for i in range(num_orders):
                day_num = 2 + (i * 2) % 25
                dt_str = f"{yr:04d}-{mo:02d}-{day_num:02d} {11 + (i % 8):02d}:{(i * 9) % 60:02d}:00"
                tn_id = cashier_ids[i % len(cashier_ids)]
                kenh_id = 1 if i % 3 != 0 else 2
                so_ban = 1 + (i % 10)

                cur.execute(
                    """
                    INSERT INTO DONHANG
                        (MaKhachHang, MaNhanVien, MaKenh, NgayDat, LoaiPhucVu, SoBan, SoThuTuMangDi, TrangThaiDon, GhiChu)
                    OUTPUT INSERTED.MaDonHang
                    VALUES (NULL, ?, ?, ?, N'Ăn tại quán', ?, NULL, N'Đã phục vụ/Đã giao', ?)
                    """,
                    (tn_id, kenh_id, dt_str, so_ban, f"{SEED_TAG} Đơn {mo:02d}/{yr} #{i + 1}"),
                )
                ma_dh = int(cur.fetchone()[0])

                sp_a_id, sp_a_price = pick_sp(sp_cycle[i % len(sp_cycle)])
                sp_b_id, sp_b_price = pick_sp(sp_cycle[(i + 1) % len(sp_cycle)])
                if sp_b_id == sp_a_id:
                    sp_b_id, sp_b_price = pick_sp(avail_ids[(i + 2) % len(avail_ids)])

                qa = q_scale + (i % 3)
                qb = max(2, q_scale - 1)
                cur.execute(
                    """
                    INSERT INTO CT_DONHANG (MaDonHang, STT, MaSP, MaCombo, SoLuong, DonGiaBan, GhiChuMon)
                    VALUES (?, 1, ?, NULL, ?, ?, NULL),
                           (?, 2, ?, NULL, ?, ?, NULL)
                    """,
                    (ma_dh, sp_a_id, qa, sp_a_price, ma_dh, sp_b_id, qb, sp_b_price),
                )
                tong_hang = qa * sp_a_price + qb * sp_b_price
                tien_vat = round(tong_hang * 0.08)
                tong_tt = tong_hang + tien_vat

                cur.execute(
                    """
                    INSERT INTO HOADON
                        (MaDonHang, MaNhanVienLap, MaKM, NgayLap, TongTienHang, TienGiamGia, PhiGiaoHang, ThueVATPhanTram, TienThueVAT)
                    OUTPUT INSERTED.MaHoaDon
                    VALUES (?, ?, NULL, ?, ?, 0, 0, 8, ?)
                    """,
                    (ma_dh, tn_id, dt_str, tong_hang, tien_vat),
                )
                ma_hd = int(cur.fetchone()[0])

                cur.execute(
                    """
                    INSERT INTO THANHTOAN (MaHoaDon, PhuongThuc, SoTien, ThoiGian, MaThamChieu, TrangThai)
                    VALUES (?, N'Tiền mặt', ?, ?, ?, N'Thành công')
                    """,
                    (ma_hd, tong_tt, dt_str, f"HIST26-{ma_hd}"),
                )
                inserted += 1

    return {"orders_added": inserted}


if __name__ == "__main__":
    print("Da nap doanh thu lich su 2026:", seed_historical_revenue_2026())
