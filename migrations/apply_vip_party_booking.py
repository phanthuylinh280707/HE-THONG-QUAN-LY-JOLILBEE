"""Chạy migration an toàn thêm bảng DAT_TIEC_VIP và CT_DAT_TIEC_MON trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_vip_party_booking.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT OBJECT_ID('dbo.DAT_TIEC_VIP','U'), OBJECT_ID('dbo.CT_DAT_TIEC_MON','U')")
            r = cur.fetchone()
            print(f"Bang san sang: DAT_TIEC_VIP={r[0]}, CT_DAT_TIEC_MON={r[1]}")
    print("Hoan tat migration DAT_TIEC_VIP thanh cong (khong mat du lieu).")


if __name__ == "__main__":
    main()
