"""Model xác thực, quản lý nhân sự, chức vụ, ca làm việc và bàn giao ca."""

from __future__ import annotations

from typing import Any

from utils.db import execute_insert_identity, execute_write, query_all, query_one


def find_employee_for_login(username: str) -> dict[str, Any] | None:
    """Lấy thông tin đăng nhập (chỉ dùng nội bộ tầng xác thực, không truyền MatKhau ra View)."""
    sql = """
        SELECT nv.MaNhanVien, nv.HoTen, nv.TenDangNhap, nv.MatKhau, nv.TrangThai,
               nv.MaChucVu, cv.TenChucVu, cv.MoTaQuyen
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TenDangNhap = ?
    """
    return query_one(sql, (username.strip(),))


def get_employee_by_id(emp_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT nv.MaNhanVien, nv.HoTen, nv.NgaySinh, nv.GioiTinh, nv.SoDienThoai,
               nv.DiaChi, nv.SoCCCD, nv.NgayVaoLam, nv.MaChucVu, nv.TenDangNhap,
               nv.TrangThai, cv.TenChucVu, cv.MoTaQuyen
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.MaNhanVien = ?
    """
    return query_one(sql, (emp_id,))


def get_employee_password_hash(emp_id: int) -> str | None:
    row = query_one("SELECT MatKhau FROM NHANVIEN WHERE MaNhanVien = ?", (emp_id,))
    return str(row["MatKhau"]) if row else None


def update_employee_password(emp_id: int, new_hash: str) -> None:
    execute_write("UPDATE NHANVIEN SET MatKhau = ? WHERE MaNhanVien = ?", (new_hash, emp_id))


def list_roles() -> list[dict[str, Any]]:
    return query_all("SELECT MaChucVu, TenChucVu, MoTaQuyen FROM CHUCVU ORDER BY MaChucVu")


def list_employees() -> list[dict[str, Any]]:
    sql = """
        SELECT nv.MaNhanVien, nv.HoTen, nv.NgaySinh, nv.GioiTinh, nv.SoDienThoai,
               nv.DiaChi, nv.SoCCCD, nv.NgayVaoLam, nv.MaChucVu, nv.TenDangNhap,
               nv.TrangThai, cv.TenChucVu
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        ORDER BY nv.TrangThai DESC, nv.MaChucVu, nv.MaNhanVien
    """
    return query_all(sql)


def list_active_employees_by_role(role_name: str) -> list[dict[str, Any]]:
    sql = """
        SELECT nv.MaNhanVien, nv.HoTen, cv.TenChucVu
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TrangThai = N'Đang làm việc' AND cv.TenChucVu = ?
        ORDER BY nv.MaNhanVien
    """
    return query_all(sql, (role_name,))


def get_default_online_cashier_id() -> int:
    """Lấy mã thu ngân (hoặc quản lý) đang làm việc để gán tiếp nhận đơn đặt online trên Website."""
    row = query_one(
        """
        SELECT TOP 1 nv.MaNhanVien
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TrangThai = N'Đang làm việc'
          AND cv.TenChucVu IN (N'Thu ngân', N'Quản lý')
        ORDER BY CASE WHEN cv.TenChucVu = N'Thu ngân' THEN 0 ELSE 1 END, nv.MaNhanVien
        """
    )
    if not row:
        raise ValueError("Chưa có nhân viên thu ngân hoặc quản lý đang làm việc để tiếp nhận đơn.")
    return int(row["MaNhanVien"])


def create_employee(
    ho_ten: str,
    ngay_sinh: str,
    gioi_tinh: str,
    sdt: str,
    dia_chi: str,
    so_cccd: str,
    ngay_vao_lam: str,
    ma_chuc_vu: int,
    ten_dang_nhap: str,
    mat_khau_hash: str,
) -> int:
    sql = """
        INSERT INTO NHANVIEN
            (HoTen, NgaySinh, GioiTinh, SoDienThoai, DiaChi, SoCCCD,
             NgayVaoLam, MaChucVu, TenDangNhap, MatKhau, TrangThai)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, N'Đang làm việc')
    """
    return execute_insert_identity(
        sql,
        (ho_ten, ngay_sinh, gioi_tinh, sdt, dia_chi, so_cccd, ngay_vao_lam, ma_chuc_vu, ten_dang_nhap, mat_khau_hash),
    )


def update_employee(
    emp_id: int,
    ho_ten: str,
    sdt: str,
    dia_chi: str,
    ma_chuc_vu: int,
) -> None:
    sql = """
        UPDATE NHANVIEN
        SET HoTen = ?, SoDienThoai = ?, DiaChi = ?, MaChucVu = ?
        WHERE MaNhanVien = ?
    """
    execute_write(sql, (ho_ten, sdt, dia_chi, ma_chuc_vu, emp_id))


def toggle_employee_status(emp_id: int) -> None:
    sql = """
        UPDATE NHANVIEN
        SET TrangThai = CASE WHEN TrangThai = N'Đang làm việc' THEN N'Đã nghỉ việc' ELSE N'Đang làm việc' END
        WHERE MaNhanVien = ?
    """
    execute_write(sql, (emp_id,))


# --- Ca làm việc, Phân công ca & Bàn giao ca ---


def list_shifts() -> list[dict[str, Any]]:
    return query_all("SELECT MaCa, TenCa, GioBatDau, GioKetThuc FROM CA_LAMVIEC ORDER BY GioBatDau")


def create_shift(ten_ca: str, gio_bat_dau: str, gio_ket_thuc: str) -> int:
    return execute_insert_identity(
        "INSERT INTO CA_LAMVIEC (TenCa, GioBatDau, GioKetThuc) VALUES (?, ?, ?)",
        (ten_ca, gio_bat_dau, gio_ket_thuc),
    )


def list_shift_assignments(ngay_lam: str | None = None) -> list[dict[str, Any]]:
    sql = """
        SELECT pc.MaPhanCong, pc.NgayLam, pc.LaTruongCa,
               nv.MaNhanVien, nv.HoTen, cv.TenChucVu,
               ca.MaCa, ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               bg.MaBanGiao
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv   ON cv.MaChucVu = nv.MaChucVu
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE (? IS NULL OR pc.NgayLam = ?)
        ORDER BY pc.NgayLam DESC, ca.GioBatDau, pc.LaTruongCa DESC, nv.HoTen
    """
    return query_all(sql, (ngay_lam, ngay_lam))


def assign_shift(ma_nv: int, ma_ca: int, ngay_lam: str, la_truong_ca: bool) -> int:
    return execute_insert_identity(
        "INSERT INTO PHANCONG_CA (MaNhanVien, MaCa, NgayLam, LaTruongCa) VALUES (?, ?, ?, ?)",
        (ma_nv, ma_ca, ngay_lam, 1 if la_truong_ca else 0),
    )


def list_handovers() -> list[dict[str, Any]]:
    sql = """
        SELECT bg.MaBanGiao, bg.MaPhanCong, bg.ThoiGianBanGiao,
               bg.TongThuHeThong, bg.TienMatThucTe,
               (bg.TienMatThucTe - bg.TongThuHeThong) AS ChenhLech,
               bg.GhiChu,
               pc.NgayLam, ca.TenCa,
               nvg.HoTen AS NguoiGiao,
               nvn.HoTen AS NguoiNhan
        FROM BANGIAO_CA bg
        JOIN PHANCONG_CA pc ON pc.MaPhanCong = bg.MaPhanCong
        JOIN CA_LAMVIEC ca  ON ca.MaCa = pc.MaCa
        JOIN NHANVIEN nvg   ON nvg.MaNhanVien = pc.MaNhanVien
        JOIN NHANVIEN nvn   ON nvn.MaNhanVien = bg.MaNhanVienNhan
        ORDER BY bg.ThoiGianBanGiao DESC
    """
    return query_all(sql)


def list_unhanded_assignments() -> list[dict[str, Any]]:
    sql = """
        SELECT pc.MaPhanCong, pc.NgayLam, ca.TenCa, nv.HoTen, cv.TenChucVu
        FROM PHANCONG_CA pc
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        JOIN NHANVIEN nv   ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv     ON cv.MaChucVu = nv.MaChucVu
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE bg.MaBanGiao IS NULL
        ORDER BY pc.NgayLam DESC, ca.GioBatDau
    """
    return query_all(sql)


def create_handover(
    ma_phan_cong: int,
    ma_nv_nhan: int,
    tong_thu_he_thong: int,
    tien_mat_thuc_te: int,
    ghi_chu: str | None,
) -> int:
    sql = """
        INSERT INTO BANGIAO_CA (MaPhanCong, MaNhanVienNhan, TongThuHeThong, TienMatThucTe, GhiChu)
        VALUES (?, ?, ?, ?, ?)
    """
    return execute_insert_identity(
        sql,
        (ma_phan_cong, ma_nv_nhan, tong_thu_he_thong, tien_mat_thuc_te, ghi_chu or None),
    )
