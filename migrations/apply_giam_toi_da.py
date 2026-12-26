"""Chạy migration an toàn thêm cột KHUYENMAI.GiamToiDa và cập nhật sp_LapHoaDon trên JollibeeDB."""

from __future__ import annotations

import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from db_connect import get_connection


def main() -> None:
    sql_path = Path(__file__).resolve().parent / "add_giam_toi_da.sql"
    content = sql_path.read_text(encoding="utf-8")
    batches = [b.strip() for b in re.split(r"^\s*GO\s*$", content, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]

    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            for idx, batch in enumerate(batches, 1):
                cur.execute(batch)
                print(f"Batch {idx}/{len(batches)}: OK")
            cur.execute("SELECT MaKM, TenKM, MucUuDai, DonViUuDai, GiaTriDonToiThieu, GiamToiDa FROM KHUYENMAI WHERE MaKM = 1")
            row = cur.fetchone()
            if row:
                print(f"KM1 hien tai: MaKM={row.MaKM}, MucUuDai={row.MucUuDai}{row.DonViUuDai}, GiamToiDa={row.GiamToiDa}")
    print("Hoan tat migration GiamToiDa thanh cong (khong mat du lieu).")


if __name__ == "__main__":
    main()
