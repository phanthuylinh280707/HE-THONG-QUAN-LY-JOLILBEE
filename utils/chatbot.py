"""Trợ lý Chatbox trực tiếp cho khách hàng Jollibee (đọc dữ liệu sống từ SQL Server)."""

from __future__ import annotations

import re
from typing import Any

from config import Config
from models import customer_model, menu_model, order_model
from utils.db import AppDBError
from utils.formatting import format_date, format_vnd
from utils.party import PARTY_SERVICES, VIP_ROOMS
from utils.promo import evaluate_invoice_promotions


def answer_customer_chat(message: str) -> dict[str, Any]:
    """Phân tích câu hỏi khách hàng và trả lời trực tiếp kèm gợi ý hành động."""
    raw = (message or "").strip()
    if not raw:
        return {
            "reply": "Xin chào! Chúc mừng năm mới Xuân 2027 🧧 Bạn cần hỏi về thực đơn, mã khuyến mãi Tết, tra cứu đơn hàng hay đặt tiệc Phòng VIP ạ?",
            "links": [
                {"label": "Xem thực đơn", "url": "/menu"},
                {"label": "Đặt tiệc VIP", "url": "/party"},
            ],
        }

    low = raw.lower()

    # 1. Tra cứu đơn hàng nhanh khi khách gõ số đơn (VD: "đơn 15", "#15", "tra cứu đơn 88")
    m_order = re.search(r"(?:đơn|don|order|#)\s*([0-9]{1,7})", low)
    if m_order or ("tra cứu" in low and re.search(r"\b[0-9]{1,6}\b", low)):
        oid = int(m_order.group(1)) if m_order else int(re.search(r"\b([0-9]{1,6})\b", low).group(1))
        try:
            snap = order_model.get_order_status_snapshot(oid)
        except AppDBError:
            snap = None
        if snap:
            hd_txt = f" · Đã xuất Hóa đơn VAT #{snap['MaHoaDon']}" if snap.get("MaHoaDon") else " · Chưa xuất hóa đơn"
            return {
                "reply": f"📦 Đơn hàng #{oid} hiện đang ở trạng thái: 【{snap['TrangThaiDon']}】{hd_txt}. Bạn có thể bấm bên dưới để xem thanh tiến độ 6 công đoạn trực tiếp nhé!",
                "links": [
                    {"label": f"Theo dõi đơn #{oid}", "url": f"/track?q={oid}"},
                    {"label": "Xem Hóa đơn VAT", "url": f"/orders/{oid}/invoice/view"},
                ],
            }
        return {
            "reply": f"Mình chưa tìm thấy đơn hàng #{oid}. Bạn hãy kiểm tra lại mã đơn hoặc nhập số điện thoại đặt hàng tại trang Tra cứu đơn nhé!",
            "links": [{"label": "Mở trang Tra cứu đơn", "url": "/track"}],
        }

    # 2. Hỏi về Khuyến mãi / Mã giảm giá Tết
    if any(k in low for k in ("khuyến mãi", "khuyen mai", "mã giảm", "ma giam", "voucher", "tết", "tet", "lì xì", "li xi", "ưu đãi", "uu dai")):
        try:
            raw_promos = menu_model.list_invoice_promotions()
            evaluated = evaluate_invoice_promotions(raw_promos, 10**9)
            active = [p for p in evaluated if p["Eligible"]]
        except AppDBError:
            active = []
        if active:
            lines = ["🧧 Các mã khuyến mãi Tết 2027 đang mở (bấm chọn 1 chạm trong Giỏ hàng, hệ thống tự khóa khi hết hạn):"]
            for p in active[:5]:
                cap_txt = f", tối đa {format_vnd(p['GiamToiDa'])}" if p.get("GiamToiDa") else ""
                min_txt = f" (đơn từ {format_vnd(p['GiaTriDonToiThieu'])})" if p.get("GiaTriDonToiThieu") else ""
                lines.append(f"• Mã 【{p['MaCode']}】: {p['TenKM']}{min_txt}{cap_txt} — HSD: {format_date(p.get('NgayKetThuc'))}")
            return {
                "reply": "\n".join(lines),
                "links": [
                    {"label": "Vào Giỏ hàng áp mã ngay", "url": "/cart"},
                    {"label": "Xem Thực đơn Tết", "url": "/menu"},
                ],
            }
        return {
            "reply": "Hiện chưa có mã khuyến mãi hóa đơn nào đang hiệu lực. Bạn nhớ ghé trang Thực đơn để xem các Combo tiết kiệm nhé!",
            "links": [{"label": "Xem Combo ưu đãi", "url": "/menu?tab=combos"}],
        }

    # 3. Hỏi về Phòng VIP / Tổ chức tiệc / Sinh nhật / Đặt cọc
    if any(k in low for k in ("vip", "tiệc", "tiec", "sinh nhật", "sinh nhat", "đặt bàn", "dat ban", "cọc", "coc")):
        room_lines = [f"• {r['name']}: {format_vnd(r['price'])}" for r in VIP_ROOMS]
        reply = (
            "🎉 Jollibee 156 Nguyễn Huệ, Huế có 3 hạng Phòng VIP tổ chức sinh nhật & liên hoan:\n"
            + "\n".join(room_lines)
            + f"\nCó sẵn {len(PARTY_SERVICES)} gói dịch vụ (Trang trí Backdrop, Mascot Ong Jollibee, MC, Bánh kem, Chụp ảnh...), cho phép gọi món trực tiếp, báo giá trọn gói gồm VAT 8% và đặt cọc tối thiểu 30% qua MoMo / ZaloPay / Ngân hàng."
        )
        return {
            "reply": reply,
            "links": [{"label": "Đặt Phòng VIP & Xem Báo Giá", "url": "/party"}],
        }

    # 4. Hỏi về Thanh toán / MoMo / ZaloPay / VAT / Hóa đơn
    if any(k in low for k in ("momo", "zalo", "zalopay", "thanh toán", "thanh toan", "chuyển khoản", "chuyen khoan", "vat", "hóa đơn", "hoa don", "thẻ")):
        return {
            "reply": (
                "💳 Cửa hàng hỗ trợ 4 phương thức thanh toán:\n"
                "• Tiền mặt (tại quầy / COD)\n"
                "• Ví MoMo & Ví ZaloPay (có mã QR + mã thanh toán riêng ngay sau khi đặt, SĐT nhận: 0905156156)\n"
                "• Chuyển khoản ngân hàng Vietcombank (STK: 0161001560999)\n"
                "• Thẻ ngân hàng ATM / Visa / MasterCard\n"
                "🧾 Hóa đơn GTGT (VAT 8%) được xuất ngay khi đặt món để bạn xem & in trực tiếp!"
            ),
            "links": [
                {"label": "Mở Giỏ hàng", "url": "/cart"},
                {"label": "Tra cứu & In Hóa đơn", "url": "/track"},
            ],
        }

    # 5. Hỏi về Thành viên / Tích điểm / Hạng thẻ (hoặc gõ SĐT 10 số)
    m_phone = re.search(r"\b(0[0-9]{9})\b", raw)
    if m_phone or any(k in low for k in ("thành viên", "thanh vien", "tích điểm", "tich diem", "hạng", "hang", "đổi điểm", "doi diem")):
        if m_phone:
            sdt = m_phone.group(1)
            try:
                kh = customer_model.find_customer_by_phone(sdt)
            except AppDBError:
                kh = None
            if kh:
                return {
                    "reply": (
                        f"🏅 Thành viên {kh['HoTen']} ({sdt}): Hạng 【{kh.get('TenHang') or 'Thường'}】 "
                        f"(giảm tự động {kh.get('TyLeUuDai') or 0}%), hiện có {int(kh.get('DiemTichLuy') or 0):,} điểm!".replace(",", ".")
                    ),
                    "links": [{"label": "Xem chi tiết Thẻ thành viên", "url": f"/member?phone={sdt}"}],
                }
        return {
            "reply": (
                "🏅 Chương trình Thẻ thành viên Jollibee (1.000đ = 1 điểm):\n"
                "• Thường (0đ): Đổi tối đa 100 điểm = 10.000đ\n"
                "• Bạc (≥ 500đ): Giảm tự động 3% + Đổi 200 điểm = 20.000đ\n"
                "• Vàng (≥ 1.500đ): Giảm tự động 5% + Đổi 500 điểm = 50.000đ\n"
                "• Bạch Kim (≥ 3.000đ): Giảm tự động 10% + Đổi 1.000 điểm = 100.000đ"
            ),
            "links": [{"label": "Tra cứu / Đăng ký Thành viên", "url": "/member"}],
        }

    # 6. Hỏi về Địa chỉ / Giờ mở cửa / Hotline
    if any(k in low for k in ("địa chỉ", "dia chi", "ở đâu", "o dau", "giờ mở", "gio mo", "mấy giờ", "hotline", "số điện thoại", "liên hệ")):
        return {
            "reply": (
                f"📍 {Config.STORE_NAME}\n"
                f"• Địa chỉ: {Config.STORE_ADDRESS}\n"
                f"• Giờ mở cửa: {Config.STORE_HOURS}\n"
                f"• Hotline đặt hàng: {Config.STORE_HOTLINE}\n"
                "Cửa hàng mở cửa xuyên Tết phục vụ Ăn tại quán, Mang đi, Giao tận nơi & Phòng VIP!"
            ),
            "links": [{"label": "Gửi phản hồi / CSKH", "url": "/feedback"}],
        }

    # 7. Tìm kiếm món ăn / combo / giá món trực tiếp trong CSDL
    food_keywords = [
        "gà", "ga", "mì", "mi", "burger", "cơm", "com", "khoai", "pepsi", "trà", "tra", "kem", "combo", "thực đơn", "thuc don", "menu", "món", "giá", "gia"
    ]
    if any(k in low for k in food_keywords):
        try:
            products = menu_model.list_products(only_active=True)
            combos = menu_model.list_combos(only_active=True)
        except AppDBError:
            products, combos = [], []

        matched = [p for p in products if any(w in p["TenSP"].lower() for w in low.split() if len(w) >= 2)]
        matched_cb = [c for c in combos if any(w in c["TenCombo"].lower() for w in low.split() if len(w) >= 2)]

        lines = ["🍗 Gợi ý món ngon nóng giòn tại Jollibee Huế:"]
        if matched_cb:
            for c in matched_cb[:3]:
                lines.append(f"• [Combo] {c['TenCombo']} — {format_vnd(c['GiaCombo'])}")
        for p in (matched or products)[:5]:
            lines.append(f"• {p['TenSP']} — {format_vnd(p['DonGia'])}")
        return {
            "reply": "\n".join(lines),
            "links": [
                {"label": "Xem toàn bộ Thực đơn", "url": "/menu"},
                {"label": "Chọn Combo tiết kiệm", "url": "/menu?tab=combos"},
            ],
        }

    # 8. Mặc định lịch sự hướng dẫn các chủ đề hỗ trợ
    return {
        "reply": (
            "Chúc mừng năm mới 2027 🧧 Mình là trợ lý Jollibee 156 Nguyễn Huệ, Huế! Bạn có thể hỏi nhanh:\n"
            "• \"Mã khuyến mãi Tết hôm nay\"\n"
            "• \"Giá gà giòn / combo\"\n"
            "• \"Tra cứu đơn #15\"\n"
            "• \"Đặt tiệc phòng VIP giá bao nhiêu\"\n"
            "• \"Thanh toán MoMo / ZaloPay\"\n"
            "• \"Địa chỉ & giờ mở cửa\""
        ),
        "links": [
            {"label": "Xem Thực đơn", "url": "/menu"},
            {"label": "Đặt tiệc VIP", "url": "/party"},
            {"label": "Gửi câu hỏi cho CSKH", "url": "/feedback"},
        ],
    }
