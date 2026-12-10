"""Tiện ích tải ảnh món ăn / combo an toàn và chuẩn hóa đường dẫn hiển thị ảnh."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from flask import url_for
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
UPLOAD_REL_DIR = Path("static") / "images" / "uploads"


class ImageUploadError(ValueError):
    """Lỗi khi định dạng hoặc tệp ảnh tải lên không hợp lệ."""


def save_uploaded_image(file_obj: FileStorage | None, base_dir: Path, prefix: str = "item") -> str | None:
    """Kiểm tra và lưu tệp ảnh vào static/images/uploads/, trả về đường dẫn web '/static/images/uploads/...'."""
    if file_obj is None or not file_obj.filename:
        return None

    clean_name = secure_filename(file_obj.filename)
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_IMAGE_EXTENSIONS))
        raise ImageUploadError(f"Định dạng ảnh không hợp lệ. Chỉ chấp nhận: {allowed}.")

    upload_dir = base_dir / UPLOAD_REL_DIR
    upload_dir.mkdir(parents=True, exist_ok=True)

    unique_name = f"{prefix}_{uuid.uuid4().hex[:10]}{ext}"
    dest_path = upload_dir / unique_name
    file_obj.save(dest_path)
    return f"/static/images/uploads/{unique_name}"


def resolve_image_url(hinh_anh: Any) -> str:
    """Chuẩn hóa cột HinhAnh trong SQL Server thành URL hiển thị hợp lệ (fallback ảnh mặc định)."""
    fallback = url_for("static", filename="images/food-placeholder.svg")
    if not hinh_anh or not isinstance(hinh_anh, str):
        return fallback

    path = hinh_anh.strip()
    if not path:
        return fallback

    if path.startswith(("http://", "https://", "/static/")):
        return path

    # Dữ liệu mẫu trong Jollibee_CSDL.sql lưu dạng '/images/sp01.jpg' hoặc '/images/cb01.jpg'
    if path.startswith("/images/"):
        return url_for("static", filename=path.lstrip("/"))

    if path.startswith("images/"):
        return url_for("static", filename=path)

    return url_for("static", filename=f"images/{path.lstrip('/')}")
