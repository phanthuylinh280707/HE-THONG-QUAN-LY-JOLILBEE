"""Chạy migration an toàn thêm bảng dbo.YEUCAU_BOSUNG_NL trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_yeu_cau_bo_sung_nl.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT OBJECT_ID('dbo.YEUCAU_BOSUNG_NL', 'U')")
            obj_id = cur.fetchone()[0]
            print(f"Bang YEUCAU_BOSUNG_NL san sang (OBJECT_ID={obj_id}).")
    print("Hoan tat migration YEUCAU_BOSUNG_NL thanh cong (khong mat du lieu).")


if __name__ == "__main__":
    main()
