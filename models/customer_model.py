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
               t.MaThe, t.DiemTichLuy, t.NgayXetHangTiepTheo, t.TrangThai AS TrangThaiThe,
               h.TenHang, h.TyLeUuDai
        FROM KHACHHANG kh
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        {where}
        ORDER BY kh.MaKhachHang DESC
        """,
        params,
    )


def _normalize_phone(phone: str) -> str:
    """Chuẩn hóa SĐT: bỏ khoảng trắng, dấu chấm, dấu gạch ngang."""
    return "".join(ch for ch in (phone or "").strip() if ch not in " .-")


def find_customer_by_phone(phone: str) -> dict[str, Any] | None:
    cleaned = _normalize_phone(phone)
    if not cleaned:
        return None
    return query_one(
        """
        SELECT kh.MaKhachHang, kh.HoTen, kh.SoDienThoai, kh.Email, kh.NgayTao,
               t.MaThe, t.DiemTichLuy, t.NgayDangKy, t.NgayXetHangTiepTheo,
               t.TrangThai AS TrangThaiThe,
               h.MaHang, h.TenHang, h.DiemToiThieu, h.TyLeUuDai
        FROM KHACHHANG kh
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        WHERE REPLACE(REPLACE(REPLACE(LTRIM(RTRIM(kh.SoDienThoai)), ' ', ''), '.', ''), '-', '') = ?
        """,
        (cleaned,),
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


# --- Phản hồi & Đánh giá sao khách hàng ---


def create_feedback(
    ma_kh: int | None,
    ma_don: int | None,
    kenh_tiep_nhan: str,
    loai_phan_hoi: str,
    noi_dung: str,
    so_sao: int | None = None,
) -> int:
    clean_stars = None
    if so_sao is not None:
        val = int(so_sao)
        if 1 <= val <= 5:
            clean_stars = val
    sql = """
        INSERT INTO PHANHOI (MaKhachHang, MaDonHang, KenhTiepNhan, LoaiPhanHoi, NoiDung, SoSao, TrangThaiXuLy)
        VALUES (?, ?, ?, ?, ?, ?, N'Mới tiếp nhận')
    """
    return execute_insert_identity(sql, (ma_kh, ma_don, kenh_tiep_nhan, loai_phan_hoi, noi_dung.strip(), clean_stars))


def get_rating_summary() -> dict[str, Any]:
    """Tổng hợp điểm đánh giá trung bình theo thang 1–5 sao và phân bố từng mức sao."""
    row = query_one(
        """
        SELECT COUNT(SoSao) AS TongDanhGia,
               ISNULL(AVG(CAST(SoSao AS FLOAT)), 0) AS DiemTrungBinh,
               SUM(CASE WHEN SoSao = 5 THEN 1 ELSE 0 END) AS Sao5,
               SUM(CASE WHEN SoSao = 4 THEN 1 ELSE 0 END) AS Sao4,
               SUM(CASE WHEN SoSao = 3 THEN 1 ELSE 0 END) AS Sao3,
               SUM(CASE WHEN SoSao = 2 THEN 1 ELSE 0 END) AS Sao2,
               SUM(CASE WHEN SoSao = 1 THEN 1 ELSE 0 END) AS Sao1
        FROM PHANHOI
        WHERE SoSao IS NOT NULL
        """
    )
    if not row:
        return {"TongDanhGia": 0, "DiemTrungBinh": 0.0, "Breakdown": [(s, 0, 0) for s in (5, 4, 3, 2, 1)]}
    total = int(row["TongDanhGia"] or 0)
    avg = round(float(row["DiemTrungBinh"] or 0.0), 1)
    breakdown = []
    for s in (5, 4, 3, 2, 1):
        cnt = int(row[f"Sao{s}"] or 0)
        pct = int(round((cnt / total) * 100)) if total > 0 else 0
        breakdown.append((s, cnt, pct))
    return {"TongDanhGia": total, "DiemTrungBinh": avg, "Breakdown": breakdown}


def list_public_reviews(limit: int = 12) -> list[dict[str, Any]]:
    """Danh sách đánh giá sao công khai gần nhất của khách hàng."""
    return query_all(
        f"""
        SELECT TOP {int(limit)} ph.MaPhanHoi, ph.MaDonHang, ph.LoaiPhanHoi, ph.NoiDung, ph.SoSao,
               ph.ThoiGianTiepNhan, ph.KetQuaXuLy,
               COALESCE(kh.HoTen, N'Khách hàng Jollibee') AS TenKhachHang
        FROM PHANHOI ph
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = ph.MaKhachHang
        WHERE ph.SoSao IS NOT NULL
        ORDER BY ph.ThoiGianTiepNhan DESC, ph.MaPhanHoi DESC
        """
    )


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
               ph.MaDonHang, ph.KenhTiepNhan, ph.LoaiPhanHoi, ph.NoiDung, ph.SoSao,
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


def update_card_status(ma_the: int, trang_thai: str) -> None:
    """Chuyển trạng thái thẻ thành viên (không xóa vật lý thẻ đã phát sinh giao dịch)."""
    allowed = ("Đang hoạt động", "Tạm khóa", "Đã hủy")
    if trang_thai not in allowed:
        raise ValueError("Trạng thái thẻ không hợp lệ.")
    execute_write(
        "UPDATE THETHANHVIEN SET TrangThai = ? WHERE MaThe = ?",
        (trang_thai, ma_the),
    )


def adjust_member_points(ma_the: int, so_diem: int, ly_do: str = "Điều chỉnh") -> int:
    """Cộng/trừ điểm thành viên trong 1 transaction: ghi LICHSU_DIEM và cập nhật lại hạng thẻ."""
    allowed_reasons = ("Tích điểm", "Đổi ưu đãi", "Hết hạn", "Điều chỉnh")
    if so_diem == 0:
        raise ValueError("Số điểm điều chỉnh phải khác 0.")
    if ly_do not in allowed_reasons:
        raise ValueError("Lý do biến động điểm không hợp lệ.")

    with db_cursor(commit=True) as cur:
        cur.execute("SELECT DiemTichLuy, TrangThai FROM THETHANHVIEN WHERE MaThe = ?", (ma_the,))
        row = cur.fetchone()
        if not row:
            raise ValueError("Không tìm thấy thẻ thành viên.")
        if row[1] != "Đang hoạt động":
            raise ValueError("Chỉ có thể điều chỉnh điểm cho thẻ đang hoạt động.")

        new_points = int(row[0]) + int(so_diem)
        if new_points < 0:
            raise ValueError("Điểm tích lũy sau điều chỉnh không được âm.")

        cur.execute(
            """
            SELECT TOP 1 MaHang
            FROM HANGTHANHVIEN
            WHERE DiemToiThieu <= ?
            ORDER BY DiemToiThieu DESC
            """,
            (new_points,),
        )
        tier = cur.fetchone()
        ma_hang = int(tier[0]) if tier else 1

        cur.execute(
            "UPDATE THETHANHVIEN SET DiemTichLuy = ?, MaHang = ? WHERE MaThe = ?",
            (new_points, ma_hang, ma_the),
        )
        cur.execute(
            """
            INSERT INTO LICHSU_DIEM (MaThe, MaHoaDon, SoDiem, LyDo)
            VALUES (?, NULL, ?, ?)
            """,
            (ma_the, int(so_diem), ly_do),
        )
        return new_points


def run_periodic_tier_review(review_date: str | None = None) -> dict[str, int]:
    """Gọi sp_XetHangThanhVienDinhKy để xét nâng/giữ/hạ hạng định kỳ cho toàn bộ thẻ đến kỳ."""
    with db_cursor(commit=True) as cur:
        cur.execute("EXEC dbo.sp_XetHangThanhVienDinhKy @NgayXet = ?", (review_date or None,))
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        if not row:
            return {"SoTheDaXet": 0, "SoTheHaHang": 0, "SoTheNangHang": 0, "SoTheGiuNguyen": 0}
        return {
            "SoTheDaXet": int(row[0] or 0),
            "SoTheHaHang": int(row[1] or 0),
            "SoTheNangHang": int(row[2] or 0),
            "SoTheGiuNguyen": int(row[3] or 0),
        }


def list_recent_point_history(limit: int = 30) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT TOP (?) ls.MaGDDiem, ls.MaThe, ls.MaHoaDon, ls.SoDiem, ls.LyDo,
               ls.ThoiGian, ls.NgayHetHan, kh.HoTen, kh.SoDienThoai
        FROM LICHSU_DIEM ls
        JOIN THETHANHVIEN t ON t.MaThe = ls.MaThe
        JOIN KHACHHANG kh ON kh.MaKhachHang = t.MaKhachHang
        ORDER BY ls.ThoiGian DESC, ls.MaGDDiem DESC
        """,
        (limit,),
    )
