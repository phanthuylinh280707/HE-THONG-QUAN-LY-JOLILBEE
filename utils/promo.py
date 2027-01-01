"""Mô-đun xử lý nhập mã / chọn khuyến mãi theo hạn mức đơn hàng và đổi điểm theo hạng thành viên."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

# Gói đổi điểm theo hạng mức thành viên (100 điểm = 10.000 đ)
# Mỗi hạng mở khóa các gói đổi điểm tương ứng bên cạnh ưu đãi % tự động của hạng.
TIER_REDEMPTION_TIERS: list[dict[str, Any]] = [
    {"tier": "Thường", "min_tier_points": 0, "max_redeem_points": 100, "perk_desc": "Tích điểm 1.000đ = 1 điểm; đổi tối đa 100 điểm/đơn"},
    {"tier": "Bạc", "min_tier_points": 500, "max_redeem_points": 200, "perk_desc": "Giảm tự động 3% mọi đơn + đổi tối đa 200 điểm/đơn"},
    {"tier": "Vàng", "min_tier_points": 1500, "max_redeem_points": 500, "perk_desc": "Giảm tự động 5% mọi đơn + đổi tối đa 500 điểm/đơn"},
    {"tier": "Bạch Kim", "min_tier_points": 3000, "max_redeem_points": 1000, "perk_desc": "Giảm tự động 10% mọi đơn + đổi tối đa 1.000 điểm/đơn"},
]

POINT_REDEMPTION_PACKAGES: list[dict[str, Any]] = [
    {"points": 100, "discount": 10000, "min_tier": "Thường", "min_tier_points": 0, "label": "Đổi 100 điểm → Giảm 10.000 đ (Từ hạng Thường)"},
    {"points": 200, "discount": 20000, "min_tier": "Bạc", "min_tier_points": 500, "label": "Đổi 200 điểm → Giảm 20.000 đ (Từ hạng Bạc)"},
    {"points": 500, "discount": 50000, "min_tier": "Vàng", "min_tier_points": 1500, "label": "Đổi 500 điểm → Giảm 50.000 đ (Từ hạng Vàng)"},
    {"points": 1000, "discount": 100000, "min_tier": "Bạch Kim", "min_tier_points": 3000, "label": "Đổi 1.000 điểm → Giảm 100.000 đ (Hạng Bạch Kim)"},
]


def promo_code_for(ma_km: int, custom_code: str | None = None) -> str:
    """Trả về mã khuyến mãi dễ nhớ (TET2027, LIXI30K...) hoặc fallback KM<id>."""
    cleaned = (custom_code or "").strip().upper()
    if cleaned:
        return cleaned
    return f"KM{int(ma_km)}"


def extract_max_discount(km: dict[str, Any]) -> int | None:
    """Lấy mức giảm tối đa từ cột GiamToiDa (hoặc nhận diện fallback 'tối đa 50.000đ' trong TenKM)."""
    raw = km.get("GiamToiDa")
    if raw is not None and str(raw).strip() != "":
        try:
            val = int(round(float(raw)))
            return val if val >= 0 else None
        except (TypeError, ValueError):
            pass

    ten = str(km.get("TenKM") or "")
    m = re.search(r"tối\s*đa\s*([0-9][0-9.,]*)\s*(k|nghìn|ngàn|đ|vnd|vnđ)?", ten, flags=re.IGNORECASE)
    if m:
        digits = m.group(1).replace(".", "").replace(",", "")
        if digits.isdigit():
            val = int(digits)
            unit = (m.group(2) or "").lower()
            if unit in ("k", "nghìn", "ngàn"):
                val *= 1000
            return val
    return None


def evaluate_invoice_promotions(
    promos: list[dict[str, Any]],
    subtotal: int,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Đánh giá danh sách khuyến mãi hóa đơn theo hạn mức đơn, ngày hiệu lực và trần giảm tối đa."""
    ref_day = today or date.today()
    result: list[dict[str, Any]] = []
    for km in promos:
        ma_km = int(km["MaKM"])
        min_val = int(km.get("GiaTriDonToiThieu") or 0)
        max_cap = extract_max_discount(km)
        start_d = km.get("NgayBatDau")
        end_d = km.get("NgayKetThuc")

        in_date = True
        is_expired = False
        is_not_started = False
        days_left: int | None = None
        if isinstance(start_d, date) and isinstance(end_d, date):
            is_expired = ref_day > end_d
            is_not_started = ref_day < start_d
            in_date = not is_expired and not is_not_started
            days_left = (end_d - ref_day).days

        status_ok = (km.get("TrangThai") != "Đã kết thúc") and (not is_expired)
        enough_amount = subtotal >= min_val
        eligible = in_date and status_ok and enough_amount

        unit = km.get("DonViUuDai")
        rate = float(km.get("MucUuDai") or 0)
        cap_applied = False
        if unit == "%":
            raw_discount = round(subtotal * rate / 100)
            if max_cap is not None and raw_discount > max_cap:
                discount = max_cap
                cap_applied = True
            else:
                discount = raw_discount
        elif unit == "VNĐ":
            discount = int(round(rate))
        else:
            discount = 0
        discount = min(discount, subtotal)

        if is_expired or km.get("TrangThai") == "Đã kết thúc":
            reason = "Mã đã hết hạn — hệ thống tự động khóa."
        elif is_not_started or km.get("TrangThai") == "Chưa bắt đầu":
            reason = "Chương trình chưa đến ngày áp dụng."
        elif not enough_amount:
            missing = min_val - subtotal
            reason = f"Cần mua thêm {missing:,} đ để đạt hạn mức tối thiểu.".replace(",", ".")
        elif cap_applied and max_cap is not None:
            reason = f"Áp dụng mức trần tối đa {max_cap:,} đ".replace(",", ".")
        else:
            reason = "Đủ điều kiện áp dụng ngay"

        item = dict(km)
        item["MaCode"] = promo_code_for(ma_km, km.get("MaCode"))
        item["GiamToiDa"] = max_cap
        item["CapApplied"] = cap_applied
        item["AutoLocked"] = bool(is_expired or km.get("TrangThai") == "Đã kết thúc")
        item["DaysLeft"] = days_left
        item["Eligible"] = eligible
        item["EstimatedDiscount"] = discount if eligible else 0
        item["Reason"] = reason
        result.append(item)
    return result


def resolve_promo_by_code_or_id(
    promos: list[dict[str, Any]],
    promo_code: str | None = None,
    ma_km_raw: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Tìm khuyến mãi theo mã dễ nhớ (VD: TET2027, LIXI30K), mã KM<id> hoặc MaKM đã chọn."""
    code = (promo_code or "").strip().upper()
    if code:
        # 1. Khớp chính xác MaCode dễ nhớ (TET2027, LIXI30K...)
        for km in promos:
            if (km.get("MaCode") or "").strip().upper() == code:
                return km, None
        # 2. Tương thích ngược KM<id> hoặc số <id> hoặc tên KM
        numeric = code[2:] if code.startswith("KM") and code[2:].isdigit() else (code if code.isdigit() else None)
        for km in promos:
            if numeric and int(km["MaKM"]) == int(numeric):
                return km, None
            if code in (km.get("TenKM") or "").upper():
                return km, None
        return None, f"Không tìm thấy mã khuyến mãi '{promo_code.strip()}'."

    if ma_km_raw and str(ma_km_raw).strip().isdigit():
        target_id = int(str(ma_km_raw).strip())
        for km in promos:
            if int(km["MaKM"]) == target_id:
                return km, None
        return None, "Chương trình khuyến mãi đã chọn không tồn tại."

    return None, None


def available_redemption_packages(
    tier_min_points: int,
    current_points: int,
    card_active: bool = True,
) -> list[dict[str, Any]]:
    """Trả về danh sách gói đổi điểm kèm trạng thái mở khóa theo hạng thành viên & số dư điểm."""
    packages: list[dict[str, Any]] = []
    for pkg in POINT_REDEMPTION_PACKAGES:
        unlocked_by_tier = card_active and (tier_min_points >= pkg["min_tier_points"])
        enough_points = card_active and (current_points >= pkg["points"])
        eligible = unlocked_by_tier and enough_points
        if not card_active:
            reason = "Cần thẻ thành viên đang hoạt động"
        elif not unlocked_by_tier:
            reason = f"Dành cho hạng {pkg['min_tier']} trở lên"
        elif not enough_points:
            reason = f"Cần tối thiểu {pkg['points']} điểm"
        else:
            reason = "Có thể đổi ngay"

        item = dict(pkg)
        item["Eligible"] = eligible
        item["Reason"] = reason
        packages.append(item)
    return packages


def validate_redemption_request(
    redeem_points: int,
    tier_min_points: int,
    current_points: int,
    card_active: bool,
) -> tuple[int, str | None]:
    """Xác thực số điểm đổi ưu đãi ở phía server, trả về (tiền_giảm_VNĐ, thông_báo_lỗi)."""
    if redeem_points <= 0:
        return 0, None
    if not card_active:
        return 0, "Khách hàng chưa có thẻ thành viên đang hoạt động để đổi điểm."

    pkg = next((p for p in POINT_REDEMPTION_PACKAGES if p["points"] == redeem_points), None)
    if not pkg:
        return 0, "Gói đổi điểm không hợp lệ."
    if tier_min_points < pkg["min_tier_points"]:
        return 0, f"Gói đổi {redeem_points} điểm chỉ áp dụng cho hạng {pkg['min_tier']} trở lên."
    if current_points < redeem_points:
        return 0, f"Số điểm hiện có ({current_points} điểm) không đủ để đổi gói {redeem_points} điểm."
    return int(pkg["discount"]), None


def calculate_checkout_pricing(
    subtotal: int,
    promo_discount: int = 0,
    member_rate_pct: float = 0.0,
    redeem_discount: int = 0,
    delivery_fee: int = 0,
    vat_rate_pct: float = 8.0,
) -> dict[str, Any]:
    """Tính chi tiết tạm tính khớp chính xác với công thức sp_LapHoaDon (có VAT 8%) + đổi điểm."""
    giam_km = max(0, min(int(promo_discount), int(subtotal)))
    giam_hang = round((int(subtotal) - giam_km) * float(member_rate_pct or 0) / 100)
    remaining_for_redeem = max(0, int(subtotal) - giam_km - giam_hang)
    giam_diem = max(0, min(int(redeem_discount), remaining_for_redeem))
    tong_giam = giam_km + giam_hang + giam_diem
    tien_truoc_thue = max(0, int(subtotal) - tong_giam)
    vat_pct = max(0.0, float(vat_rate_pct if vat_rate_pct is not None else 8.0))
    tien_vat = round(tien_truoc_thue * vat_pct / 100)
    payable = max(0, tien_truoc_thue + tien_vat + int(delivery_fee))
    return {
        "TongTienHang": int(subtotal),
        "GiamKhuyenMai": giam_km,
        "GiamHangThanhVien": giam_hang,
        "GiamDoiDiem": giam_diem,
        "TongGiamGia": tong_giam,
        "TienTruocThue": tien_truoc_thue,
        "ThueVATPhanTram": vat_pct,
        "TienThueVAT": tien_vat,
        "PhiGiaoHang": int(delivery_fee),
        "TongThanhToan": payable,
    }
