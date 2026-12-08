"""Tiện ích xác thực mật khẩu, quản lý phiên và phân quyền RBAC phía server."""

from __future__ import annotations

import hashlib
import hmac
from functools import wraps
from typing import Any, Callable

import bcrypt
from flask import abort, flash, redirect, request, session, url_for

from config import (
    ROLE_CASHIER,
    ROLE_DELIVERY,
    ROLE_KITCHEN,
    ROLE_MANAGER,
    ROLE_SECURITY,
    ROLE_SERVER,
    ROLE_WAREHOUSE,
)


def hash_password(plain_password: str) -> str:
    """Băm mật khẩu bằng bcrypt (kèm salt ngẫu nhiên) cho tài khoản mới hoặc khi đổi mật khẩu."""
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Kiểm tra mật khẩu: hỗ trợ cả bcrypt (chuẩn triển khai) và SHA-256 hex (dữ liệu mẫu SQL)."""
    if not plain_password or not stored_hash:
        return False

    stored = stored_hash.strip()
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), stored.encode("utf-8"))
        except ValueError:
            return False

    # Tương thích dữ liệu mẫu trong Jollibee_CSDL.sql (SHA-256 hex 64 ký tự)
    if len(stored) == 64:
        try:
            int(stored, 16)
            candidate = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
            return hmac.compare_digest(candidate.lower(), stored.lower())
        except ValueError:
            return False

    return False


def current_user() -> dict[str, Any] | None:
    """Trả về thông tin người dùng nhân viên đang đăng nhập trong session (không gồm mật khẩu)."""
    return session.get("user")


def default_landing_url(role: str) -> str:
    """Điều hướng sau đăng nhập theo chức vụ của nhân viên."""
    mapping = {
        ROLE_MANAGER: "report.dashboard",
        ROLE_CASHIER: "order.list_orders",
        ROLE_SERVER: "order.pos",
        ROLE_KITCHEN: "order.kitchen",
        ROLE_WAREHOUSE: "inventory.overview",
        ROLE_DELIVERY: "order.delivery",
    }
    endpoint = mapping.get(role, "public.home")
    return url_for(endpoint)


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Bắt buộc nhân viên đã đăng nhập (chặn cả vai trò Bảo vệ không có quyền nghiệp vụ)."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = current_user()
        if not user:
            flash("Vui lòng đăng nhập để sử dụng chức năng nội bộ.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        if user.get("TenChucVu") == ROLE_SECURITY:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Kiểm tra phân quyền theo chức vụ ở phía máy chủ, trả 403 nếu không đủ quyền."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            user = current_user()
            if not user:
                flash("Vui lòng đăng nhập để truy cập trang này.", "warning")
                return redirect(url_for("auth.login", next=request.full_path))
            role = user.get("TenChucVu")
            if role == ROLE_SECURITY or role not in allowed_roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
