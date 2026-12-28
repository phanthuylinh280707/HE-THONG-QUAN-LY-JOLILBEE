"""Chạy migration nâng cấp PHANCONG_CA, BANGIAO_CA và bổ sung nhân sự thay ca trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_weekly_shifts_and_staff.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT COUNT(*) FROM dbo.NHANVIEN WHERE TrangThai = N'Đang làm việc'")
            n_active = cur.fetchone()[0]
            cur.execute("SELECT MaCa, TenCa, CONVERT(VARCHAR(5), GioBatDau, 108), CONVERT(VARCHAR(5), GioKetThuc, 108) FROM dbo.CA_LAMVIEC ORDER BY GioBatDau")
            shifts = cur.fetchall()
            print(f"Tong nhan vien dang lam viec: {n_active}")
            print("Danh sach ca lam:", [(s[0], s[1], s[2], s[3]) for s in shifts])
    print("Hoan tat migration lich ca & nhan su thanh cong.")


if __name__ == "__main__":
    main()
