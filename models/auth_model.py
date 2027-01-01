"""Model xác thực, quản lý nhân sự, chức vụ, ca làm việc và bàn giao ca."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from utils.db import AppDBError, db_cursor, execute_insert_identity, execute_write, query_all, query_one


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


# --- Ca làm việc, Thời khóa biểu tuần, Xin nghỉ/Thay ca & Bàn giao ca tự động ---


WEEKDAY_VI = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def get_week_bounds(week_start_str: str | None = None) -> dict[str, Any]:
    """Trả về khung tuần Thứ 2 – Chủ nhật theo ngày chọn (mặc định tuần hiện tại)."""
    ref = date.today()
    if week_start_str:
        try:
            ref = date.fromisoformat(week_start_str.strip())
        except ValueError:
            ref = date.today()
    monday = ref - timedelta(days=ref.weekday())
    sunday = monday + timedelta(days=6)
    today = date.today()
    days = []
    for i in range(7):
        d = monday + timedelta(days=i)
        days.append(
            {
                "date": d,
                "iso": d.isoformat(),
                "label_short": d.strftime("%d/%m"),
                "weekday_vi": WEEKDAY_VI[i],
                "is_today": d == today,
            }
        )
    return {
        "monday": monday,
        "sunday": sunday,
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "prev_week": (monday - timedelta(days=7)).isoformat(),
        "next_week": (monday + timedelta(days=7)).isoformat(),
        "this_week": (today - timedelta(days=today.weekday())).isoformat(),
        "days": days,
    }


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
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               pc.MaNhanVienThayThe, pc.GhiChu,
               nv.MaNhanVien, nv.HoTen, cv.TenChucVu,
               nvt.HoTen AS TenNguoiThayThe,
               ca.MaCa, ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               bg.MaBanGiao
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv   ON cv.MaChucVu = nv.MaChucVu
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        LEFT JOIN NHANVIEN nvt ON nvt.MaNhanVien = pc.MaNhanVienThayThe
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE (? IS NULL OR pc.NgayLam = ?)
        ORDER BY pc.NgayLam DESC, ca.GioBatDau, pc.LaTruongCa DESC, nv.HoTen
    """
    return query_all(sql, (ngay_lam, ngay_lam))


def assign_shift(
    ma_nv: int,
    ma_ca: int,
    ngay_lam: str,
    la_truong_ca: bool,
    trang_thai_ca: str = "Đi làm",
    ghi_chu: str | None = None,
) -> int:
    from models.payroll_model import detect_holiday

    he_so = 1.0
    loai_cong = "Ca thường"
    try:
        is_holiday, _holiday_name = detect_holiday(date.fromisoformat(str(ngay_lam)[:10]))
        if is_holiday:
            he_so = 3.0
            loai_cong = "Ngày lễ / Tết (x3)"
    except ValueError:
        pass

    return execute_insert_identity(
        """
        INSERT INTO PHANCONG_CA (MaNhanVien, MaCa, NgayLam, LaTruongCa, TrangThaiCa, HeSoLuong, LoaiCong, GhiChu)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ma_nv, ma_ca, ngay_lam, 1 if la_truong_ca else 0, trang_thai_ca, he_so, loai_cong, (ghi_chu or "").strip() or None),
    )


def generate_weekly_schedule(week_start_str: str | None = None) -> int:
    """Tự động xếp thời khóa biểu ca làm cả tuần (Thứ 2 – CN) luân phiên đều nhân sự đúng quy trình các chức vụ."""
    week = get_week_bounds(week_start_str)
    shifts = list_shifts()
    if not shifts:
        raise AppDBError("Chưa có danh mục ca làm việc trong CA_LAMVIEC.")

    active_emps = query_all(
        """
        SELECT nv.MaNhanVien, nv.HoTen, cv.TenChucVu
        FROM NHANVIEN nv
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE nv.TrangThai = N'Đang làm việc'
          AND cv.TenChucVu <> N'Bảo vệ'
        ORDER BY cv.MaChucVu, nv.MaNhanVien
        """
    )
    by_role: dict[str, list[dict[str, Any]]] = {}
    for emp in active_emps:
        by_role.setdefault(emp["TenChucVu"], []).append(emp)

    # Định mức tối thiểu mỗi ca để vận hành trơn tru không gián đoạn:
    # 1 Thu ngân (Trưởng ca), 1 Phục vụ, 1 Bếp, 1 Giao hàng, 1 Quản lý (luân phiên), 1 Kho (luân phiên)
    role_plan = [
        ("Thu ngân", True),
        ("Quản lý", False),
        ("Phục vụ", False),
        ("Nhân viên bếp", False),
        ("Nhân viên kho", False),
        ("Nhân viên giao hàng", False),
    ]

    from models.payroll_model import detect_holiday

    inserted = 0
    num_shifts = len(shifts)
    with db_cursor(commit=True) as cur:
        for day_idx, day in enumerate(week["days"]):
            ngay_iso = day["iso"]
            is_holiday, _holiday_name = detect_holiday(day["date"])
            he_so = 3.0 if is_holiday else 1.0
            loai_cong = "Ngày lễ / Tết (x3)" if is_holiday else "Ca thường"
            for shift_idx, ca in enumerate(shifts):
                ma_ca = int(ca["MaCa"])
                slot_seq = day_idx * num_shifts + shift_idx
                for role_name, is_leader in role_plan:
                    pool = by_role.get(role_name) or []
                    if not pool:
                        continue
                    chosen = pool[slot_seq % len(pool)]
                    ma_nv = int(chosen["MaNhanVien"])
                    cur.execute(
                        "SELECT 1 FROM PHANCONG_CA WHERE MaNhanVien = ? AND MaCa = ? AND NgayLam = ?",
                        (ma_nv, ma_ca, ngay_iso),
                    )
                    if cur.fetchone():
                        continue
                    cur.execute(
                        """
                        INSERT INTO PHANCONG_CA (MaNhanVien, MaCa, NgayLam, LaTruongCa, TrangThaiCa, HeSoLuong, LoaiCong)
                        VALUES (?, ?, ?, ?, N'Đi làm', ?, ?)
                        """,
                        (ma_nv, ma_ca, ngay_iso, 1 if is_leader else 0, he_so, loai_cong),
                    )
                    inserted += 1
    return inserted


def get_weekly_timetable(week_start_str: str | None = None) -> dict[str, Any]:
    """Lấy ma trận Thời khóa biểu tuần (Ca × Thứ 2..CN), bảng tổng hợp công và danh sách xin nghỉ/thay ca."""
    week = get_week_bounds(week_start_str)
    shifts = list_shifts()
    rows = query_all(
        """
        SELECT pc.MaPhanCong, pc.NgayLam, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               ISNULL(pc.HeSoLuong, 1.0) AS HeSoLuong,
               ISNULL(pc.LoaiCong, N'Ca thường') AS LoaiCong,
               pc.MaNhanVienThayThe, pc.GhiChu,
               nv.MaNhanVien, nv.HoTen, cv.TenChucVu, cv.MaChucVu,
               nvt.HoTen AS TenNguoiThayThe,
               ca.MaCa, ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               bg.MaBanGiao
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv   ON cv.MaChucVu = nv.MaChucVu
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        LEFT JOIN NHANVIEN nvt ON nvt.MaNhanVien = pc.MaNhanVienThayThe
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE pc.NgayLam BETWEEN ? AND ?
        ORDER BY pc.NgayLam ASC, ca.GioBatDau ASC,
                 CASE ISNULL(pc.TrangThaiCa, N'Đi làm') WHEN N'Xin nghỉ' THEN 2 ELSE 0 END,
                 pc.LaTruongCa DESC, cv.MaChucVu ASC, nv.HoTen ASC
        """,
        (week["week_start"], week["week_end"]),
    )

    grid: dict[int, dict[str, list[dict[str, Any]]]] = {
        int(c["MaCa"]): {d["iso"]: [] for d in week["days"]} for c in shifts
    }
    staff_map: dict[int, dict[str, Any]] = {}
    leave_records: list[dict[str, Any]] = []

    for r in rows:
        ngay_val = r["NgayLam"]
        ngay_iso = ngay_val.isoformat() if isinstance(ngay_val, date) else str(ngay_val)[:10]
        ma_ca = int(r["MaCa"])
        if ma_ca in grid and ngay_iso in grid[ma_ca]:
            grid[ma_ca][ngay_iso].append(r)

        emp_id = int(r["MaNhanVien"])
        st = staff_map.setdefault(
            emp_id,
            {
                "MaNhanVien": emp_id,
                "HoTen": r["HoTen"],
                "TenChucVu": r["TenChucVu"],
                "MaChucVu": int(r["MaChucVu"]),
                "DiLam": 0,
                "TrucThay": 0,
                "XinNghi": 0,
                "ThucTe": 0,
            },
        )
        tt = r["TrangThaiCa"]
        if tt == "Xin nghỉ":
            st["XinNghi"] += 1
            leave_records.append(r)
        elif tt == "Trực thay":
            st["TrucThay"] += 1
            st["ThucTe"] += 1
        else:
            st["DiLam"] += 1
            st["ThucTe"] += 1

    staff_summary = sorted(staff_map.values(), key=lambda x: (x["MaChucVu"], x["HoTen"]))
    return {
        "week": week,
        "shifts": shifts,
        "grid": grid,
        "rows": rows,
        "staff_summary": staff_summary,
        "leave_records": leave_records,
    }


def mark_leave_and_substitute(
    ma_phan_cong: int,
    ly_do_nghi: str,
    ma_nv_thay_the: int | None = None,
) -> dict[str, Any]:
    """Quản lý đánh dấu nhân viên xin nghỉ và xếp người trực thay trong cùng 1 transaction (không gián đoạn ca)."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT pc.MaPhanCong, pc.MaNhanVien, pc.MaCa, pc.NgayLam, pc.LaTruongCa,
                   nv.HoTen, cv.TenChucVu, bg.MaBanGiao
            FROM PHANCONG_CA pc
            JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
            JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
            LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
            WHERE pc.MaPhanCong = ?
            """,
            (int(ma_phan_cong),),
        )
        orig = cur.fetchone()
        if not orig:
            raise AppDBError(f"Không tìm thấy lịch phân công #{ma_phan_cong}.")
        if orig[7] is not None:
            raise AppDBError("Ca làm này đã lập biên bản bàn giao nên không thể chuyển sang Xin nghỉ.")

        orig_nv = int(orig[1])
        ma_ca = int(orig[2])
        ngay_lam = orig[3]
        la_truong_ca = int(orig[4])
        orig_name = orig[5]
        reason_clean = (ly_do_nghi or "").strip() or "Xin nghỉ phép"

        if ma_nv_thay_the and int(ma_nv_thay_the) == orig_nv:
            raise AppDBError("Nhân viên trực thay phải khác với nhân viên xin nghỉ.")

        cur.execute(
            """
            UPDATE PHANCONG_CA
            SET TrangThaiCa = N'Xin nghỉ',
                MaNhanVienThayThe = ?,
                GhiChu = ?
            WHERE MaPhanCong = ?
            """,
            (int(ma_nv_thay_the) if ma_nv_thay_the else None, reason_clean[:255], int(ma_phan_cong)),
        )

        sub_name = None
        if ma_nv_thay_the:
            cur.execute("SELECT HoTen FROM NHANVIEN WHERE MaNhanVien = ? AND TrangThai = N'Đang làm việc'", (int(ma_nv_thay_the),))
            sub_row = cur.fetchone()
            if not sub_row:
                raise AppDBError("Nhân viên trực thay không tồn tại hoặc đã nghỉ việc.")
            sub_name = sub_row[0]
            sub_note = f"Trực thay {orig_name} ({reason_clean})"[:255]

            cur.execute(
                "SELECT MaPhanCong FROM PHANCONG_CA WHERE MaNhanVien = ? AND MaCa = ? AND NgayLam = ?",
                (int(ma_nv_thay_the), ma_ca, ngay_lam),
            )
            existing_sub = cur.fetchone()
            if existing_sub:
                cur.execute(
                    """
                    UPDATE PHANCONG_CA
                    SET TrangThaiCa = N'Trực thay',
                        LaTruongCa = CASE WHEN ? = 1 THEN 1 ELSE LaTruongCa END,
                        GhiChu = ?
                    WHERE MaPhanCong = ?
                    """,
                    (la_truong_ca, sub_note, int(existing_sub[0])),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO PHANCONG_CA (MaNhanVien, MaCa, NgayLam, LaTruongCa, TrangThaiCa, GhiChu)
                    VALUES (?, ?, ?, ?, N'Trực thay', ?)
                    """,
                    (int(ma_nv_thay_the), ma_ca, ngay_lam, la_truong_ca, sub_note),
                )
        return {"orig_name": orig_name, "sub_name": sub_name}


def restore_shift_assignment(ma_phan_cong: int, ghi_chu: str | None = None) -> None:
    """Khôi phục lịch phân công về trạng thái Đi làm."""
    execute_write(
        """
        UPDATE PHANCONG_CA
        SET TrangThaiCa = N'Đi làm',
            MaNhanVienThayThe = NULL,
            GhiChu = ?
        WHERE MaPhanCong = ?
        """,
        ((ghi_chu or "").strip() or None, int(ma_phan_cong)),
    )


def delete_shift_assignment(ma_phan_cong: int) -> None:
    row = query_one("SELECT 1 AS Used FROM BANGIAO_CA WHERE MaPhanCong = ? OR MaPhanCongKeTiep = ?", (int(ma_phan_cong), int(ma_phan_cong)))
    if row:
        raise AppDBError("Không thể xóa lịch ca đã có biên bản bàn giao liên kết.")
    execute_write("DELETE FROM PHANCONG_CA WHERE MaPhanCong = ?", (int(ma_phan_cong),))


def _to_time_str(val: Any) -> str:
    if isinstance(val, time):
        return val.strftime("%H:%M:%S")
    if isinstance(val, datetime):
        return val.strftime("%H:%M:%S")
    s = str(val or "08:00:00").strip()
    return s if len(s) == 8 else (s + ":00" if len(s) == 5 else "08:00:00")


def estimate_shift_revenue(ngay_lam: Any, gio_bat_dau: Any, gio_ket_thuc: Any) -> dict[str, int]:
    """Tự động tính tổng thu hệ thống & tiền mặt thu trong khung giờ ca làm việc."""
    ngay_iso = ngay_lam.isoformat() if isinstance(ngay_lam, date) else str(ngay_lam)[:10]
    start_dt = f"{ngay_iso} {_to_time_str(gio_bat_dau)}"
    end_dt = f"{ngay_iso} {_to_time_str(gio_ket_thuc)}"
    row = query_one(
        """
        SELECT COUNT(DISTINCT hd.MaHoaDon) AS SoHoaDon,
               ISNULL(SUM(CASE WHEN tt.TrangThai = N'Thành công' THEN tt.SoTien ELSE 0 END), 0) AS TongThu,
               ISNULL(SUM(CASE WHEN tt.TrangThai = N'Thành công' AND tt.PhuongThuc = N'Tiền mặt' THEN tt.SoTien ELSE 0 END), 0) AS ThuTienMat,
               ISNULL(SUM(CASE WHEN tt.TrangThai = N'Thành công' AND tt.PhuongThuc <> N'Tiền mặt' THEN tt.SoTien ELSE 0 END), 0) AS ThuKhongTienMat
        FROM HOADON hd
        JOIN THANHTOAN tt ON tt.MaHoaDon = hd.MaHoaDon
        WHERE hd.NgayLap >= ? AND hd.NgayLap <= ?
        """,
        (start_dt, end_dt),
    )
    if not row:
        return {"SoHoaDon": 0, "TongThuHeThong": 0, "ThuTienMat": 0, "ThuKhongTienMat": 0}
    return {
        "SoHoaDon": int(row["SoHoaDon"] or 0),
        "TongThuHeThong": int(row["TongThu"] or 0),
        "ThuTienMat": int(row["ThuTienMat"] or 0),
        "ThuKhongTienMat": int(row["ThuKhongTienMat"] or 0),
    }


def find_next_shift_slot(ngay_lam: Any, ma_ca: int, shifts: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Tìm ca kế tiếp theo quy trình (hết Ca sáng -> Ca chiều; hết ca cuối ngày -> Ca đầu ngày hôm sau) và người nhận ca."""
    if not shifts:
        return None
    ngay_d = ngay_lam if isinstance(ngay_lam, date) else date.fromisoformat(str(ngay_lam)[:10])
    idx = next((i for i, s in enumerate(shifts) if int(s["MaCa"]) == int(ma_ca)), -1)
    if idx < 0:
        return None
    if idx + 1 < len(shifts):
        next_ca = shifts[idx + 1]
        next_date = ngay_d
    else:
        next_ca = shifts[0]
        next_date = ngay_d + timedelta(days=1)

    next_team = query_all(
        """
        SELECT pc.MaPhanCong, pc.MaNhanVien, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               nv.HoTen, cv.TenChucVu
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE pc.NgayLam = ? AND pc.MaCa = ?
          AND ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ'
        ORDER BY pc.LaTruongCa DESC,
                 CASE cv.TenChucVu WHEN N'Thu ngân' THEN 0 WHEN N'Quản lý' THEN 1 ELSE 2 END,
                 nv.MaNhanVien ASC
        """,
        (next_date.isoformat(), int(next_ca["MaCa"])),
    )
    receiver = next_team[0] if next_team else None
    return {
        "NgayLam": next_date,
        "NgayIso": next_date.isoformat(),
        "MaCa": int(next_ca["MaCa"]),
        "TenCa": next_ca["TenCa"],
        "GioBatDau": next_ca["GioBatDau"],
        "GioKetThuc": next_ca["GioKetThuc"],
        "Receiver": receiver,
        "Team": next_team,
    }


def get_live_shift_overview() -> dict[str, Any]:
    """Xác định ca làm đang hoạt động hiện tại và ca kế tiếp sẽ tự động nhận lịch."""
    shifts = list_shifts()
    if not shifts:
        return {"current_shift": None, "current_team": [], "next_slot": None, "today": date.today()}

    now_t = datetime.now().time()
    today = date.today()
    current_ca = shifts[-1]
    for s in shifts:
        g_bd = s["GioBatDau"] if isinstance(s["GioBatDau"], time) else time.fromisoformat(_to_time_str(s["GioBatDau"]))
        g_kt = s["GioKetThuc"] if isinstance(s["GioKetThuc"], time) else time.fromisoformat(_to_time_str(s["GioKetThuc"]))
        if g_bd <= now_t <= g_kt:
            current_ca = s
            break
    else:
        first_bd = shifts[0]["GioBatDau"] if isinstance(shifts[0]["GioBatDau"], time) else time.fromisoformat(_to_time_str(shifts[0]["GioBatDau"]))
        if now_t < first_bd:
            current_ca = shifts[0]

    current_team = query_all(
        """
        SELECT pc.MaPhanCong, pc.MaNhanVien, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa, pc.GhiChu,
               nv.HoTen, cv.TenChucVu, bg.MaBanGiao
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE pc.NgayLam = ? AND pc.MaCa = ?
        ORDER BY CASE ISNULL(pc.TrangThaiCa, N'Đi làm') WHEN N'Xin nghỉ' THEN 2 ELSE 0 END,
                 pc.LaTruongCa DESC, cv.MaChucVu ASC
        """,
        (today.isoformat(), int(current_ca["MaCa"])),
    )
    next_slot = find_next_shift_slot(today, int(current_ca["MaCa"]), shifts)
    current_rev = estimate_shift_revenue(today, current_ca["GioBatDau"], current_ca["GioKetThuc"])
    return {
        "today": today,
        "current_shift": current_ca,
        "current_team": current_team,
        "current_rev": current_rev,
        "next_slot": next_slot,
    }


def list_handovers() -> list[dict[str, Any]]:
    sql = """
        SELECT bg.MaBanGiao, bg.MaPhanCong, bg.ThoiGianBanGiao,
               ISNULL(bg.TienDauCa, 1000000) AS TienDauCa,
               bg.TongThuHeThong, bg.TienMatThucTe,
               (bg.TienMatThucTe - bg.TongThuHeThong) AS ChenhLech,
               bg.MaPhanCongKeTiep, bg.GhiChu,
               pc.NgayLam, ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               nvg.HoTen AS NguoiGiao, cvg.TenChucVu AS ChucVuGiao,
               nvn.HoTen AS NguoiNhan, cvn.TenChucVu AS ChucVuNhan,
               pck.NgayLam AS NgayKeTiep, cak.TenCa AS TenCaKeTiep
        FROM BANGIAO_CA bg
        JOIN PHANCONG_CA pc ON pc.MaPhanCong = bg.MaPhanCong
        JOIN CA_LAMVIEC ca  ON ca.MaCa = pc.MaCa
        JOIN NHANVIEN nvg   ON nvg.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cvg     ON cvg.MaChucVu = nvg.MaChucVu
        JOIN NHANVIEN nvn   ON nvn.MaNhanVien = bg.MaNhanVienNhan
        JOIN CHUCVU cvn     ON cvn.MaChucVu = nvn.MaChucVu
        LEFT JOIN PHANCONG_CA pck ON pck.MaPhanCong = bg.MaPhanCongKeTiep
        LEFT JOIN CA_LAMVIEC cak  ON cak.MaCa = pck.MaCa
        ORDER BY bg.ThoiGianBanGiao DESC, bg.MaBanGiao DESC
    """
    return query_all(sql)


def list_unhanded_assignments() -> list[dict[str, Any]]:
    shifts = list_shifts()
    rows = query_all(
        """
        SELECT TOP 40 pc.MaPhanCong, pc.NgayLam, pc.MaCa, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               nv.MaNhanVien, nv.HoTen, cv.TenChucVu
        FROM PHANCONG_CA pc
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        JOIN NHANVIEN nv   ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv     ON cv.MaChucVu = nv.MaChucVu
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE bg.MaBanGiao IS NULL
          AND ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ'
          AND (pc.LaTruongCa = 1 OR cv.TenChucVu IN (N'Thu ngân', N'Quản lý'))
        ORDER BY ABS(DATEDIFF(DAY, pc.NgayLam, CAST(GETDATE() AS DATE))) ASC,
                 pc.NgayLam DESC, ca.GioBatDau ASC, pc.LaTruongCa DESC
        """
    )
    for r in rows:
        next_slot = find_next_shift_slot(r["NgayLam"], int(r["MaCa"]), shifts)
        rev = estimate_shift_revenue(r["NgayLam"], r["GioBatDau"], r["GioKetThuc"])
        r["NextSlot"] = next_slot
        r["AutoRev"] = rev
    return rows


def create_handover(
    ma_phan_cong: int,
    ma_nv_nhan: int,
    tong_thu_he_thong: int,
    tien_mat_thuc_te: int,
    ghi_chu: str | None,
    tien_dau_ca: int = 1000000,
    ma_pc_ke_tiep: int | None = None,
) -> int:
    sql = """
        INSERT INTO BANGIAO_CA
            (MaPhanCong, MaNhanVienNhan, TienDauCa, TongThuHeThong, TienMatThucTe, MaPhanCongKeTiep, GhiChu)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    return execute_insert_identity(
        sql,
        (
            ma_phan_cong,
            ma_nv_nhan,
            int(tien_dau_ca),
            int(tong_thu_he_thong),
            int(tien_mat_thuc_te),
            int(ma_pc_ke_tiep) if ma_pc_ke_tiep else None,
            (ghi_chu or "").strip() or None,
        ),
    )


def get_employee_weekly_schedule(ma_nv: int, week_start_str: str | None = None) -> dict[str, Any]:
    """Lấy thời khóa biểu ca làm cá nhân trong tuần và các ca sắp tới của 1 nhân viên (áp dụng mọi chức vụ)."""
    week = get_week_bounds(week_start_str)
    my_rows = query_all(
        """
        SELECT pc.MaPhanCong, pc.NgayLam, pc.MaCa, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               pc.MaNhanVienThayThe, pc.GhiChu,
               nvt.HoTen AS TenNguoiThayThe,
               ca.TenCa, ca.GioBatDau, ca.GioKetThuc,
               bg.MaBanGiao
        FROM PHANCONG_CA pc
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        LEFT JOIN NHANVIEN nvt ON nvt.MaNhanVien = pc.MaNhanVienThayThe
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE pc.MaNhanVien = ?
          AND pc.NgayLam BETWEEN ? AND ?
        ORDER BY pc.NgayLam ASC, ca.GioBatDau ASC
        """,
        (int(ma_nv), week["week_start"], week["week_end"]),
    )

    # Lấy đồng đội làm cùng ca trong tuần đó để nhân viên biết mình phối hợp với ai
    all_week_team = query_all(
        """
        SELECT pc.NgayLam, pc.MaCa, pc.MaNhanVien, pc.LaTruongCa,
               nv.HoTen, cv.TenChucVu
        FROM PHANCONG_CA pc
        JOIN NHANVIEN nv ON nv.MaNhanVien = pc.MaNhanVien
        JOIN CHUCVU cv ON cv.MaChucVu = nv.MaChucVu
        WHERE pc.NgayLam BETWEEN ? AND ?
          AND ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ'
        ORDER BY pc.LaTruongCa DESC, cv.MaChucVu ASC, nv.HoTen ASC
        """,
        (week["week_start"], week["week_end"]),
    )
    team_by_slot: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for tm in all_week_team:
        d_val = tm["NgayLam"]
        d_iso = d_val.isoformat() if isinstance(d_val, date) else str(d_val)[:10]
        team_by_slot.setdefault((d_iso, int(tm["MaCa"])), []).append(tm)

    by_day: dict[str, list[dict[str, Any]]] = {d["iso"]: [] for d in week["days"]}
    stats = {"DiLam": 0, "TrucThay": 0, "XinNghi": 0, "ThucTe": 0}
    today = date.today()

    for r in my_rows:
        d_val = r["NgayLam"]
        d_date = d_val if isinstance(d_val, date) else date.fromisoformat(str(d_val)[:10])
        d_iso = d_date.isoformat()
        r["NgayIso"] = d_iso
        r["CanRequestLeave"] = (
            d_date >= today and r.get("MaBanGiao") is None and r.get("TrangThaiCa") != "Xin nghỉ"
        )
        r["Teammates"] = [
            tm for tm in team_by_slot.get((d_iso, int(r["MaCa"])), []) if int(tm["MaNhanVien"]) != int(ma_nv)
        ]
        if d_iso in by_day:
            by_day[d_iso].append(r)

        tt = r["TrangThaiCa"]
        if tt == "Xin nghỉ":
            stats["XinNghi"] += 1
        elif tt == "Trực thay":
            stats["TrucThay"] += 1
            stats["ThucTe"] += 1
        else:
            stats["DiLam"] += 1
            stats["ThucTe"] += 1

    upcoming = query_all(
        """
        SELECT TOP 5 pc.MaPhanCong, pc.NgayLam, pc.MaCa, pc.LaTruongCa,
               ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa, pc.GhiChu,
               ca.TenCa, ca.GioBatDau, ca.GioKetThuc
        FROM PHANCONG_CA pc
        JOIN CA_LAMVIEC ca ON ca.MaCa = pc.MaCa
        WHERE pc.MaNhanVien = ?
          AND pc.NgayLam >= CAST(GETDATE() AS DATE)
          AND ISNULL(pc.TrangThaiCa, N'Đi làm') <> N'Xin nghỉ'
        ORDER BY pc.NgayLam ASC, ca.GioBatDau ASC
        """,
        (int(ma_nv),),
    )

    return {
        "week": week,
        "by_day": by_day,
        "rows": my_rows,
        "stats": stats,
        "upcoming": upcoming,
    }


def employee_request_shift_leave(ma_phan_cong: int, ma_nv: int, ly_do: str) -> None:
    """Cho phép chính nhân viên gửi báo xin nghỉ ca sắp tới để Quản lý nhận thông báo và xếp người trực thay."""
    row = query_one(
        """
        SELECT pc.MaPhanCong, pc.MaNhanVien, pc.NgayLam, ISNULL(pc.TrangThaiCa, N'Đi làm') AS TrangThaiCa,
               bg.MaBanGiao
        FROM PHANCONG_CA pc
        LEFT JOIN BANGIAO_CA bg ON bg.MaPhanCong = pc.MaPhanCong
        WHERE pc.MaPhanCong = ?
        """,
        (int(ma_phan_cong),),
    )
    if not row:
        raise AppDBError("Không tìm thấy lịch ca làm này.")
    if int(row["MaNhanVien"]) != int(ma_nv):
        raise AppDBError("Bạn chỉ có thể gửi xin nghỉ cho ca làm của chính mình.")
    if row.get("MaBanGiao") is not None:
        raise AppDBError("Ca làm này đã bàn giao, không thể xin nghỉ.")
    ngay_d = row["NgayLam"] if isinstance(row["NgayLam"], date) else date.fromisoformat(str(row["NgayLam"])[:10])
    if ngay_d < date.today():
        raise AppDBError("Chỉ có thể gửi xin nghỉ cho ca làm từ hôm nay trở về sau.")
    reason = (ly_do or "").strip() or "Nhân viên báo xin nghỉ"
    execute_write(
        """
        UPDATE PHANCONG_CA
        SET TrangThaiCa = N'Xin nghỉ',
            GhiChu = ?
        WHERE MaPhanCong = ? AND MaNhanVien = ?
        """,
        (reason[:255], int(ma_phan_cong), int(ma_nv)),
    )
