"""Controller quản trị: Sản phẩm, Combo, Khuyến mãi, Nhân sự, Ca làm việc, Bàn giao ca & Phản hồi."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, url_for

from config import (
    FEEDBACK_CHANNELS,
    FEEDBACK_STATUSES,
    FEEDBACK_TYPES,
    PROMO_STATUSES,
    PROMO_TYPES,
    PROMO_UNITS,
    ROLE_CASHIER,
    ROLE_MANAGER,
)
from models import auth_model, customer_model, menu_model, payroll_model
from utils.auth import current_user, hash_password, role_required
from utils.db import AppDBError
from utils.exporters import build_weekly_schedule_excel
from utils.uploads import ImageUploadError, save_uploaded_image

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# --- 18. Quản lý loại sản phẩm & sản phẩm ---


@admin_bp.route("/products", methods=["GET", "POST"])
@role_required(ROLE_MANAGER)
def products():
    if request.method == "POST":
        ten_sp = (request.form.get("ten_sp") or "").strip()
        ma_loai_raw = request.form.get("ma_loai_sp") or ""
        dvt = (request.form.get("don_vi_tinh") or "").strip()
        gia_raw = (request.form.get("don_gia") or "0").strip()
        mo_ta = (request.form.get("mo_ta") or "").strip()
        hinh_anh = (request.form.get("hinh_anh") or "").strip()

        if not ten_sp or not ma_loai_raw.isdigit() or not dvt or not gia_raw.isdigit():
            flash("Vui lòng nhập đầy đủ thông tin sản phẩm hợp lệ.", "danger")
        else:
            try:
                uploaded = save_uploaded_image(
                    request.files.get("image_file"),
                    Path(current_app.config["UPLOAD_BASE_DIR"]),
                    prefix="sp",
                )
                if uploaded:
                    hinh_anh = uploaded
                menu_model.create_product(ten_sp, int(ma_loai_raw), dvt, int(gia_raw), mo_ta, hinh_anh)
                flash(f"Đã thêm sản phẩm '{ten_sp}'.", "success")
                return redirect(url_for("admin.products"))
            except (AppDBError, ImageUploadError) as exc:
                flash(str(exc), "danger")

    try:
        categories = menu_model.list_categories()
        product_list = menu_model.list_products(only_active=False)
    except AppDBError as exc:
        flash(exc.message, "danger")
        categories, product_list = [], []
    return render_template("admin/products.html", categories=categories, products=product_list)


@admin_bp.route("/categories", methods=["POST"])
@role_required(ROLE_MANAGER)
def create_category():
    ten = (request.form.get("ten_loai_sp") or "").strip()
    mo_ta = (request.form.get("mo_ta") or "").strip()
    if not ten:
        flash("Tên loại sản phẩm không được để trống.", "danger")
    else:
        try:
            menu_model.create_category(ten, mo_ta)
            flash(f"Đã thêm loại sản phẩm '{ten}'.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("admin.products"))


@admin_bp.route("/products/<int:sp_id>/update", methods=["POST"])
@role_required(ROLE_MANAGER)
def update_product(sp_id: int):
    ten_sp = (request.form.get("ten_sp") or "").strip()
    ma_loai_raw = request.form.get("ma_loai_sp") or ""
    dvt = (request.form.get("don_vi_tinh") or "").strip()
    gia_raw = (request.form.get("don_gia") or "0").strip()
    mo_ta = (request.form.get("mo_ta") or "").strip()
    hinh_anh = (request.form.get("hinh_anh") or "").strip()
    if not ten_sp or not ma_loai_raw.isdigit() or not dvt or not gia_raw.isdigit():
        flash("Thông tin cập nhật sản phẩm không hợp lệ.", "danger")
    else:
        try:
            uploaded = save_uploaded_image(
                request.files.get("image_file"),
                Path(current_app.config["UPLOAD_BASE_DIR"]),
                prefix=f"sp{sp_id}",
            )
            if uploaded:
                hinh_anh = uploaded
            menu_model.update_product(sp_id, ten_sp, int(ma_loai_raw), dvt, int(gia_raw), mo_ta, hinh_anh)
            flash("Đã cập nhật sản phẩm & hình ảnh (đơn giá các hóa đơn lịch sử vẫn được bảo toàn).", "success")
        except (AppDBError, ImageUploadError) as exc:
            flash(str(exc), "danger")
    return redirect(url_for("admin.products"))


@admin_bp.route("/products/<int:sp_id>/toggle", methods=["POST"])
@role_required(ROLE_MANAGER)
def toggle_product(sp_id: int):
    try:
        menu_model.toggle_product_status(sp_id)
        flash("Đã cập nhật trạng thái kinh doanh của sản phẩm.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.products"))


@admin_bp.route("/products/quick-image", methods=["POST"])
@role_required(ROLE_MANAGER)
def quick_update_product_image():
    """Cập nhật nhanh hình ảnh món ăn từ banner (tải tệp ảnh hoặc dán đường dẫn)."""
    sp_id_raw = (request.form.get("sp_id") or "").strip()
    hinh_anh = (request.form.get("hinh_anh") or "").strip()
    next_url = (request.form.get("next") or "").strip()
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = url_for("admin.products")

    if not sp_id_raw.isdigit():
        flash("Vui lòng chọn món ăn cần cập nhật hình ảnh.", "danger")
        return redirect(next_url)

    sp_id = int(sp_id_raw)
    try:
        uploaded = save_uploaded_image(
            request.files.get("image_file"),
            Path(current_app.config["UPLOAD_BASE_DIR"]),
            prefix=f"sp{sp_id}",
        )
        if uploaded:
            hinh_anh = uploaded
        if not hinh_anh:
            flash("Vui lòng chọn tệp ảnh từ máy tính hoặc nhập đường dẫn ảnh.", "danger")
            return redirect(next_url)

        updated = menu_model.update_product_image(sp_id, hinh_anh)
        if updated == 0:
            flash("Không tìm thấy món ăn để cập nhật hình ảnh.", "warning")
        else:
            flash(f"Đã cập nhật hình ảnh cho món #{sp_id} thành công.", "success")
    except (AppDBError, ImageUploadError) as exc:
        flash(str(exc), "danger")

    return redirect(next_url)


# --- 19. Quản lý Combo ---


@admin_bp.route("/combos", methods=["GET", "POST"])
@role_required(ROLE_MANAGER)
def combos():
    if request.method == "POST":
        ten_cb = (request.form.get("ten_combo") or "").strip()
        gia_raw = (request.form.get("gia_combo") or "0").strip()
        mo_ta = (request.form.get("mo_ta") or "").strip()
        hinh_anh = (request.form.get("hinh_anh") or "").strip()

        sp_ids = request.form.getlist("sp_id[]")
        sp_qtys = request.form.getlist("sp_qty[]")
        items: list[tuple[int, int]] = []
        seen: set[int] = set()
        for i in range(len(sp_ids)):
            if sp_ids[i].isdigit() and i < len(sp_qtys) and sp_qtys[i].isdigit() and int(sp_qtys[i]) > 0:
                sp_id = int(sp_ids[i])
                if sp_id not in seen:
                    seen.add(sp_id)
                    items.append((sp_id, int(sp_qtys[i])))

        if not ten_cb or not gia_raw.isdigit() or not items:
            flash("Vui lòng nhập tên combo, giá hợp lệ và ít nhất 1 sản phẩm cấu thành.", "danger")
        else:
            try:
                uploaded = save_uploaded_image(
                    request.files.get("image_file"),
                    Path(current_app.config["UPLOAD_BASE_DIR"]),
                    prefix="cb",
                )
                if uploaded:
                    hinh_anh = uploaded
                menu_model.create_combo(ten_cb, int(gia_raw), mo_ta, hinh_anh, items)
                flash(f"Đã tạo combo '{ten_cb}'.", "success")
                return redirect(url_for("admin.combos"))
            except (AppDBError, ImageUploadError) as exc:
                flash(str(exc), "danger")

    try:
        combo_list = menu_model.list_combos(only_active=False)
        products = menu_model.list_products(only_active=False)
    except AppDBError as exc:
        flash(exc.message, "danger")
        combo_list, products = [], []
    return render_template("admin/combos.html", combos=combo_list, products=products)


@admin_bp.route("/combos/<int:combo_id>/update", methods=["POST"])
@role_required(ROLE_MANAGER)
def update_combo(combo_id: int):
    ten_cb = (request.form.get("ten_combo") or "").strip()
    gia_raw = (request.form.get("gia_combo") or "0").strip()
    mo_ta = (request.form.get("mo_ta") or "").strip()
    hinh_anh = (request.form.get("hinh_anh") or "").strip()
    if not ten_cb or not gia_raw.isdigit():
        flash("Thông tin cập nhật combo không hợp lệ.", "danger")
    else:
        try:
            uploaded = save_uploaded_image(
                request.files.get("image_file"),
                Path(current_app.config["UPLOAD_BASE_DIR"]),
                prefix=f"cb{combo_id}",
            )
            if uploaded:
                hinh_anh = uploaded
            menu_model.update_combo(combo_id, ten_cb, int(gia_raw), mo_ta, hinh_anh)
            flash("Đã cập nhật thông tin & hình ảnh combo.", "success")
        except (AppDBError, ImageUploadError) as exc:
            flash(str(exc), "danger")
    return redirect(url_for("admin.combos"))


@admin_bp.route("/combos/<int:combo_id>/toggle", methods=["POST"])
@role_required(ROLE_MANAGER)
def toggle_combo(combo_id: int):
    try:
        menu_model.toggle_combo_status(combo_id)
        flash("Đã cập nhật trạng thái kinh doanh của combo.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.combos"))


# --- 20. Quản lý & duyệt khuyến mãi ---


@admin_bp.route("/promotions", methods=["GET", "POST"])
@role_required(ROLE_MANAGER)
def promotions():
    user = current_user()
    if request.method == "POST":
        ma_code = (request.form.get("ma_code") or "").strip().upper()
        ten_km = (request.form.get("ten_km") or "").strip()
        loai_km = request.form.get("loai_km") or PROMO_TYPES[0]
        muc_raw = (request.form.get("muc_uu_dai") or "0").strip()
        don_vi = request.form.get("don_vi_uu_dai") or "%"
        min_raw = (request.form.get("gia_tri_toi_thieu") or "").strip()
        max_raw = (request.form.get("giam_toi_da") or "").strip()
        ngay_bd = request.form.get("ngay_bat_dau") or ""
        ngay_kt = request.form.get("ngay_ket_thuc") or ""
        trang_thai = request.form.get("trang_thai") or "Đang diễn ra"

        try:
            muc = float(muc_raw)
            gia_tri_min = int(min_raw) if min_raw.isdigit() else None
            giam_toi_da = int(max_raw) if max_raw.isdigit() else None
            if not ten_km or not ngay_bd or not ngay_kt:
                flash("Vui lòng nhập đầy đủ tên khuyến mãi và khoảng thời gian áp dụng.", "danger")
            else:
                menu_model.create_promotion(
                    ten_km,
                    loai_km,
                    muc,
                    don_vi,
                    gia_tri_min,
                    ngay_bd,
                    ngay_kt,
                    int(user["MaNhanVien"]),
                    trang_thai,
                    giam_toi_da=giam_toi_da,
                    ma_code=ma_code or None,
                )
                flash(f"Đã tạo và duyệt chương trình khuyến mãi '{ma_code or ten_km}'.", "success")
                return redirect(url_for("admin.promotions"))
        except ValueError:
            flash("Mức ưu đãi phải là số hợp lệ.", "danger")
        except AppDBError as exc:
            flash(exc.message, "danger")

    try:
        promo_list = menu_model.list_promotions(only_active=False)
        products = menu_model.list_products(only_active=True)
        combos = menu_model.list_combos(only_active=True)
    except AppDBError as exc:
        flash(exc.message, "danger")
        promo_list, products, combos = [], [], []
    return render_template(
        "admin/promotions.html",
        promotions=promo_list,
        products=products,
        combos=combos,
        promo_types=PROMO_TYPES,
        promo_units=PROMO_UNITS,
        promo_statuses=PROMO_STATUSES,
    )


@admin_bp.route("/promotions/<int:km_id>/status", methods=["POST"])
@role_required(ROLE_MANAGER)
def promotion_status(km_id: int):
    status = request.form.get("trang_thai") or ""
    if status not in PROMO_STATUSES:
        flash("Trạng thái khuyến mãi không hợp lệ.", "danger")
    else:
        try:
            menu_model.update_promotion_status(km_id, status)
            flash("Đã cập nhật trạng thái chương trình khuyến mãi.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("admin.promotions"))


@admin_bp.route("/promotions/<int:km_id>/cap", methods=["POST"])
@role_required(ROLE_MANAGER)
def promotion_update_cap(km_id: int):
    max_raw = (request.form.get("giam_toi_da") or "").strip()
    if max_raw and not max_raw.isdigit():
        flash("Mức giảm tối đa phải là số nguyên không âm (hoặc để trống nếu không giới hạn).", "danger")
        return redirect(url_for("admin.promotions"))
    giam_toi_da = int(max_raw) if max_raw else None
    try:
        menu_model.update_promotion_max_discount(km_id, giam_toi_da)
        flash("Đã cập nhật trần giảm tối đa cho khuyến mãi.", "success")
    except (AppDBError, ValueError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.promotions"))


@admin_bp.route("/promotions/<int:km_id>/items", methods=["POST"])
@role_required(ROLE_MANAGER)
def promotion_add_item(km_id: int):
    kind = request.form.get("kind") or "sp"
    target_raw = request.form.get("target_id") or ""
    la_qua_tang = request.form.get("la_qua_tang") == "1"
    if not target_raw.isdigit():
        flash("Vui lòng chọn sản phẩm hoặc combo.", "danger")
    else:
        try:
            menu_model.add_promotion_item(
                km_id,
                int(target_raw) if kind == "sp" else None,
                int(target_raw) if kind == "combo" else None,
                la_qua_tang,
            )
            flash("Đã thêm phạm vi sản phẩm/combo cho khuyến mãi.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("admin.promotions"))


@admin_bp.route("/promotions/items/<int:ctkm_id>/delete", methods=["POST"])
@role_required(ROLE_MANAGER)
def promotion_remove_item(ctkm_id: int):
    try:
        menu_model.remove_promotion_item(ctkm_id)
        flash("Đã gỡ đối tượng khỏi chương trình khuyến mãi.", "info")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.promotions"))


# --- 9. Quản lý nhân viên & chức vụ ---


@admin_bp.route("/staff", methods=["GET", "POST"])
@role_required(ROLE_MANAGER)
def staff():
    if request.method == "POST":
        ho_ten = (request.form.get("ho_ten") or "").strip()
        ngay_sinh = request.form.get("ngay_sinh") or ""
        gioi_tinh = request.form.get("gioi_tinh") or "Nam"
        sdt = (request.form.get("sdt") or "").strip()
        dia_chi = (request.form.get("dia_chi") or "").strip()
        cccd = (request.form.get("so_cccd") or "").strip()
        ngay_vao_lam = request.form.get("ngay_vao_lam") or ""
        ma_cv_raw = request.form.get("ma_chuc_vu") or ""
        username = (request.form.get("ten_dang_nhap") or "").strip()
        password = request.form.get("mat_khau") or ""

        if not all([ho_ten, ngay_sinh, sdt, dia_chi, cccd, ngay_vao_lam, username]) or not ma_cv_raw.isdigit() or len(password) < 6:
            flash("Vui lòng nhập đầy đủ hồ sơ nhân viên và mật khẩu từ 6 ký tự trở lên.", "danger")
        elif len(cccd) != 12 or not cccd.isdigit():
            flash("Số CCCD phải gồm đúng 12 chữ số.", "danger")
        else:
            try:
                auth_model.create_employee(
                    ho_ten, ngay_sinh, gioi_tinh, sdt, dia_chi, cccd, ngay_vao_lam,
                    int(ma_cv_raw), username, hash_password(password)
                )
                flash(f"Đã thêm nhân viên '{ho_ten}' (mật khẩu đã băm bằng bcrypt).", "success")
                return redirect(url_for("admin.staff"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        employees = auth_model.list_employees()
        roles = auth_model.list_roles()
    except AppDBError as exc:
        flash(exc.message, "danger")
        employees, roles = [], []
    return render_template("admin/staff.html", employees=employees, roles=roles)


@admin_bp.route("/staff/<int:emp_id>/update", methods=["POST"])
@role_required(ROLE_MANAGER)
def update_staff(emp_id: int):
    ho_ten = (request.form.get("ho_ten") or "").strip()
    sdt = (request.form.get("sdt") or "").strip()
    dia_chi = (request.form.get("dia_chi") or "").strip()
    ma_cv_raw = request.form.get("ma_chuc_vu") or ""
    if not ho_ten or not sdt or not dia_chi or not ma_cv_raw.isdigit():
        flash("Thông tin cập nhật nhân viên không hợp lệ.", "danger")
    else:
        try:
            auth_model.update_employee(emp_id, ho_ten, sdt, dia_chi, int(ma_cv_raw))
            flash("Đã cập nhật hồ sơ nhân viên.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("admin.staff"))


@admin_bp.route("/staff/<int:emp_id>/toggle", methods=["POST"])
@role_required(ROLE_MANAGER)
def toggle_staff(emp_id: int):
    if int(current_user()["MaNhanVien"]) == emp_id:
        flash("Không thể tự khóa tài khoản quản lý đang đăng nhập.", "warning")
        return redirect(url_for("admin.staff"))
    try:
        auth_model.toggle_employee_status(emp_id)
        flash("Đã cập nhật trạng thái làm việc của nhân viên.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.staff"))


# --- 10. Thời khóa biểu ca làm hằng tuần, Xin nghỉ/Thay ca, Xuất Excel & Bàn giao ca tự động ---


@admin_bp.route("/shifts", methods=["GET", "POST"])
@role_required(ROLE_MANAGER)
def shifts():
    week_start = (request.args.get("week_start") or "").strip() or None
    if request.method == "POST":
        ten_ca = (request.form.get("ten_ca") or "").strip()
        gio_bd = request.form.get("gio_bat_dau") or ""
        gio_kt = request.form.get("gio_ket_thuc") or ""
        if not ten_ca or not gio_bd or not gio_kt:
            flash("Vui lòng nhập tên ca và giờ bắt đầu/kết thúc.", "danger")
        else:
            try:
                auth_model.create_shift(ten_ca, gio_bd, gio_kt)
                flash(f"Đã thêm ca làm việc '{ten_ca}'.", "success")
                return redirect(url_for("admin.shifts", week_start=week_start))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        timetable = auth_model.get_weekly_timetable(week_start)
        live_overview = auth_model.get_live_shift_overview()
        employees = [e for e in auth_model.list_employees() if e["TrangThai"] == "Đang làm việc"]
    except AppDBError as exc:
        flash(exc.message, "danger")
        timetable = {
            "week": auth_model.get_week_bounds(week_start),
            "shifts": [],
            "grid": {},
            "rows": [],
            "staff_summary": [],
            "leave_records": [],
        }
        live_overview = {"current_shift": None, "current_team": [], "next_slot": None}
        employees = []

    return render_template(
        "admin/shifts.html",
        timetable=timetable,
        shifts=timetable["shifts"],
        week=timetable["week"],
        grid=timetable["grid"],
        staff_summary=timetable["staff_summary"],
        leave_records=timetable["leave_records"],
        live_overview=live_overview,
        employees=employees,
    )


@admin_bp.route("/shifts/generate-week", methods=["POST"])
@role_required(ROLE_MANAGER)
def generate_week_shifts():
    week_start = (request.form.get("week_start") or "").strip() or None
    try:
        added = auth_model.generate_weekly_schedule(week_start)
        if added > 0:
            flash(f"Đã tự động xếp {added} lượt phân công luân phiên đầy đủ các bộ phận cho cả tuần!", "success")
        else:
            flash("Tuần này đã được xếp đủ lịch ca làm cho tất cả bộ phận.", "info")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/assign", methods=["POST"])
@role_required(ROLE_MANAGER)
def assign_shift():
    ma_nv_raw = request.form.get("ma_nhan_vien") or ""
    ma_ca_raw = request.form.get("ma_ca") or ""
    ngay_lam = request.form.get("ngay_lam") or ""
    la_truong_ca = request.form.get("la_truong_ca") == "1"
    ghi_chu = (request.form.get("ghi_chu") or "").strip()
    week_start = (request.form.get("week_start") or "").strip() or None
    if not ma_nv_raw.isdigit() or not ma_ca_raw.isdigit() or not ngay_lam:
        flash("Vui lòng chọn nhân viên, ca làm và ngày làm việc.", "danger")
    else:
        try:
            auth_model.assign_shift(int(ma_nv_raw), int(ma_ca_raw), ngay_lam, la_truong_ca, ghi_chu=ghi_chu)
            flash("Đã thêm nhân viên vào lịch ca thành công.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/<int:pc_id>/leave", methods=["POST"])
@role_required(ROLE_MANAGER)
def mark_shift_leave(pc_id: int):
    ly_do = (request.form.get("ly_do_nghi") or "").strip() or "Xin nghỉ phép"
    sub_raw = (request.form.get("ma_nv_thay_the") or "").strip()
    ma_nv_thay = int(sub_raw) if sub_raw.isdigit() else None
    week_start = (request.form.get("week_start") or "").strip() or None
    try:
        res = auth_model.mark_leave_and_substitute(pc_id, ly_do, ma_nv_thay_the=ma_nv_thay)
        if res.get("sub_name"):
            flash(
                f"Đã cập nhật {res['orig_name']} xin nghỉ ({ly_do}) và tự động xếp {res['sub_name']} trực thay để ca làm không bị gián đoạn!",
                "success",
            )
        else:
            flash(f"Đã ghi nhận {res['orig_name']} xin nghỉ ({ly_do}). Bạn có thể xếp thêm người trực thay bất kỳ lúc nào.", "warning")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/<int:pc_id>/restore", methods=["POST"])
@role_required(ROLE_MANAGER)
def restore_shift(pc_id: int):
    week_start = (request.form.get("week_start") or "").strip() or None
    try:
        auth_model.restore_shift_assignment(pc_id)
        flash("Đã khôi phục nhân viên về trạng thái Đi làm.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/<int:pc_id>/delete", methods=["POST"])
@role_required(ROLE_MANAGER)
def delete_shift_assignment(pc_id: int):
    week_start = (request.form.get("week_start") or "").strip() or None
    try:
        auth_model.delete_shift_assignment(pc_id)
        flash("Đã xóa lượt phân công khỏi thời khóa biểu.", "info")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/<int:pc_id>/pay-type", methods=["POST"])
@role_required(ROLE_MANAGER)
def update_shift_pay_type(pc_id: int):
    loai_cong = (request.form.get("loai_cong") or "Ca thường").strip()
    week_start = (request.form.get("week_start") or "").strip() or None
    try:
        payroll_model.update_shift_pay_type(pc_id, loai_cong)
        flash(f"Đã cập nhật hệ số lương ca sang '{loai_cong}'.", "success")
    except (ValueError, AppDBError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/shifts/export/excel")
@role_required(ROLE_MANAGER)
def export_shifts_excel():
    week_start = (request.args.get("week_start") or "").strip() or None
    try:
        timetable = auth_model.get_weekly_timetable(week_start)
        stream = build_weekly_schedule_excel(timetable)
        filename = f"ThoiKhoaBieu_CaLam_Jollibee_{timetable['week']['week_start']}.xlsx"
        return send_file(
            stream,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("admin.shifts", week_start=week_start))


@admin_bp.route("/handovers", methods=["GET", "POST"])
@role_required(ROLE_MANAGER, ROLE_CASHIER)
def handovers():
    if request.method == "POST":
        ma_pc_raw = (request.form.get("ma_phan_cong") or "").strip()
        ma_nv_nhan_raw = (request.form.get("ma_nv_nhan") or "").strip()
        tien_dau_ca_raw = (request.form.get("tien_dau_ca") or "1000000").strip()
        tong_thu_raw = (request.form.get("tong_thu_he_thong") or "0").strip()
        tien_mat_raw = (request.form.get("tien_mat_thuc_te") or "0").strip()
        ma_pc_ke_raw = (request.form.get("ma_pc_ke_tiep") or "").strip()
        ghi_chu = (request.form.get("ghi_chu") or "").strip()

        if not ma_pc_raw.isdigit() or not ma_nv_nhan_raw.isdigit() or not tong_thu_raw.isdigit() or not tien_mat_raw.isdigit():
            flash("Dữ liệu biên bản bàn giao ca không hợp lệ.", "danger")
        else:
            tien_dau_ca = int(tien_dau_ca_raw) if tien_dau_ca_raw.isdigit() else 1000000
            ma_pc_ke = int(ma_pc_ke_raw) if ma_pc_ke_raw.isdigit() else None
            diff = int(tien_mat_raw) - int(tong_thu_raw)
            if diff != 0 and not ghi_chu:
                flash(
                    f"Tiền mặt thực tế đang chênh lệch {diff:+,} đ so với hệ thống. Vui lòng nhập lý do giải trình trước khi chốt biên bản.".replace(",", "."),
                    "warning",
                )
                return redirect(url_for("admin.handovers"))
            try:
                ma_bg = auth_model.create_handover(
                    int(ma_pc_raw),
                    int(ma_nv_nhan_raw),
                    int(tong_thu_raw),
                    int(tien_mat_raw),
                    ghi_chu or "Khớp quỹ tiền mặt 100%, đã bàn giao đủ cho ca kế tiếp",
                    tien_dau_ca=tien_dau_ca,
                    ma_pc_ke_tiep=ma_pc_ke,
                )
                flash(
                    f"Đã lập biên bản bàn giao ca #{ma_bg} thành công! Hệ thống đã tự động chuyển giao sang ca làm kế tiếp.",
                    "success",
                )
                return redirect(url_for("admin.handovers"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        handover_list = auth_model.list_handovers()
        open_assignments = auth_model.list_unhanded_assignments()
        live_overview = auth_model.get_live_shift_overview()
        employees = [e for e in auth_model.list_employees() if e["TrangThai"] == "Đang làm việc"]
    except AppDBError as exc:
        flash(exc.message, "danger")
        handover_list, open_assignments, employees = [], [], []
        live_overview = {"current_shift": None, "current_team": [], "next_slot": None, "current_rev": None}
    return render_template(
        "admin/handovers.html",
        handovers=handover_list,
        open_assignments=open_assignments,
        live_overview=live_overview,
        employees=employees,
    )


# --- 21. Tiếp nhận & xử lý phản hồi khách hàng ---


@admin_bp.route("/feedbacks", methods=["GET", "POST"])
@role_required(ROLE_MANAGER, ROLE_CASHIER)
def feedbacks():
    if request.method == "POST":
        sdt = (request.form.get("sdt") or "").strip()
        ma_don_raw = (request.form.get("ma_don_hang") or "").strip()
        kenh = request.form.get("kenh_tiep_nhan") or "Trực tiếp tại quầy"
        loai = request.form.get("loai_phan_hoi") or "Góp ý"
        noi_dung = (request.form.get("noi_dung") or "").strip()
        if not noi_dung:
            flash("Vui lòng nhập nội dung phản hồi.", "danger")
        else:
            try:
                ma_kh = None
                if sdt:
                    kh = customer_model.find_customer_by_phone(sdt)
                    if kh:
                        ma_kh = int(kh["MaKhachHang"])
                ma_don = int(ma_don_raw) if ma_don_raw.isdigit() else None
                customer_model.create_feedback(ma_kh, ma_don, kenh, loai, noi_dung)
                flash("Đã ghi nhận phản hồi khách hàng.", "success")
                return redirect(url_for("admin.feedbacks"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    status = request.args.get("status") or ""
    loai = request.args.get("loai") or ""
    try:
        fb_list = customer_model.list_feedbacks(status=status or None, loai=loai or None)
    except AppDBError as exc:
        flash(exc.message, "danger")
        fb_list = []
    return render_template(
        "admin/feedbacks.html",
        feedbacks=fb_list,
        channels=FEEDBACK_CHANNELS,
        types=FEEDBACK_TYPES,
        statuses=FEEDBACK_STATUSES,
        selected_status=status,
        selected_type=loai,
    )


@admin_bp.route("/feedbacks/<int:ph_id>/process", methods=["POST"])
@role_required(ROLE_MANAGER)
def process_feedback(ph_id: int):
    user = current_user()
    trang_thai = request.form.get("trang_thai") or "Đang xử lý"
    ket_qua = (request.form.get("ket_qua") or "").strip()
    try:
        customer_model.process_feedback(ph_id, int(user["MaNhanVien"]), trang_thai, ket_qua)
        flash(f"Đã cập nhật xử lý phản hồi #{ph_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.feedbacks"))


# --- 22. Quản lý Khách hàng, Thẻ thành viên & Lịch sử điểm ---


@admin_bp.route("/customers", methods=["GET", "POST"])
@role_required(ROLE_MANAGER, ROLE_CASHIER)
def customers():
    if request.method == "POST":
        ho_ten = (request.form.get("ho_ten") or "").strip()
        sdt = (request.form.get("sdt") or "").strip()
        email = (request.form.get("email") or "").strip() or None
        dia_chi = (request.form.get("dia_chi") or "").strip() or None
        if not ho_ten or not sdt:
            flash("Vui lòng nhập đầy đủ họ tên và số điện thoại khách hàng.", "danger")
        else:
            try:
                customer_model.register_customer_and_card(ho_ten, sdt, email, dia_chi)
                flash(f"Đã tạo khách hàng '{ho_ten}' và mở thẻ thành viên.", "success")
                return redirect(url_for("admin.customers"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    q = (request.args.get("q") or "").strip()
    try:
        customer_list = customer_model.list_customers(search=q or None)
        tiers = customer_model.list_tiers()
        point_logs = customer_model.list_recent_point_history(limit=30)
    except AppDBError as exc:
        flash(exc.message, "danger")
        customer_list, tiers, point_logs = [], [], []

    return render_template(
        "admin/customers.html",
        customers=customer_list,
        tiers=tiers,
        point_logs=point_logs,
        q=q,
    )


@admin_bp.route("/customers/cards/<int:card_id>/status", methods=["POST"])
@role_required(ROLE_MANAGER)
def update_card_status(card_id: int):
    trang_thai = (request.form.get("trang_thai") or "").strip()
    try:
        customer_model.update_card_status(card_id, trang_thai)
        flash(f"Đã cập nhật trạng thái thẻ #{card_id} sang '{trang_thai}'.", "success")
    except (AppDBError, ValueError) as exc:
        flash(getattr(exc, "message", str(exc)), "danger")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/customers/cards/<int:card_id>/points", methods=["POST"])
@role_required(ROLE_MANAGER)
def adjust_card_points(card_id: int):
    so_diem_raw = (request.form.get("so_diem") or "").strip()
    ly_do = (request.form.get("ly_do") or "Điều chỉnh").strip()
    try:
        so_diem = int(so_diem_raw)
        new_points = customer_model.adjust_member_points(card_id, so_diem, ly_do)
        flash(f"Đã cập nhật điểm thẻ #{card_id} ({so_diem:+d} điểm). Điểm hiện tại: {new_points}.", "success")
    except (AppDBError, ValueError) as exc:
        flash(getattr(exc, "message", str(exc)), "danger")
    return redirect(url_for("admin.customers"))


@admin_bp.route("/customers/review-tiers", methods=["POST"])
@role_required(ROLE_MANAGER)
def review_member_tiers():
    try:
        summary = customer_model.run_periodic_tier_review()
        total = summary["SoTheDaXet"]
        if total == 0:
            flash("Hiện chưa có thẻ thành viên nào đến kỳ xét hạng định kỳ (NgayXetHangTiepTheo).", "info")
        else:
            flash(
                f"Đã xét hạng định kỳ cho {total} thẻ: "
                f"{summary['SoTheHaHang']} hạ hạng, "
                f"{summary['SoTheNangHang']} nâng hạng, "
                f"{summary['SoTheGiuNguyen']} giữ nguyên.",
                "success",
            )
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("admin.customers"))
