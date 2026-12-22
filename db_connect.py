"""Mô-đun kết nối tới cơ sở dữ liệu JollibeeDB trên Microsoft SQL Server.

Thông tin đăng nhập (DB_HOST, DB_NAME, DB_USER, DB_PASS) được nạp từ tệp .env
nhằm tránh ghi cứng mật khẩu trong mã nguồn.
"""

from __future__ import annotations

import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

# Nạp biến môi trường từ tệp .env nằm cùng thư mục dự án (ưu tiên giá trị trong .env)
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

PREFERRED_DRIVERS = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "SQL Server",
)


def _resolve_odbc_driver() -> str:
    """Lấy ODBC Driver từ .env hoặc tự động chọn driver SQL Server khả dụng."""
    configured = os.getenv("DB_DRIVER", "").strip()
    installed = pyodbc.drivers()

    if configured:
        if configured in installed:
            return configured
        raise RuntimeError(
            f"Không tìm thấy ODBC Driver '{configured}'. "
            f"Các driver hiện có: {', '.join(installed) or 'không có'}."
        )

    for driver in PREFERRED_DRIVERS:
        if driver in installed:
            return driver

    raise RuntimeError(
        "Không tìm thấy ODBC Driver cho SQL Server. "
        "Vui lòng cài đặt 'ODBC Driver 17/18 for SQL Server'."
    )


def _build_connection_string() -> str:
    """Xây dựng chuỗi kết nối SQL Server từ các biến môi trường trong .env.

    Hỗ trợ cả Windows Authentication (DB_TRUSTED_CONNECTION=yes),
    SQL Server Authentication (DB_USER/DB_PASS) và tùy chọn cổng DB_PORT (Cloud SQL).
    """
    host = os.getenv("DB_HOST", "").strip()
    port = os.getenv("DB_PORT", "").strip()
    database = os.getenv("DB_NAME", "JollibeeDB").strip()
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASS", "")
    trust_cert = os.getenv("DB_TRUST_CERT", "yes").strip().lower()
    trusted_conn = os.getenv("DB_TRUSTED_CONNECTION", "no").strip().lower() in ("yes", "true", "1")

    required: list[tuple[str, str]] = [("DB_HOST", host), ("DB_NAME", database)]
    if not trusted_conn:
        required.extend([("DB_USER", user), ("DB_PASS", password)])

    missing = [name for name, value in required if not value]
    if missing:
        raise ValueError(
            "Thiếu biến môi trường bắt buộc trong tệp .env: "
            + ", ".join(missing)
        )

    server = f"{host},{port}" if port and "," not in host and "\\" not in host else host
    driver = _resolve_odbc_driver()
    trust_flag = "yes" if trust_cert in ("yes", "true", "1") else "no"
    auth_part = "Trusted_Connection=yes;" if trusted_conn else f"UID={user};PWD={password};"

    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"{auth_part}"
        f"Encrypt=yes;"
        f"TrustServerCertificate={trust_flag};"
    )


def get_connection(timeout: int = 10) -> pyodbc.Connection:
    """Tạo và trả về kết nối pyodbc tới cơ sở dữ liệu JollibeeDB."""
    conn_str = _build_connection_string()
    return pyodbc.connect(conn_str, timeout=timeout)


def test_connection() -> None:
    """Kiểm tra kết nối tới JollibeeDB và in thông tin cơ bản (không lộ mật khẩu)."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT DB_NAME() AS CurrentDB, COUNT(*) AS TableCount FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = ?;", ("BASE TABLE",))
            row = cursor.fetchone()
            print(f"Kết nối thành công tới CSDL: {row.CurrentDB} ({row.TableCount} bảng).")


if __name__ == "__main__":
    try:
        test_connection()
    except (ValueError, RuntimeError) as exc:
        print(f"Lỗi cấu hình: {exc}")
    except pyodbc.Error as exc:
        print(f"Lỗi kết nối SQL Server: {exc}")
