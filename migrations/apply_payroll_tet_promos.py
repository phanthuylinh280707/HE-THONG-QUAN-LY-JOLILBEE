"""Chạy migration an toàn bổ sung lương ca (x1/x2/x3), mã khuyến mãi rõ ràng & Khuyến mãi Tết 2027."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_payroll_tet_promos.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT MaKM, MaCode, TenKM, TrangThai FROM dbo.KHUYENMAI ORDER BY MaKM DESC")
            promos = cur.fetchall()
            print("Khuyen mai hien co:")
            for p in promos[:6]:
                print(" ", p[0], p[1], "|", p[3], "|", p[2])
    print("Hoan tat migration Payroll + Tet 2027 Promos thanh cong.")


if __name__ == "__main__":
    main()
