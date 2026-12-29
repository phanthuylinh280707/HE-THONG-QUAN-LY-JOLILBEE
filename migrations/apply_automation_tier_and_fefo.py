"""Chạy migration nâng cấp trigger xét hạ hạng định kỳ & thủ tục xuất kho định mức FEFO trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "upgrade_automation_tier_and_fefo.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute(
                """
                SELECT name, type_desc
                FROM sys.objects
                WHERE name IN ('trg_THANHTOAN_TichDiem', 'sp_XetHangThanhVienDinhKy', 'sp_XuatKhoTheoDinhMucFEFO')
                ORDER BY type_desc, name
                """
            )
            objs = cur.fetchall()
            print("Doi tuong SQL da cap nhat:", [(o[0], o[1]) for o in objs])
    print("Hoan tat migration tu dong hoa xet hang & xuat kho FEFO thanh cong.")


if __name__ == "__main__":
    main()
