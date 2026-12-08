"""Controller công khai: Trang chủ, Thực đơn, Giỏ hàng, Đặt hàng, Tra cứu, Thành viên & Phản hồi."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from config import FEEDBACK_CHANNELS, FEEDBACK_TYPES, SERVICE_TYPES
from models import auth_model, customer_model, menu_model, order_model
from utils.db import AppDBError

public_bp = Blueprint("public", __name__)


def _get_cart() -> list[dict[str, Any]]:
    cart = session.get("cart")
    if not isinstance(cart, list):
        cart = []
        session["cart"] = cart
    return cart


def _save_cart(cart: list[dict[str, Any]]) -> None:
    session["cart"] = cart
    session.modified = True


def _cart_totals(cart: list[dict[str, Any]]) -> tuple[int, int]:
    total_qty = sum(int(i["SoLuong"]) for i in cart)
    total_amt = sum(int(i["SoLuong"]) * int(i["DonGia"]) for i in cart)
    return total_qty, total_amt


@public_bp.route("/")
def home():
    try:
        categories = menu_model.list_categories()
        products = menu_model.list_products(only_active=True)[:8]
        combos = menu_model.list_combos(only_active=True)[:6]
        promotions = menu_model.list_promotions(only_active=True)
    except AppDBError as exc:
        flash(exc.message, "danger")
        categories, products, combos, promotions = [], [], [], []
    return render_template(
        "public/home.html",
        categories=categories,
        products=products,
        combos=combos,
        promotions=promotions,
    )


@public_bp.route("/menu")
def menu():
    search = (request.args.get("q") or "").strip()
    cat_raw = request.args.get("category") or ""
    category_id = int(cat_raw) if cat_raw.isdigit() else None
    sort = request.args.get("sort") or ""
    tab = request.args.get("tab") or "all"

    try:
        categories = menu_model.list_categories()
        products = menu_model.list_products(search=search, category_id=category_id, sort=sort, only_active=True)
        combos = menu_model.list_combos(search=search, only_active=True) if not category_id else []
        promotions = menu_model.list_promotions(only_active=True)
    except AppDBError as exc:
        flash(exc.message, "danger")
        categories, products, combos, promotions = [], [], [], []

    return render_template(
        "public/menu.html",
        categories=categories,
        products=products,
        combos=combos,
        promotions=promotions,
        search=search,
        category_id=category_id,
        sort=sort,
        tab=tab,
    )


@public_bp.route("/menu/product/<int:sp_id>")
def product_detail(sp_id: int):
    try:
        item = menu_model.get_product(sp_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.menu"))
    if not item or item["TrangThai"] != "Đang bán":
        flash("Sản phẩm không tồn tại hoặc đã ngừng bán.", "warning")
        return redirect(url_for("public.menu"))
    return render_template("public/item_detail.html", item=item, kind="product")


@public_bp.route("/menu/combo/<int:combo_id>")
def combo_detail(combo_id: int):
    try:
        item = menu_model.get_combo(combo_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.menu"))
    if not item or item["TrangThai"] != "Đang bán":
        flash("Combo không tồn tại hoặc đã ngừng bán.", "warning")
        return redirect(url_for("public.menu"))
    return render_template("public/item_detail.html", item=item, kind="combo")


# --- Giỏ hàng & Đặt hàng trực tuyến ---


@public_bp.route("/cart")
def cart_view():
    cart = _get_cart()
    total_qty, total_amt = _cart_totals(cart)
    return render_template(
        "public/cart.html",
        cart=cart,
        total_qty=total_qty,
        total_amt=total_amt,
        service_types=SERVICE_TYPES,
    )


@public_bp.route("/cart/add", methods=["POST"])
def cart_add():
    kind = request.form.get("kind") or "product"
    item_id_raw = request.form.get("item_id") or ""
    qty_raw = request.form.get("so_luong") or "1"
    note = (request.form.get("ghi_chu") or "").strip()[:255]

    if not item_id_raw.isdigit() or not qty_raw.isdigit() or int(qty_raw) <= 0:
        flash("Số lượng đặt món phải lớn hơn 0.", "danger")
        return redirect(request.referrer or url_for("public.menu"))

    item_id = int(item_id_raw)
    qty = int(qty_raw)
    try:
        if kind == "combo":
            obj = menu_model.get_combo(item_id)
            if not obj or obj["TrangThai"] != "Đang bán":
                flash("Combo này đã ngừng bán, không thể thêm vào giỏ.", "danger")
                return redirect(request.referrer or url_for("public.menu"))
            key = f"combo:{item_id}:{note}"
            entry = {
                "Key": key,
                "Kind": "combo",
                "MaSP": None,
                "MaCombo": item_id,
                "TenMon": obj["TenCombo"],
                "DonGia": int(obj["GiaCombo"]),
                "SoLuong": qty,
                "GhiChuMon": note,
            }
        else:
            obj = menu_model.get_product(item_id)
            if not obj or obj["TrangThai"] != "Đang bán":
                flash("Sản phẩm này đã ngừng bán, không thể thêm vào giỏ.", "danger")
                return redirect(request.referrer or url_for("public.menu"))
            key = f"sp:{item_id}:{note}"
            entry = {
                "Key": key,
                "Kind": "product",
                "MaSP": item_id,
                "MaCombo": None,
                "TenMon": obj["TenSP"],
                "DonGia": int(obj["DonGia"]),
                "SoLuong": qty,
                "GhiChuMon": note,
            }
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(request.referrer or url_for("public.menu"))

    cart = _get_cart()
    for existing in cart:
        if existing["Key"] == entry["Key"]:
            existing["SoLuong"] = int(existing["SoLuong"]) + qty
            break
    else:
        cart.append(entry)
    _save_cart(cart)
    flash(f"Đã thêm {qty} × {entry['TenMon']} vào giỏ hàng.", "success")
    return redirect(request.referrer or url_for("public.menu"))


@public_bp.route("/cart/update", methods=["POST"])
def cart_update():
    key = request.form.get("key") or ""
    qty_raw = request.form.get("so_luong") or "0"
    note = (request.form.get("ghi_chu") or "").strip()[:255]
    cart = _get_cart()
    try:
        qty = int(qty_raw)
    except ValueError:
        qty = 0

    new_cart = []
    for item in cart:
        if item["Key"] == key:
            if qty > 0:
                item["SoLuong"] = qty
                item["GhiChuMon"] = note
                new_cart.append(item)
        else:
            new_cart.append(item)
    _save_cart(new_cart)
    flash("Đã cập nhật giỏ hàng.", "info")
    return redirect(url_for("public.cart_view"))


@public_bp.route("/cart/remove", methods=["POST"])
def cart_remove():
    key = request.form.get("key") or ""
    cart = [i for i in _get_cart() if i["Key"] != key]
    _save_cart(cart)
    flash("Đã xóa món khỏi giỏ hàng.", "info")
    return redirect(url_for("public.cart_view"))


@public_bp.route("/cart/clear", methods=["POST"])
def cart_clear():
    _save_cart([])
    flash("Đã làm trống giỏ hàng.", "info")
    return redirect(url_for("public.cart_view"))


@public_bp.route("/orders", methods=["POST"])
def create_online_order():
    """Đặt hàng công khai trên website — gọi dbo.sp_TaoDonHang (TVP_ChiTietDon)."""
    cart = _get_cart()
    if not cart:
        flash("Giỏ hàng đang trống. Vui lòng chọn món trước khi đặt hàng.", "warning")
        return redirect(url_for("public.menu"))

    loai_phuc_vu = request.form.get("loai_phuc_vu") or "Mang đi"
    so_ban_raw = (request.form.get("so_ban") or "").strip()
    ghi_chu = (request.form.get("ghi_chu") or "").strip()
    sdt_khach = (request.form.get("sdt_khach") or "").strip()
    ten_khach = (request.form.get("ten_khach") or "").strip()

    so_ban = int(so_ban_raw) if so_ban_raw.isdigit() else None
    so_thu_tu = None
    delivery_info = None

    try:
        if loai_phuc_vu == "Ăn tại quán" and not so_ban:
            flash("Đơn ăn tại quán bắt buộc nhập số bàn.", "danger")
            return redirect(url_for("public.cart_view"))

        if loai_phuc_vu == "Mang đi":
            so_thu_tu = order_model.next_takeaway_number()

        if loai_phuc_vu == "Giao hàng tận nơi":
            ten_nhan = (request.form.get("ten_nguoi_nhan") or ten_khach).strip()
            sdt_nhan = (request.form.get("sdt_nhan") or sdt_khach).strip()
            dia_chi = (request.form.get("dia_chi_giao") or "").strip()
            ghi_chu_duong = (request.form.get("ghi_chu_duong_di") or "").strip()
            if not (ten_nhan and sdt_nhan and dia_chi):
                flash("Đơn giao hàng tận nơi cần đủ tên người nhận, số điện thoại và địa chỉ.", "danger")
                return redirect(url_for("public.cart_view"))
            delivery_info = {
                "TenNguoiNhan": ten_nhan,
                "SoDienThoaiNhan": sdt_nhan,
                "DiaChiGiao": dia_chi,
                "GhiChuDuongDi": ghi_chu_duong,
                "PhiGiaoHang": 15000,
                "ThoiGianHenGiao": None,
            }

        # Gắn khách hàng nếu có SĐT đã đăng ký hoặc đăng ký mới khi khách cung cấp tên + SĐT
        ma_kh = None
        if sdt_khach:
            kh = customer_model.find_customer_by_phone(sdt_khach)
            if kh:
                ma_kh = int(kh["MaKhachHang"])
            elif ten_khach:
                ma_kh = customer_model.register_customer_and_card(
                    ho_ten=ten_khach,
                    sdt=sdt_khach,
                    dia_chi=delivery_info["DiaChiGiao"] if delivery_info else None,
                    ghi_chu_duong=delivery_info.get("GhiChuDuongDi") if delivery_info else None,
                )

        ma_kenh = order_model.get_channel_id_by_name("Website")
        ma_nv = auth_model.get_default_online_cashier_id()
        ma_don = order_model.create_order_via_sp(
            ma_khach_hang=ma_kh,
            ma_nhan_vien=ma_nv,
            ma_kenh=ma_kenh,
            loai_phuc_vu=loai_phuc_vu,
            items=cart,
            so_ban=so_ban,
            so_thu_tu_mang_di=so_thu_tu,
            ghi_chu=ghi_chu,
            delivery_info=delivery_info,
        )
        _save_cart([])
        flash(f"Đặt hàng thành công! Mã đơn của bạn là #{ma_don} (trạng thái: Chờ xác nhận).", "success")
        return redirect(url_for("public.track_order", q=str(ma_don)))
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.cart_view"))


# --- Tra cứu đơn hàng công khai ---


@public_bp.route("/track", methods=["GET", "POST"])
def track_order():
    keyword = (request.form.get("q") if request.method == "POST" else request.args.get("q")) or ""
    keyword = keyword.strip()
    orders: list[dict[str, Any]] = []
    searched = bool(keyword)
    if searched:
        try:
            orders = order_model.track_orders_public(keyword)
        except AppDBError as exc:
            flash(exc.message, "danger")
    return render_template("public/track_order.html", keyword=keyword, orders=orders, searched=searched)


# --- Thành viên, Sổ địa chỉ & Điểm tích lũy ---


@public_bp.route("/member", methods=["GET", "POST"])
def member_portal():
    phone = (request.form.get("phone") if request.method == "POST" else request.args.get("phone")) or ""
    phone = phone.strip()
    profile = None
    tiers: list[dict[str, Any]] = []
    try:
        tiers = customer_model.list_tiers()
        if phone:
            profile = customer_model.get_customer_profile(phone)
            if not profile:
                flash(f"Không tìm thấy khách hàng với số điện thoại {phone}. Bạn có thể đăng ký mới bên dưới.", "warning")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return render_template("public/member.html", phone=phone, profile=profile, tiers=tiers)


@public_bp.route("/member/register", methods=["POST"])
def member_register():
    ho_ten = (request.form.get("ho_ten") or "").strip()
    sdt = (request.form.get("sdt") or "").strip()
    email = (request.form.get("email") or "").strip()
    dia_chi = (request.form.get("dia_chi") or "").strip()
    ghi_chu = (request.form.get("ghi_chu_duong") or "").strip()

    if not ho_ten or not sdt:
        flash("Vui lòng nhập đầy đủ họ tên và số điện thoại.", "danger")
        return redirect(url_for("public.member_portal"))

    try:
        customer_model.register_customer_and_card(ho_ten, sdt, email or None, dia_chi or None, ghi_chu or None)
        flash("Đăng ký thành viên thành công! Thẻ thành viên hạng Thường đã được kích hoạt.", "success")
        return redirect(url_for("public.member_portal", phone=sdt))
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.member_portal"))


@public_bp.route("/member/address", methods=["POST"])
def member_add_address():
    ma_kh_raw = request.form.get("ma_khach_hang") or ""
    phone = (request.form.get("phone") or "").strip()
    ten_nhan = (request.form.get("ten_nguoi_nhan") or "").strip()
    sdt_nhan = (request.form.get("sdt_nhan") or "").strip()
    dia_chi = (request.form.get("dia_chi") or "").strip()
    ghi_chu = (request.form.get("ghi_chu") or "").strip()
    la_mac_dinh = request.form.get("la_mac_dinh") == "1"

    if not ma_kh_raw.isdigit() or not ten_nhan or not sdt_nhan or not dia_chi:
        flash("Vui lòng nhập đầy đủ thông tin địa chỉ giao hàng.", "danger")
        return redirect(url_for("public.member_portal", phone=phone))

    try:
        customer_model.add_customer_address(int(ma_kh_raw), ten_nhan, sdt_nhan, dia_chi, ghi_chu or None, la_mac_dinh)
        flash("Đã thêm địa chỉ giao hàng mới.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("public.member_portal", phone=phone))


# --- Gửi phản hồi công khai ---


@public_bp.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        sdt = (request.form.get("sdt") or "").strip()
        ma_don_raw = (request.form.get("ma_don_hang") or "").strip()
        kenh = request.form.get("kenh_tiep_nhan") or "Hotline"
        loai = request.form.get("loai_phan_hoi") or "Góp ý"
        noi_dung = (request.form.get("noi_dung") or "").strip()

        if not noi_dung:
            flash("Vui lòng nhập nội dung góp ý, đánh giá hoặc khiếu nại.", "danger")
            return redirect(url_for("public.feedback"))

        try:
            ma_kh = None
            if sdt:
                kh = customer_model.find_customer_by_phone(sdt)
                if kh:
                    ma_kh = int(kh["MaKhachHang"])
            ma_don = int(ma_don_raw) if ma_don_raw.isdigit() else None
            ma_ph = customer_model.create_feedback(ma_kh, ma_don, kenh, loai, noi_dung)
            flash(f"Cảm ơn bạn! Phản hồi #{ma_ph} đã được ghi nhận và chuyển tới quản lý chi nhánh.", "success")
            return redirect(url_for("public.feedback"))
        except AppDBError as exc:
            flash(exc.message, "danger")

    return render_template(
        "public/feedback.html",
        channels=FEEDBACK_CHANNELS,
        types=FEEDBACK_TYPES,
    )
