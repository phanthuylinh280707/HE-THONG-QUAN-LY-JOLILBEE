"""Tiện ích định dạng dữ liệu tiếng Việt, CSRF token và ánh xạ màu trạng thái."""

from __future__ import annotations

import secrets
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from flask import abort, request, session


def format_vnd(value: Any) -> str:
    """Định dạng số tiền kiểu Việt Nam, ví dụ 1882012 -> '1.882.012 đ'."""
    if value is None:
        return "0 đ"
    try:
        num = int(round(Decimal(str(value))))
    except Exception:
        return f"{value} đ"
    return f"{num:,}".replace(",", ".") + " đ"


def format_number(value: Any) -> str:
    if value is None:
        return "0"
    try:
        d = Decimal(str(value))
        if d == d.to_integral_value():
            return f"{int(d):,}".replace(",", ".")
        return f"{d:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    except Exception:
        return str(value)


def format_datetime(value: Any, fmt: str = "%d/%m/%Y %H:%M") -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime(fmt)
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value)


def format_date(value: Any) -> str:
    return format_datetime(value, "%d/%m/%Y")


STATUS_BADGES: dict[str, str] = {
    "Chờ xác nhận": "warning text-dark",
    "Đã xác nhận": "info text-dark",
    "Đang chế biến": "primary",
    "Đã hoàn thành": "indigo",
    "Sẵn sàng phục vụ/giao": "teal",
    "Đã phục vụ/Đã giao": "success",
    "Đã hủy": "danger",
    "Đang bán": "success",
    "Ngừng bán": "secondary",
    "Đang làm việc": "success",
    "Đã nghỉ việc": "secondary",
    "Đang diễn ra": "success",
    "Chưa bắt đầu": "warning text-dark",
    "Đã kết thúc": "secondary",
    "Thành công": "success",
    "Chờ đối soát": "warning text-dark",
    "Hoàn tiền": "danger",
    "Chờ duyệt": "warning text-dark",
    "Đã duyệt": "success",
    "Từ chối": "danger",
    "Phiếu tạm": "warning text-dark",
    "Mới tiếp nhận": "warning text-dark",
    "Đang xử lý": "info text-dark",
    "Đã xử lý": "success",
    "Đang hoạt động": "success",
    "Tạm khóa": "warning text-dark",
    "Chờ kho xử lý": "danger",
    "Đang chuẩn bị xuất": "info text-dark",
    "Chờ nhập hàng NCC": "warning text-dark",
    "Đã xuất sang bếp": "primary",
    "Bếp đã nhận đủ": "success",
    "Khẩn cấp": "danger",
    "Bình thường": "secondary",
    "Trống": "success",
    "Đang phục vụ": "danger",
    "Chờ dọn": "warning text-dark",
    "Đã giữ chỗ": "primary",
    "Chờ xác nhận cọc": "warning text-dark",
    "Đã nhận cọc": "success",
    "Đã hoàn cọc": "secondary",
    "Đã giữ phòng VIP": "primary",
    "Đang tổ chức": "info text-dark",
    "Hoàn tất tiệc": "success",
    "Đi làm": "success",
    "Trực thay": "info text-dark",
    "Xin nghỉ": "danger",
}


def status_badge(status: str | None) -> str:
    if not status:
        return "secondary"
    return STATUS_BADGES.get(status, "secondary")


def get_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> None:
    """Kiểm tra mã CSRF cho mọi yêu cầu thay đổi dữ liệu (POST/PUT/DELETE)."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        expected = session.get("_csrf_token")
        provided = request.form.get("_csrf_token") or request.headers.get("X-CSRF-Token")
        if not expected or not provided or not secrets.compare_digest(str(expected), str(provided)):
            abort(400, description="Phiên biểu mẫu không hợp lệ hoặc đã hết hạn (CSRF). Vui lòng tải lại trang.")
