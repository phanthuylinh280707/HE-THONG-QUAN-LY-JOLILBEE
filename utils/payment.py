"""Mô-đun xử lý phương thức thanh toán khi đặt hàng: Tiền mặt, Chuyển khoản ngân hàng (QR), Thẻ & Ví điện tử.

Mọi phương thức đều ánh xạ đúng về miền giá trị CHECK của cột THANHTOAN.PhuongThuc
trong Jollibee_CSDL.sql:
  ('Tiền mặt', 'Thẻ ngân hàng', 'Ví điện tử', 'Quét mã QR', 'Qua nền tảng đối tác')
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

# Thông tin tài khoản ngân hàng minh họa cho chi nhánh Jollibee 156 Nguyễn Huệ, Huế
BANK_TRANSFER_INFO: dict[str, str] = {
    "bank_name": "Vietcombank — Chi nhánh Thừa Thiên Huế",
    "bank_code": "VCB",
    "account_number": "0161001560999",
    "account_holder": "JOLLIBEE CHI NHANH 156 NGUYEN HUE",
}

CARD_BRANDS = ["ATM nội địa (NAPAS)", "Visa", "MasterCard", "JCB"]

# Danh sách phương thức thanh toán hiển thị cho khách khi đặt hàng online
CHECKOUT_PAYMENT_METHODS: list[dict[str, str]] = [
    {
        "code": "cash",
        "db_value": "Tiền mặt",
        "label": "Tiền mặt",
        "subtitle": "Thanh toán trực tiếp tại quầy hoặc cho nhân viên giao hàng (COD)",
        "icon": "bi-cash-coin",
    },
    {
        "code": "bank",
        "db_value": "Quét mã QR",
        "label": "Chuyển khoản ngân hàng (QR)",
        "subtitle": "Chuyển khoản ngân hàng / quét mã QR theo mã đơn hàng",
        "icon": "bi-bank2",
    },
    {
        "code": "card",
        "db_value": "Thẻ ngân hàng",
        "label": "Thẻ ngân hàng (ATM / Visa / MasterCard)",
        "subtitle": "Thanh toán bằng thẻ nội địa hoặc thẻ quốc tế",
        "icon": "bi-credit-card-2-front",
    },
    {
        "code": "ewallet",
        "db_value": "Ví điện tử",
        "label": "Ví điện tử (MoMo / ZaloPay)",
        "subtitle": "Thanh toán nhanh qua ví điện tử",
        "icon": "bi-wallet2",
    },
]

CODE_TO_DB_METHOD: dict[str, str] = {m["code"]: m["db_value"] for m in CHECKOUT_PAYMENT_METHODS}
VALID_ONLINE_DB_METHODS: set[str] = {m["db_value"] for m in CHECKOUT_PAYMENT_METHODS}


def normalize_payment_method(raw_value: str | None) -> str:
    """Chuyển mã giao diện ('cash'/'bank'/'card'/'ewallet') hoặc tên tiếng Việt sang đúng giá trị SQL."""
    val = (raw_value or "").strip()
    if val in CODE_TO_DB_METHOD:
        return CODE_TO_DB_METHOD[val]
    if val in VALID_ONLINE_DB_METHODS:
        return val
    return "Tiền mặt"


def build_payment_reference(
    db_method: str,
    ma_don_hang: int,
    user_ref: str | None = None,
    card_brand: str | None = None,
    card_last4: str | None = None,
) -> str | None:
    """Sinh mã tham chiếu giao dịch an toàn (không lưu số thẻ đầy đủ hay mã CVV)."""
    if db_method == "Tiền mặt":
        return None

    cleaned_ref = (user_ref or "").strip()[:50]
    if cleaned_ref:
        return cleaned_ref

    stamp = datetime.now().strftime("%y%m%d%H%M")
    if db_method == "Quét mã QR":
        return f"BANK-{stamp}-DH{ma_don_hang}"[:50]
    if db_method == "Thẻ ngân hàng":
        digits = "".join(ch for ch in (card_last4 or "") if ch.isdigit())[-4:]
        brand_tag = (card_brand or "CARD").split()[0].upper()[:6]
        suffix = f"-{digits}" if digits else ""
        return f"CARD-{brand_tag}{suffix}-DH{ma_don_hang}"[:50]
    if db_method == "Ví điện tử":
        return f"EW-{stamp}-DH{ma_don_hang}"[:50]
    return f"PAY-{stamp}-DH{ma_don_hang}"[:50]


def validate_card_metadata(card_holder: str | None, card_last4: str | None) -> str | None:
    """Kiểm tra thông tin minh họa khi khách chọn thanh toán bằng thẻ (chỉ nhận tên chủ thẻ & 4 số cuối)."""
    if not (card_holder or "").strip():
        return "Vui lòng nhập tên chủ thẻ ngân hàng."
    digits = (card_last4 or "").strip()
    if not digits.isdigit() or len(digits) != 4:
        return "Vui lòng nhập đúng 4 chữ số cuối của thẻ (không nhập toàn bộ số thẻ hay CVV)."
    return None


def build_transfer_content(ma_don_hang: int) -> str:
    return f"JOLLIBEE DH{ma_don_hang}"


def build_payment_note(db_method: str, base_note: str | None = None, extra: str | None = None) -> str | None:
    """Gắn thông tin phương thức thanh toán dự kiến vào ghi chú đơn hàng (giới hạn 500 ký tự)."""
    parts = []
    if base_note and base_note.strip():
        parts.append(base_note.strip())
    tag = f"[TT: {db_method}" + (f" - {extra.strip()}" if extra and extra.strip() else "") + "]"
    parts.append(tag)
    combined = " | ".join(parts)
    return combined[:500]


def describe_payment_method(db_method: str) -> dict[str, Any]:
    for item in CHECKOUT_PAYMENT_METHODS:
        if item["db_value"] == db_method:
            return item
    return CHECKOUT_PAYMENT_METHODS[0]
