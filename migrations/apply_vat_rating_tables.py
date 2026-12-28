"""Chạy migration an toàn bổ sung VAT (HOADON), SoSao (PHANHOI) và bảng BAN_AN trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_vat_rating_tables.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT COUNT(*) FROM dbo.BAN_AN")
            n_tables = cur.fetchone()[0]
            print(f"So ban khoi tao trong BAN_AN: {n_tables}")
            cur.execute("SELECT COL_LENGTH('dbo.HOADON', 'TienThueVAT'), COL_LENGTH('dbo.PHANHOI', 'SoSao')")
            r = cur.fetchone()
            print(f"Cot moi san sang: TienThueVAT={r[0]}, SoSao={r[1]}")
    print("Hoan tat migration VAT + Sao + So do ban thanh cong (khong mat du lieu).")


if __name__ == "__main__":
    main()
