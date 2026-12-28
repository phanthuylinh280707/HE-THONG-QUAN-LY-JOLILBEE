"""Mô-đun xử lý phương thức thanh toán khi đặt hàng: Tiền mặt, Chuyển khoản ngân hàng (QR), Thẻ & Ví điện tử.

Mọi phương thức đều ánh xạ đúng về miền giá trị CHECK của cột THANHTOAN.PhuongThuc
trong Jollibee_CSDL.sql:
  ('Tiền mặt', 'Thẻ ngân hàng', 'Ví điện tử', 'Quét mã QR', 'Qua nền tảng đối tác')
"""

from __future__ import annotations

from datetime import datetime
import hashlib
from typing import Any

# Thông tin tài khoản ngân hàng minh họa cho chi nhánh Jollibee 156 Nguyễn Huệ, Huế
BANK_TRANSFER_INFO: dict[str, str] = {
    "bank_name": "Vietcombank — Chi nhánh Thừa Thiên Huế",
    "bank_code": "VCB",
    "account_number": "0161001560999",
    "account_holder": "JOLLIBEE CHI NHANH 156 NGUYEN HUE",
}

EWALLET_PROVIDERS: dict[str, dict[str, str]] = {
    "MOMO": {
        "code": "MOMO",
        "name": "Ví MoMo",
        "phone": "0905156156",
        "account_holder": "JOLLIBEE 156 NGUYEN HUE HUE",
        "prefix": "MOMO",
        "color": "#a50064",
        "badge_bg": "#a50064",
        "guide": "Mở ứng dụng MoMo → Chọn Quét mã QR hoặc Chuyển tiền đến SĐT 0905156156 và nhập đúng nội dung thanh toán.",
    },
    "ZALOPAY": {
        "code": "ZALOPAY",
        "name": "Ví ZaloPay",
        "phone": "0905156156",
        "account_holder": "JOLLIBEE 156 NGUYEN HUE HUE",
        "prefix": "ZLP",
        "color": "#0068ff",
        "badge_bg": "#0068ff",
        "guide": "Mở ứng dụng ZaloPay (hoặc Zalo → Ví ZaloPay) → Quét mã QR hoặc chuyển đến tài khoản 0905156156 đúng nội dung.",
    },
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


def normalize_ewallet_provider(raw_value: str | None) -> str:
    val = (raw_value or "").strip().upper()
    if val in ("ZALOPAY", "ZLP", "ZALO"):
        return "ZALOPAY"
    return "MOMO"


def generate_qr_svg(payload_text: str, accent_color: str = "#c8102e", center_label: str = "QR") -> str:
    """Sinh mã QR SVG ổn định theo chuỗi mã thanh toán (hiển thị rõ nét, không cần gọi API ngoài)."""
    digest = hashlib.sha256(payload_text.encode("utf-8")).digest()
    cells = 21
    cell_size = 6
    margin = 10
    total = cells * cell_size + margin * 2

    def _is_finder(r: int, c: int) -> bool:
        return (r < 7 and c < 7) or (r < 7 and c >= cells - 7) or (r >= cells - 7 and c < 7)

    rects: list[str] = [f'<rect width="{total}" height="{total}" rx="8" fill="#ffffff"/>']
    # 3 cụm định vị góc chuẩn QR
    for fr, fc in ((0, 0), (0, cells - 7), (cells - 7, 0)):
        x = margin + fc * cell_size
        y = margin + fr * cell_size
        rects.append(f'<rect x="{x}" y="{y}" width="{7 * cell_size}" height="{7 * cell_size}" fill="{accent_color}"/>')
        rects.append(f'<rect x="{x + cell_size}" y="{y + cell_size}" width="{5 * cell_size}" height="{5 * cell_size}" fill="#ffffff"/>')
        rects.append(f'<rect x="{x + 2 * cell_size}" y="{y + 2 * cell_size}" width="{3 * cell_size}" height="{3 * cell_size}" fill="{accent_color}"/>')

    # Ma trận dữ liệu theo SHA-256 của mã thanh toán
    bit_idx = 0
    for r in range(cells):
        for c in range(cells):
            if _is_finder(r, c):
                continue
            if 8 <= r <= 12 and 8 <= c <= 12:
                continue
            byte_val = digest[(bit_idx // 8) % len(digest)]
            bit_on = bool(byte_val & (1 << (bit_idx % 8)))
            bit_idx += 1
            if bit_on:
                x = margin + c * cell_size
                y = margin + r * cell_size
                rects.append(f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" fill="#1f2937"/>')

    # Nhãn ví ở tâm mã QR
    cx = margin + 8 * cell_size
    cy = margin + 8 * cell_size
    cw = 5 * cell_size
    rects.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{cw}" rx="4" fill="{accent_color}"/>')
    rects.append(
        f'<text x="{cx + cw / 2}" y="{cy + cw / 2 + 4}" text-anchor="middle" '
        f'font-family="Arial,sans-serif" font-size="9" font-weight="bold" fill="#ffffff">{center_label[:4]}</text>'
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" width="148" height="148" aria-label="Mã QR {center_label}">{"".join(rects)}</svg>'


def build_ewallet_payment_info(
    provider_code: str,
    ref_tag: str,
    amount: int,
    transfer_content: str,
) -> dict[str, Any]:
    """Tạo đầy đủ thông tin + mã thanh toán + mã QR SVG cho Ví MoMo / ZaloPay."""
    code = normalize_ewallet_provider(provider_code)
    meta = EWALLET_PROVIDERS[code]
    payment_code = f"{meta['prefix']}-{ref_tag}-{int(amount)}"
    qr_payload = f"{code}|{meta['phone']}|{int(amount)}|{transfer_content}|{payment_code}"
    return {
        "code": code,
        "name": meta["name"],
        "phone": meta["phone"],
        "account_holder": meta["account_holder"],
        "color": meta["color"],
        "guide": meta["guide"],
        "payment_code": payment_code,
        "transfer_content": transfer_content,
        "amount": int(amount),
        "qr_svg": generate_qr_svg(qr_payload, accent_color=meta["color"], center_label=meta["prefix"]),
    }


def build_payment_reference(
    db_method: str,
    ma_don_hang: int,
    user_ref: str | None = None,
    card_brand: str | None = None,
    card_last4: str | None = None,
    ewallet_provider: str | None = None,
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
        prefix = EWALLET_PROVIDERS[normalize_ewallet_provider(ewallet_provider)]["prefix"] if ewallet_provider else "EW"
        return f"{prefix}-{stamp}-DH{ma_don_hang}"[:50]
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
