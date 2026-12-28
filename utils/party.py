"""Danh mục Phòng VIP, Dịch vụ tổ chức tiệc, quy định đặt cọc và hàm tính báo giá tiệc Jollibee."""

from __future__ import annotations

from typing import Any

from config import DEFAULT_VAT_RATE

VIP_ROOMS: list[dict[str, Any]] = [
    {
        "code": "VIP1",
        "name": "Phòng VIP 1 — Sinh nhật Gia đình (10–20 khách)",
        "capacity_min": 5,
        "capacity_max": 20,
        "price": 500000,
        "amenities": "Điều hòa riêng, bàn tiệc setup sẵn, loa Bluetooth + 2 micro, góc chụp ảnh riêng",
        "badge": "Phổ biến nhất",
    },
    {
        "code": "VIP2",
        "name": "Phòng VIP 2 — Tiệc Nhóm & Lớp học (20–35 khách)",
        "capacity_min": 15,
        "capacity_max": 35,
        "price": 800000,
        "amenities": "Không gian kính cách âm tầng 2, TV trình chiếu 65 inch, loa karaoke + micro không dây, nhân viên hỗ trợ riêng",
        "badge": "Nhóm đông",
    },
    {
        "code": "VIP3",
        "name": "Khu VIP Sảnh Tầng 2 — Tiệc Lớn / Công ty (35–60 khách)",
        "capacity_min": 30,
        "capacity_max": 60,
        "price": 1200000,
        "amenities": "Bao trọn khu sảnh VIP tầng 2, sân khấu mini, hệ thống âm thanh ánh sáng, 2 nhân viên phục vụ chuyên trách",
        "badge": "Cao cấp",
    },
]

PARTY_SERVICES: list[dict[str, Any]] = [
    {
        "code": "DECOR",
        "name": "Trang trí Backdrop & Cổng bóng bay theo chủ đề (Jollibee / Công chúa / Siêu nhân)",
        "price": 600000,
        "note": "Thiết kế tên chủ tiệc & tuổi trên backdrop, trang trí hoàn thiện trước giờ tiệc 30 phút",
    },
    {
        "code": "MASCOT",
        "name": "Chú Ong Jollibee Mascot giao lưu, nhảy hoạt náo & chụp ảnh (30 phút)",
        "price": 500000,
        "note": "Rất được các bé yêu thích trong tiệc sinh nhật",
    },
    {
        "code": "MC",
        "name": "MC hoạt náo & Tổ chức trò chơi kèm quà tặng cho bé",
        "price": 700000,
        "note": "Gồm 3 trò chơi tập thể và 10 phần quà nhỏ Jollibee",
    },
    {
        "code": "CAKE",
        "name": "Bánh kem sinh nhật Jollibee cỡ lớn (20cm — in tên & lời chúc)",
        "price": 380000,
        "note": "Bánh kem tươi làm mới trong ngày, kèm nến số & dao cắt bánh",
    },
    {
        "code": "GIFTSET",
        "name": "Bộ mũ sinh nhật, thiệp mời & quà lưu niệm (20 bộ)",
        "price": 250000,
        "note": "Mũ chủ đề Jollibee, kèn thổi, hộp quà cảm ơn khách mời",
    },
    {
        "code": "PHOTO",
        "name": "Chụp ảnh kỷ niệm sự kiện (giao toàn bộ ảnh gốc chất lượng cao)",
        "price": 450000,
        "note": "Chụp xuyên suốt buổi tiệc, trả ảnh qua link trong vòng 24 giờ",
    },
]

EVENT_TYPES = [
    "Sinh nhật bé",
    "Tiệc gia đình",
    "Họp lớp / Nhóm bạn",
    "Tiệc công ty / Liên hoan",
    "Kỷ niệm / Sự kiện khác",
]

PARTY_TIME_SLOTS = ["09:00", "10:30", "12:00", "14:00", "16:00", "18:00", "19:30"]

DEPOSIT_RATES = [
    {"pct": 30, "label": "Đặt cọc tối thiểu 30% (giữ phòng VIP)"},
    {"pct": 50, "label": "Đặt cọc 50% tổng báo giá"},
    {"pct": 100, "label": "Thanh toán trước 100% trọn gói"},
]

DEPOSIT_PAYMENT_METHODS = [
    "Ví MoMo",
    "Ví ZaloPay",
    "Chuyển khoản ngân hàng (QR)",
    "Thẻ ngân hàng",
    "Tiền mặt tại quầy",
]

PARTY_BOOKING_STATUSES = [
    "Chờ xác nhận",
    "Đã giữ phòng VIP",
    "Đang tổ chức",
    "Hoàn tất tiệc",
    "Đã hủy",
]

PARTY_DEPOSIT_STATUSES = [
    "Chờ xác nhận cọc",
    "Đã nhận cọc",
    "Đã hoàn cọc",
]

PARTY_NOTES_AND_RULES = [
    "Vui lòng đặt lịch phòng VIP trước ít nhất 24 giờ để cửa hàng chuẩn bị nguyên liệu tươi và trang trí đúng chủ đề.",
    "Bắt buộc đặt cọc tối thiểu 30% tổng báo giá (đã gồm VAT 8%) để khóa lịch giữ phòng VIP trên hệ thống.",
    "Hỗ trợ miễn phí dời lịch 01 lần nếu báo trước 24 giờ; hủy trước 48 giờ hoàn 100% tiền cọc.",
    "Giá món ăn đặt trước được giữ nguyên theo bảng giá niêm yết tại thời điểm đặt; món phát sinh thêm trong tiệc sẽ cộng vào hóa đơn quyết toán cuối buổi.",
    "Nếu khách có yêu cầu đặc biệt (ghế trẻ em, món không cay cho bé, dị ứng thực phẩm, màu chủ đề trang trí), vui lòng ghi rõ ở mục Lưu ý.",
]


def get_vip_room(room_code_or_name: str) -> dict[str, Any]:
    val = (room_code_or_name or "").strip()
    for r in VIP_ROOMS:
        if r["code"] == val or r["name"] == val:
            return r
    return VIP_ROOMS[0]


def calculate_party_quote(
    room_code_or_name: str,
    service_codes: list[str],
    food_items: list[dict[str, Any]],
    deposit_pct: int = 30,
    vat_rate_pct: float = DEFAULT_VAT_RATE,
) -> dict[str, Any]:
    """Tính báo giá tổ chức tiệc đầy đủ: Tiền phòng VIP + Dịch vụ + Món ăn + VAT 8% + Cọc bắt buộc."""
    room = get_vip_room(room_code_or_name)
    tien_phong = int(room["price"])

    selected_services = [s for s in PARTY_SERVICES if s["code"] in set(service_codes)]
    tien_dich_vu = sum(int(s["price"]) for s in selected_services)

    tien_mon = sum(int(i["SoLuong"]) * int(i["DonGia"]) for i in food_items if int(i.get("SoLuong", 0)) > 0)
    truoc_thue = tien_phong + tien_dich_vu + tien_mon
    vat_pct = max(0.0, float(vat_rate_pct))
    tien_vat = int(round(truoc_thue * vat_pct / 100))
    tong_bao_gia = truoc_thue + tien_vat

    ty_le_coc = max(30, min(100, int(deposit_pct or 30)))
    so_tien_coc = int(round(tong_bao_gia * ty_le_coc / 100))
    con_lai = max(0, tong_bao_gia - so_tien_coc)

    return {
        "Room": room,
        "Services": selected_services,
        "DichVuText": "; ".join(f"{s['name']} ({s['price']:,}đ)".replace(",", ".") for s in selected_services) or "Không chọn thêm dịch vụ phụ",
        "TienPhongVIP": tien_phong,
        "TienDichVu": tien_dich_vu,
        "TienMonAn": tien_mon,
        "TruocThue": truoc_thue,
        "ThueVATPhanTram": vat_pct,
        "TienThueVAT": tien_vat,
        "TongBaoGia": tong_bao_gia,
        "TyLeCocPhanTram": ty_le_coc,
        "SoTienCoc": so_tien_coc,
        "SoTienConLai": con_lai,
    }
