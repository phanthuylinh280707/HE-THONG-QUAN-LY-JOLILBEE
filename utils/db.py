"""Lớp tiện ích truy vấn SQL Server tham số hóa qua db_connect.py (pyodbc).

Mọi truy vấn đều sử dụng placeholder '?' để phòng chống SQL Injection,
đồng thời chuẩn hóa thông báo lỗi nghiệp vụ từ SQL Server (mã 50001–50051,
ràng buộc UNIQUE, CHECK, FOREIGN KEY) mà không để lộ thông tin nhạy cảm.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Iterator

import pyodbc

from db_connect import get_connection


class AppDBError(Exception):
    """Lỗi nghiệp vụ hoặc ràng buộc dữ liệu đã được chuẩn hóa để hiển thị cho người dùng."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


# Bảng ánh xạ mã lỗi tùy chỉnh (THROW 500xx) trong Jollibee_CSDL.sql
CUSTOM_SQL_ERRORS: dict[int, str] = {
    50001: "Đơn hàng phải có ít nhất một món.",
    50002: "Mỗi dòng chi tiết phải chọn đúng một sản phẩm hoặc một combo.",
    50010: "Không tìm thấy đơn hàng.",
    50011: "Đơn hàng đã hoàn tất hoặc đã hủy, không thể hủy.",
    50012: "Hủy đơn sau khi đã vào bếp bắt buộc phải có Quản lý phê duyệt.",
    50013: "Chuyển trạng thái không hợp lệ (phải đi tuần tự từng bước).",
    50020: "Đơn hàng không tồn tại hoặc đã bị hủy.",
    50021: "Đơn hàng này đã được lập hóa đơn, không thể lập trùng.",
    50022: "Khuyến mãi không hợp lệ, đã hết hạn hoặc hóa đơn chưa đủ giá trị tối thiểu.",
    50030: "Từ ngày phải nhỏ hơn hoặc bằng đến ngày.",
    50040: "Không thể thêm món hoặc combo đã ngừng bán vào đơn hàng.",
    50041: "Không được thay đổi đơn giá bán của dòng chi tiết đơn hàng đã lập.",
    50050: "Lô nguyên liệu thuộc phiếu nhập chưa được duyệt nên không thể xuất kho.",
    50051: "Số lượng xuất vượt quá số lượng tồn còn lại của lô nguyên liệu.",
    50052: "Kho không đủ tồn khả dụng còn hạn để xuất đủ theo định mức FEFO.",
    50053: "Thông tin xuất kho theo định mức không hợp lệ (chọn 1 đơn hàng hoặc 1 sản phẩm với số lượng > 0).",
    50054: "Chưa khai báo công thức định mức nguyên liệu cho sản phẩm/đơn hàng này.",
}


def translate_sql_error(exc: Exception) -> AppDBError:
    """Chuyển đổi lỗi pyodbc thành thông báo tiếng Việt thân thiện, không lộ SQL nội bộ."""
    raw = str(exc)

    # Kiểm tra mã lỗi tùy chỉnh 50001..50099 của SQL Server
    match = re.search(r"\((500\d\d)\)", raw)
    if match:
        code = int(match.group(1))
        if code in CUSTOM_SQL_ERRORS:
            return AppDBError(CUSTOM_SQL_ERRORS[code], code=code)

    # Kiểm tra các ràng buộc chuẩn của SQL Server
    if "(2627)" in raw or "(2601)" in raw or "UNIQUE" in raw.upper():
        if "SoDienThoai" in raw:
            return AppDBError("Số điện thoại này đã tồn tại trong hệ thống.", code=2627)
        if "TenDangNhap" in raw:
            return AppDBError("Tên đăng nhập này đã được sử dụng.", code=2627)
        if "SoCCCD" in raw:
            return AppDBError("Số CCCD này đã tồn tại trong hệ thống.", code=2627)
        if "PHANCONG_CA" in raw:
            return AppDBError("Nhân viên đã được phân công vào ca và ngày này.", code=2627)
        if "HOADON" in raw:
            return AppDBError("Đơn hàng này đã có hóa đơn.", code=2627)
        return AppDBError("Dữ liệu bị trùng lặp với bản ghi đã tồn tại (vi phạm ràng buộc UNIQUE).", code=2627)

    if "(547)" in raw or "CHECK constraint" in raw or "FOREIGN KEY" in raw or "REFERENCE constraint" in raw:
        if "CK_DONHANG_NghiepVu1" in raw:
            return AppDBError("Đơn ăn tại quán bắt buộc phải nhập số bàn.", code=547)
        if "CK_DONHANG_NghiepVu2" in raw:
            return AppDBError("Đơn mang đi bắt buộc phải có số thứ tự mang đi.", code=547)
        if "CK_CT_DONHANG_SoLuong" in raw:
            return AppDBError("Số lượng món phải lớn hơn 0.", code=547)
        if "CK_KHUYENMAI_NghiepVu1" in raw:
            return AppDBError("Ngày kết thúc khuyến mãi phải lớn hơn hoặc bằng ngày bắt đầu.", code=547)
        if "CK_CT_PHIEUNHAPKHO_NghiepVu1" in raw:
            return AppDBError("Hạn sử dụng phải lớn hơn ngày sản xuất.", code=547)
        if "CK_CA_LAMVIEC_NghiepVu1" in raw:
            return AppDBError("Giờ kết thúc ca phải lớn hơn giờ bắt đầu.", code=547)
        if "CK_CUNG_CAP_NghiepVu1" in raw:
            return AppDBError("Ngày kết thúc hợp đồng phải lớn hơn hoặc bằng ngày bắt đầu.", code=547)
        if "DELETE" in raw.upper() or "REFERENCE constraint" in raw:
            return AppDBError(
                "Không thể xóa dữ liệu đã phát sinh giao dịch lịch sử. Hãy chuyển trạng thái ngừng hoạt động thay vì xóa.",
                code=547,
            )
        return AppDBError("Dữ liệu vi phạm ràng buộc kiểm tra (CHECK) hoặc tham chiếu khóa ngoại (FOREIGN KEY).", code=547)

    if "(229)" in raw or "permission was denied" in raw.lower():
        return AppDBError("Tài khoản cơ sở dữ liệu không đủ quyền thực hiện thao tác này.", code=229)

    if isinstance(exc, (ValueError, RuntimeError)):
        return AppDBError(str(exc))

    return AppDBError("Không thể hoàn tất thao tác dữ liệu. Vui lòng kiểm tra thông tin nhập hoặc kết nối SQL Server.")


def rows_to_dicts(cursor: pyodbc.Cursor, rows: list[Any] | None = None) -> list[dict[str, Any]]:
    """Chuyển kết quả cursor pyodbc sang danh sách dict theo tên cột."""
    if cursor.description is None:
        return []
    columns = [col[0] for col in cursor.description]
    data = rows if rows is not None else cursor.fetchall()
    return [dict(zip(columns, row)) for row in data]


def row_to_dict(cursor: pyodbc.Cursor, row: Any) -> dict[str, Any] | None:
    if row is None or cursor.description is None:
        return None
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


@contextmanager
def db_cursor(commit: bool = False) -> Iterator[pyodbc.Cursor]:
    """Context manager quản lý kết nối & transaction an toàn với rollback tự động khi lỗi."""
    conn: pyodbc.Connection | None = None
    try:
        conn = get_connection()
        conn.autocommit = False
        cursor = conn.cursor()
        yield cursor
        if commit:
            conn.commit()
    except AppDBError:
        if conn is not None:
            conn.rollback()
        raise
    except (pyodbc.Error, ValueError, RuntimeError) as exc:
        if conn is not None:
            try:
                conn.rollback()
            except pyodbc.Error:
                pass
        raise translate_sql_error(exc) from exc
    finally:
        if conn is not None:
            try:
                conn.close()
            except pyodbc.Error:
                pass


def query_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with db_cursor(commit=False) as cur:
        cur.execute(sql, params)
        return rows_to_dicts(cur)


def query_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with db_cursor(commit=False) as cur:
        cur.execute(sql, params)
        return row_to_dict(cur, cur.fetchone())


def execute_write(sql: str, params: tuple[Any, ...] = ()) -> int:
    with db_cursor(commit=True) as cur:
        cur.execute(sql, params)
        return cur.rowcount


def execute_insert_identity(sql: str, params: tuple[Any, ...] = ()) -> int:
    """Thực thi INSERT và trả về khóa tự tăng vừa tạo (SCOPE_IDENTITY)."""
    with db_cursor(commit=True) as cur:
        cur.execute(sql + "; SELECT CAST(SCOPE_IDENTITY() AS INT);", params)
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        return int(row[0]) if row and row[0] is not None else 0
