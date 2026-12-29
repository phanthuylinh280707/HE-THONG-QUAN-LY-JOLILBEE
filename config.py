"""Cấu hình ứng dụng Flask và hằng số nghiệp vụ cho Website Jollibee."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SESSION_SECRET") or os.getenv("SECRET_KEY") or "dev-only-change-in-production"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() in ("1", "true", "yes")
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # Giới hạn dung lượng tải ảnh tối đa 5MB
    UPLOAD_BASE_DIR = BASE_DIR
    PORT = int(os.getenv("PORT", "5000"))
    HOST = os.getenv("HOST", "0.0.0.0")
    DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() in ("1", "true", "yes")

    # Thông tin chi nhánh theo báo cáo tiểu luận
    STORE_NAME = "Jollibee — Chi nhánh 156 Nguyễn Huệ, Huế"
    STORE_ADDRESS = "156 Nguyễn Huệ, phường Vĩnh Ninh, thành phố Huế"
    STORE_HOURS = "08:30 – 22:00 hằng ngày"
    STORE_HOTLINE = "1900 1533"
    STORE_TAX_CODE = "0303883266-015"
    DEFAULT_VAT_RATE = 8.0  # Thuế GTGT ngành F&B (8%)
    VAT_RATE = int(os.getenv("VAT_RATE", "8"))


# Tên chức vụ khớp chính xác với bảng CHUCVU trong Jollibee_CSDL.sql
ROLE_MANAGER = "Quản lý"
ROLE_CASHIER = "Thu ngân"
ROLE_SERVER = "Phục vụ"
ROLE_KITCHEN = "Nhân viên bếp"
ROLE_WAREHOUSE = "Nhân viên kho"
ROLE_DELIVERY = "Nhân viên giao hàng"
ROLE_SECURITY = "Bảo vệ"

# Các luồng trạng thái đơn hàng tuần tự theo sp_CapNhatTrangThaiDon
ORDER_STATUS_FLOW = [
    "Chờ xác nhận",
    "Đã xác nhận",
    "Đang chế biến",
    "Đã hoàn thành",
    "Sẵn sàng phục vụ/giao",
    "Đã phục vụ/Đã giao",
]

ORDER_STATUS_ALL = ORDER_STATUS_FLOW + ["Đã hủy"]

SERVICE_TYPES = ["Ăn tại quán", "Mang đi", "Giao hàng tận nơi"]

PAYMENT_METHODS = [
    "Tiền mặt",
    "Thẻ ngân hàng",
    "Ví điện tử",
    "Quét mã QR",
    "Qua nền tảng đối tác",
]

PAYMENT_STATUSES = ["Thành công", "Chờ đối soát", "Hoàn tiền"]

PROMO_TYPES = [
    "Giảm giá hóa đơn",
    "Giảm giá món/combo",
    "Tặng sản phẩm",
    "Tích điểm gấp đôi",
]

PROMO_UNITS = ["%", "VNĐ", "Điểm"]
PROMO_STATUSES = ["Chưa bắt đầu", "Đang diễn ra", "Đã kết thúc"]

FEEDBACK_CHANNELS = ["Facebook", "Zalo", "Hotline", "Call Center", "Trực tiếp tại quầy"]
FEEDBACK_TYPES = ["Góp ý", "Đánh giá", "Khiếu nại"]
FEEDBACK_STATUSES = ["Mới tiếp nhận", "Đang xử lý", "Đã xử lý"]

INGREDIENT_GROUPS = [
    "Thực phẩm đông lạnh",
    "Nguyên liệu chế biến",
    "Đóng gói",
    "Đồ uống",
]

LOSS_REASONS = ["Hư hỏng", "Quá hạn", "Rơi vỡ", "Hao hụt chế biến"]

REPLENISH_PRIORITIES = ["Khẩn cấp", "Bình thường"]
REPLENISH_STATUSES = [
    "Chờ kho xử lý",
    "Đang chuẩn bị xuất",
    "Chờ nhập hàng NCC",
    "Đã xuất sang bếp",
    "Bếp đã nhận đủ",
    "Đã hủy",
]

DEFAULT_VAT_RATE = 8.0

TABLE_STATUSES = [
    "Trống",
    "Đang phục vụ",
    "Chờ dọn",
    "Đã giữ chỗ",
]
