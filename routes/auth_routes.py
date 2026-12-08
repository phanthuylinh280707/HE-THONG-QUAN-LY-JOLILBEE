"""Controller xác thực đăng nhập, đăng xuất và hồ sơ cá nhân nhân viên."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from config import ROLE_SECURITY
from models import auth_model
from utils.auth import current_user, default_landing_url, hash_password, login_required, verify_password
from utils.db import AppDBError

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(default_landing_url(current_user()["TenChucVu"]))

    username_val = ""
    if request.method == "POST":
        username_val = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if not username_val or not password:
            flash("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.", "danger")
            return render_template("auth/login.html", username=username_val), 400

        try:
            emp = auth_model.find_employee_for_login(username_val)
        except AppDBError as exc:
            flash(exc.message, "danger")
            return render_template("auth/login.html", username=username_val), 500

        if not emp or not verify_password(password, emp["MatKhau"]):
            flash("Tên đăng nhập hoặc mật khẩu không đúng.", "danger")
            return render_template("auth/login.html", username=username_val), 401

        if emp["TrangThai"] != "Đang làm việc":
            flash("Tài khoản nhân viên đã ngừng làm việc, không thể đăng nhập.", "danger")
            return render_template("auth/login.html", username=username_val), 403

        if emp["TenChucVu"] == ROLE_SECURITY:
            flash("Chức vụ Bảo vệ không có quyền thao tác nghiệp vụ trên hệ thống.", "warning")
            return render_template("auth/login.html", username=username_val), 403

        # Lưu phiên an toàn (tuyệt đối không lưu MatKhau trong session)
        session.clear()
        session.permanent = True
        session["user"] = {
            "MaNhanVien": int(emp["MaNhanVien"]),
            "HoTen": emp["HoTen"],
            "TenDangNhap": emp["TenDangNhap"],
            "MaChucVu": int(emp["MaChucVu"]),
            "TenChucVu": emp["TenChucVu"],
            "MoTaQuyen": emp["MoTaQuyen"],
        }
        flash(f"Xin chào {emp['HoTen']} ({emp['TenChucVu']})!", "success")

        next_url = request.args.get("next") or request.form.get("next") or ""
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(default_landing_url(emp["TenChucVu"]))

    return render_template("auth/login.html", username=username_val)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.pop("user", None)
    flash("Đã đăng xuất khỏi hệ thống.", "info")
    return redirect(url_for("public.home"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    emp_id = int(user["MaNhanVien"])
    if request.method == "POST":
        old_pw = request.form.get("old_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""

        if len(new_pw) < 6:
            flash("Mật khẩu mới phải có ít nhất 6 ký tự.", "danger")
        elif new_pw != confirm_pw:
            flash("Xác nhận mật khẩu mới không khớp.", "danger")
        else:
            try:
                stored_hash = auth_model.get_employee_password_hash(emp_id)
                if not stored_hash or not verify_password(old_pw, stored_hash):
                    flash("Mật khẩu hiện tại không chính xác.", "danger")
                else:
                    auth_model.update_employee_password(emp_id, hash_password(new_pw))
                    flash("Đổi mật khẩu thành công (đã mã hóa bằng bcrypt).", "success")
                    return redirect(url_for("auth.profile"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    detail = None
    try:
        detail = auth_model.get_employee_by_id(emp_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
    return render_template("auth/profile.html", detail=detail)
