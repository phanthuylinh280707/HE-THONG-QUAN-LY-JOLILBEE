"""Model lập hóa đơn (sp_LapHoaDon), thanh toán, đối soát đối tác và in hóa đơn."""

from __future__ import annotations

from typing import Any

from config import Config, DEFAULT_VAT_RATE
from utils.db import AppDBError, db_cursor, execute_write, query_all, query_one


def compute_vat_breakdown(tong_thanh_toan: int | float, vat_rate: int | None = None) -> dict[str, int]:
    """Tách tiền trước thuế và thuế GTGT (VAT) từ tổng thanh toán đã bao gồm VAT (chuẩn F&B Việt Nam)."""
    rate = Config.VAT_RATE if vat_rate is None else int(vat_rate)
    total = max(0, int(round(float(tong_thanh_toan or 0))))
    if rate <= 0 or total == 0:
        return {"ThueSuatVAT": max(0, rate), "TienTruocThue": total, "TienThueVAT": 0}
    pre_tax = int(round(total / (1.0 + rate / 100.0)))
    vat_amt = total - pre_tax
    return {"ThueSuatVAT": rate, "TienTruocThue": pre_tax, "TienThueVAT": vat_amt}


def create_invoice_via_sp(
    ma_don_hang: int,
    ma_nhan_vien_lap: int,
    phuong_thuc: str,
    ma_km: int | None = None,
    ma_tham_chieu: str | None = None,
    thue_suat_vat: float = DEFAULT_VAT_RATE,
) -> int:
    """Gọi dbo.sp_LapHoaDon (tự tính thuế VAT, khuyến mãi, ưu đãi hạng thành viên và tạo THANHTOAN)."""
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
                @ThueSuatVAT = ?,
                @MaHoaDon = @MaHD OUTPUT;
            SELECT @MaHD AS MaHoaDon;
            """,
            (ma_don_hang, ma_nhan_vien_lap, ma_km, phuong_thuc, ma_tham_chieu or None, float(thue_suat_vat)),
        )
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        if not row or row[0] is None:
            raise AppDBError("Không thể lập hóa đơn cho đơn hàng này.")
        return int(row[0])


def get_invoice_id_by_order(ma_don_hang: int) -> int | None:
    row = query_one("SELECT MaHoaDon FROM HOADON WHERE MaDonHang = ?", (int(ma_don_hang),))
    return int(row["MaHoaDon"]) if row else None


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

    rows = query_all(
        f"""
        SELECT hd.MaHoaDon, hd.MaDonHang, hd.NgayLap,
               hd.TongTienHang, hd.TienGiamGia, hd.PhiGiaoHang,
               ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
               ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
               (hd.TongTienHang - hd.TienGiamGia) AS TienTruocThue,
               (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan,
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
    return rows


def get_invoice_for_print(ma_hoa_don: int) -> dict[str, Any] | None:
    inv = query_one(
        """
        SELECT hd.MaHoaDon, hd.MaDonHang, hd.NgayLap,
               hd.TongTienHang, hd.TienGiamGia, hd.PhiGiaoHang,
               ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
               ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
               (hd.TongTienHang - hd.TienGiamGia) AS TienTruocThue,
               (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan,
               nv.HoTen AS NhanVienLap, km.TenKM,
               dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi, dh.GhiChu, dh.TrangThaiDon,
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


def apply_member_point_redemption(
    ma_hoa_don: int,
    ma_the: int,
    redeem_points: int,
    discount_vnd: int,
) -> int:
    """Áp dụng đổi điểm ưu đãi lên hóa đơn vừa lập trong 1 transaction:
    - Trừ DiemTichLuy trên THETHANHVIEN và ghi LICHSU_DIEM (LyDo = N'Đổi ưu đãi')
    - Cộng thêm tiền giảm vào HOADON.TienGiamGia và giảm tương ứng THANHTOAN.SoTien
    (Bảo đảm ràng buộc TienGiamGia <= TongTienHang và THANHTOAN.SoTien > 0).
    Trả về số tiền thực tế đã giảm (VNĐ).
    """
    if redeem_points <= 0 or discount_vnd <= 0:
        return 0

    with db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT DiemTichLuy, TrangThai FROM THETHANHVIEN WHERE MaThe = ?",
            (ma_the,),
        )
        card = cur.fetchone()
        if not card or card[1] != "Đang hoạt động":
            raise AppDBError("Thẻ thành viên không hợp lệ hoặc không hoạt động.")
        if int(card[0]) < redeem_points:
            raise AppDBError("Số điểm tích lũy không đủ để đổi ưu đãi.")

        cur.execute(
            "SELECT TongTienHang, TienGiamGia, PhiGiaoHang, ISNULL(ThueVATPhanTram, 0), ISNULL(TienThueVAT, 0) FROM HOADON WHERE MaHoaDon = ?",
            (ma_hoa_don,),
        )
        hd = cur.fetchone()
        if not hd:
            raise AppDBError("Không tìm thấy hóa đơn để áp dụng đổi điểm.")

        tong_hang = int(hd[0])
        giam_hien_tai = int(hd[1])
        phi_giao = int(hd[2])
        vat_pct = float(hd[3] or 0)
        vat_hien_tai = int(hd[4] or 0)

        # Giữ TienGiamGia <= TongTienHang và tổng thanh toán tối thiểu 1.000đ (CK_THANHTOAN_SoTien > 0)
        max_by_goods = max(0, tong_hang - giam_hien_tai)
        current_payable = tong_hang - giam_hien_tai + vat_hien_tai + phi_giao
        max_by_payable = max(0, current_payable - 1000)
        applied = min(int(discount_vnd), max_by_goods, max_by_payable)
        if applied <= 0:
            return 0

        new_giam = giam_hien_tai + applied
        new_truoc_thue = max(0, tong_hang - new_giam)
        new_vat = int(round(new_truoc_thue * vat_pct / 100))
        new_payable = max(1000, new_truoc_thue + new_vat + phi_giao)

        cur.execute(
            "UPDATE THETHANHVIEN SET DiemTichLuy = DiemTichLuy - ? WHERE MaThe = ?",
            (redeem_points, ma_the),
        )
        cur.execute(
            """
            INSERT INTO LICHSU_DIEM (MaThe, MaHoaDon, SoDiem, LyDo)
            VALUES (?, ?, ?, N'Đổi ưu đãi')
            """,
            (ma_the, ma_hoa_don, -int(redeem_points)),
        )
        cur.execute(
            "UPDATE HOADON SET TienGiamGia = ?, TienThueVAT = ? WHERE MaHoaDon = ?",
            (new_giam, new_vat, ma_hoa_don),
        )
        cur.execute(
            "UPDATE THANHTOAN SET SoTien = ? WHERE MaHoaDon = ?",
            (new_payable, ma_hoa_don),
        )
        return applied
