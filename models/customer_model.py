"""Model quản lý khách hàng, địa chỉ giao hàng, thẻ thành viên, điểm và phản hồi."""

from __future__ import annotations

from datetime import date
from typing import Any

from utils.db import db_cursor, execute_insert_identity, execute_write, query_all, query_one


def list_tiers() -> list[dict[str, Any]]:
    return query_all(
        "SELECT MaHang, TenHang, DiemToiThieu, TyLeUuDai FROM HANGTHANHVIEN ORDER BY DiemToiThieu ASC"
    )


def list_customers(search: str | None = None) -> list[dict[str, Any]]:
    where = ""
    params: tuple[Any, ...] = ()
    if search:
        where = "WHERE kh.HoTen LIKE ? OR kh.SoDienThoai LIKE ?"
        like = f"%{search.strip()}%"
        params = (like, like)
    return query_all(
        f"""
        SELECT kh.MaKhachHang, kh.HoTen, kh.SoDienThoai, kh.Email, kh.NgayTao,
               t.MaThe, t.DiemTichLuy, t.TrangThai AS TrangThaiThe,
               h.TenHang, h.TyLeUuDai
        FROM KHACHHANG kh
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        {where}
        ORDER BY kh.MaKhachHang DESC
        """,
        params,
    )


def find_customer_by_phone(phone: str) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT kh.MaKhachHang, kh.HoTen, kh.SoDienThoai, kh.Email, kh.NgayTao,
               t.MaThe, t.DiemTichLuy, t.NgayDangKy, t.NgayXetHangTiepTheo,
               t.TrangThai AS TrangThaiThe,
               h.MaHang, h.TenHang, h.DiemToiThieu, h.TyLeUuDai
        FROM KHACHHANG kh
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        WHERE kh.SoDienThoai = ?
        """,
        (phone.strip(),),
    )


def get_customer_profile(phone: str) -> dict[str, Any] | None:
    customer = find_customer_by_phone(phone)
    if not customer:
        return None
    ma_kh = int(customer["MaKhachHang"])
    customer["DiaChi"] = query_all(
        """
        SELECT MaDiaChi, TenNguoiNhan, SoDienThoaiNhan, DiaChiChiTiet, GhiChuDuongDi, LaMacDinh
        FROM DIACHI_KH
        WHERE MaKhachHang = ?
        ORDER BY LaMacDinh DESC, MaDiaChi DESC
        """,
        (ma_kh,),
    )
    if customer.get("MaThe"):
        customer["LichSuDiem"] = query_all(
            """
            SELECT MaGDDiem, MaHoaDon, SoDiem, LyDo, ThoiGian, NgayHetHan
            FROM LICHSU_DIEM
            WHERE MaThe = ?
            ORDER BY ThoiGian DESC, MaGDDiem DESC
            """,
            (int(customer["MaThe"]),),
        )
    else:
        customer["LichSuDiem"] = []

    customer["DonHang"] = query_all(
        """
        SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.TrangThaiDon,
               hd.MaHoaDon,
               (hd.TongTienHang - hd.TienGiamGia + hd.PhiGiaoHang) AS TongThanhToan
        FROM DONHANG dh
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        LEFT JOIN HOADON hd ON hd.MaDonHang = dh.MaDonHang
        WHERE dh.MaKhachHang = ?
        ORDER BY dh.NgayDat DESC
        """,
        (ma_kh,),
    )
    return customer


def register_customer_and_card(
    ho_ten: str,
    sdt: str,
    email: str | None = None,
    dia_chi: str | None = None,
    ghi_chu_duong: str | None = None,
) -> int:
    """Đăng ký khách hàng mới, tự mở thẻ thành viên hạng Thường và lưu địa chỉ mặc định (nếu có)."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO KHACHHANG (HoTen, SoDienThoai, Email)
            VALUES (?, ?, ?);
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ho_ten.strip(), sdt.strip(), email.strip() if email else None),
        )
        while cur.description is None and cur.nextset():
            pass
        ma_kh = int(cur.fetchone()[0])

        cur.execute("SELECT TOP 1 MaHang FROM HANGTHANHVIEN ORDER BY DiemToiThieu ASC")
        tier_row = cur.fetchone()
        ma_hang = int(tier_row[0]) if tier_row else 1

        next_review = date(date.today().year + 1, 1, 1)
        cur.execute(
            """
            INSERT INTO THETHANHVIEN (MaKhachHang, MaHang, DiemTichLuy, NgayXetHangTiepTheo, TrangThai)
            VALUES (?, ?, 0, ?, N'Đang hoạt động')
            """,
            (ma_kh, ma_hang, next_review),
        )

        if dia_chi and dia_chi.strip():
            cur.execute(
                """
                INSERT INTO DIACHI_KH (MaKhachHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiChiTiet, GhiChuDuongDi, LaMacDinh)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (ma_kh, ho_ten.strip(), sdt.strip(), dia_chi.strip(), ghi_chu_duong or None),
            )
        return ma_kh


def add_customer_address(
    ma_kh: int,
    ten_nguoi_nhan: str,
    sdt_nhan: str,
    dia_chi: str,
    ghi_chu: str | None,
    la_mac_dinh: bool = False,
) -> int:
    with db_cursor(commit=True) as cur:
        if la_mac_dinh:
            cur.execute("UPDATE DIACHI_KH SET LaMacDinh = 0 WHERE MaKhachHang = ?", (ma_kh,))
        cur.execute(
            """
            INSERT INTO DIACHI_KH (MaKhachHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiChiTiet, GhiChuDuongDi, LaMacDinh)
            VALUES (?, ?, ?, ?, ?, ?);
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            (ma_kh, ten_nguoi_nhan.strip(), sdt_nhan.strip(), dia_chi.strip(), ghi_chu or None, 1 if la_mac_dinh else 0),
        )
        while cur.description is None and cur.nextset():
            pass
        return int(cur.fetchone()[0])


# --- Phản hồi khách hàng ---


def create_feedback(
    ma_kh: int | None,
    ma_don: int | None,
    kenh_tiep_nhan: str,
    loai_phan_hoi: str,
    noi_dung: str,
) -> int:
    sql = """
        INSERT INTO PHANHOI (MaKhachHang, MaDonHang, KenhTiepNhan, LoaiPhanHoi, NoiDung, TrangThaiXuLy)
        VALUES (?, ?, ?, ?, ?, N'Mới tiếp nhận')
    """
    return execute_insert_identity(sql, (ma_kh, ma_don, kenh_tiep_nhan, loai_phan_hoi, noi_dung.strip()))


def list_feedbacks(status: str | None = None, loai: str | None = None) -> list[dict[str, Any]]:
    where = []
    params: list[Any] = []
    if status:
        where.append("ph.TrangThaiXuLy = ?")
        params.append(status)
    if loai:
        where.append("ph.LoaiPhanHoi = ?")
        params.append(loai)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    return query_all(
        f"""
        SELECT ph.MaPhanHoi, ph.MaKhachHang, kh.HoTen AS TenKhachHang, kh.SoDienThoai,
               ph.MaDonHang, ph.KenhTiepNhan, ph.LoaiPhanHoi, ph.NoiDung,
               ph.ThoiGianTiepNhan, ph.TrangThaiXuLy, ph.KetQuaXuLy, ph.ThoiGianXuLy,
               nv.HoTen AS NhanVienXuLy
        FROM PHANHOI ph
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = ph.MaKhachHang
        LEFT JOIN NHANVIEN nv  ON nv.MaNhanVien = ph.MaNhanVienXuLy
        {where_sql}
        ORDER BY CASE ph.TrangThaiXuLy WHEN N'Mới tiếp nhận' THEN 0 WHEN N'Đang xử lý' THEN 1 ELSE 2 END,
                 ph.ThoiGianTiepNhan DESC
        """,
        tuple(params),
    )


def process_feedback(ma_ph: int, ma_nv: int, trang_thai: str, ket_qua: str | None) -> None:
    execute_write(
        """
        UPDATE PHANHOI
        SET MaNhanVienXuLy = ?,
            TrangThaiXuLy = ?,
            KetQuaXuLy = ?,
            ThoiGianXuLy = CASE WHEN ? = N'Đã xử lý' THEN GETDATE() ELSE ThoiGianXuLy END
        WHERE MaPhanHoi = ?
        """,
        (ma_nv, trang_thai, ket_qua or None, trang_thai, ma_ph),
    )
