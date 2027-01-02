"""Controller công khai: Trang chủ, Thực đơn, Giỏ hàng, Đặt hàng, Tra cứu, Thành viên & Phản hồi."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from config import DEFAULT_VAT_RATE, FEEDBACK_CHANNELS, FEEDBACK_TYPES, SERVICE_TYPES
from models import auth_model, billing_model, customer_model, menu_model, order_model, party_model, report_model, table_model
from utils.auth import current_user
from utils.chatbot import answer_customer_chat
from utils.db import AppDBError
from utils.party import (
    DEPOSIT_PAYMENT_METHODS,
    DEPOSIT_RATES,
    EVENT_TYPES,
    PARTY_NOTES_AND_RULES,
    PARTY_SERVICES,
    PARTY_TIME_SLOTS,
    VIP_ROOMS,
)
from utils.payment import (
    BANK_TRANSFER_INFO,
    CARD_BRANDS,
    CHECKOUT_PAYMENT_METHODS,
    EWALLET_PROVIDERS,
    build_ewallet_payment_info,
    build_payment_note,
    build_payment_reference,
    build_transfer_content,
    describe_payment_method,
    normalize_ewallet_provider,
    normalize_payment_method,
    validate_card_metadata,
)
from utils.promo import (
    POINT_REDEMPTION_PACKAGES,
    TIER_REDEMPTION_TIERS,
    available_redemption_packages,
    calculate_checkout_pricing,
    evaluate_invoice_promotions,
    resolve_promo_by_code_or_id,
    validate_redemption_request,
)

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
        all_active_products = menu_model.list_products(only_active=True)
        products = all_active_products[:8]
        combos = menu_model.list_combos(only_active=True)[:6]
        promotions = menu_model.list_promotions(only_active=True)
        tet_vouchers = [
            p for p in evaluate_invoice_promotions(menu_model.list_invoice_promotions(), 10**9)
            if not p["AutoLocked"]
        ]
        best_sellers = report_model.get_best_sellers(limit=4, only_active=True)
    except AppDBError as exc:
        flash(exc.message, "danger")
        categories, all_active_products, products, combos, promotions, tet_vouchers, best_sellers = [], [], [], [], [], [], []
    return render_template(
        "public/home.html",
        categories=categories,
        products=products,
        all_products=all_active_products,
        combos=combos,
        promotions=promotions,
        tet_vouchers=tet_vouchers,
        best_sellers=best_sellers,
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
        best_sellers = report_model.get_best_sellers(limit=6, only_active=True)
        best_seller_map = {int(b["MaSP"]): int(b["Hang"]) for b in best_sellers}
    except AppDBError as exc:
        flash(exc.message, "danger")
        categories, products, combos, promotions, best_sellers, best_seller_map = [], [], [], [], [], {}

    return render_template(
        "public/menu.html",
        categories=categories,
        products=products,
        combos=combos,
        promotions=promotions,
        best_sellers=best_sellers,
        best_seller_map=best_seller_map,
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
        categories = menu_model.list_categories()
        option_groups = menu_model.build_combo_option_groups(item) if item else []
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.menu"))
    if not item or item["TrangThai"] != "Đang bán":
        flash("Combo không tồn tại hoặc đã ngừng bán.", "warning")
        return redirect(url_for("public.menu"))
    return render_template(
        "public/item_detail.html",
        item=item,
        kind="combo",
        categories=categories,
        option_groups=option_groups,
    )


# --- Giỏ hàng & Đặt hàng trực tuyến ---


@public_bp.route("/cart")
def cart_view():
    cart = _get_cart()
    total_qty, total_amt = _cart_totals(cart)
    try:
        raw_promos = menu_model.list_invoice_promotions()
        invoice_promos = [
            p for p in evaluate_invoice_promotions(raw_promos, total_amt)
            if not p["AutoLocked"]
        ]
    except AppDBError:
        invoice_promos = []
    try:
        tables = table_model.list_tables()
        table_zones = table_model.group_tables_by_zone(tables)
    except AppDBError:
        tables, table_zones = [], []
    initial_pricing = calculate_checkout_pricing(total_amt, vat_rate_pct=DEFAULT_VAT_RATE)
    return render_template(
        "public/cart.html",
        cart=cart,
        total_qty=total_qty,
        total_amt=total_amt,
        initial_pricing=initial_pricing,
        vat_rate=DEFAULT_VAT_RATE,
        service_types=SERVICE_TYPES,
        payment_methods=CHECKOUT_PAYMENT_METHODS,
        bank_info=BANK_TRANSFER_INFO,
        ewallet_providers=EWALLET_PROVIDERS,
        card_brands=CARD_BRANDS,
        invoice_promos=invoice_promos,
        redemption_packages=POINT_REDEMPTION_PACKAGES,
        tier_rules=TIER_REDEMPTION_TIERS,
        tables=tables,
        table_zones=table_zones,
    )


@public_bp.route("/api/member-promo-preview")
def api_member_promo_preview():
    """API tra cứu nhanh hạng thành viên, khuyến mãi hợp lệ & gói đổi điểm mở khóa cho giỏ hàng."""
    phone = (request.args.get("phone") or "").strip()
    subtotal_raw = (request.args.get("subtotal") or "0").strip()
    delivery_raw = (request.args.get("delivery_fee") or "0").strip()
    promo_code = (request.args.get("promo_code") or "").strip()
    ma_km_raw = (request.args.get("ma_km") or "").strip()
    redeem_raw = (request.args.get("redeem_points") or "0").strip()

    subtotal = int(subtotal_raw) if subtotal_raw.isdigit() else 0
    delivery_fee = int(delivery_raw) if delivery_raw.isdigit() else 0
    redeem_points = int(redeem_raw) if redeem_raw.isdigit() else 0

    member_info = None
    tier_min = 0
    current_points = 0
    member_rate = 0.0
    card_active = False

    if phone:
        try:
            kh = customer_model.find_customer_by_phone(phone)
        except AppDBError:
            kh = None
        if kh:
            card_active = kh.get("TrangThaiThe") == "Đang hoạt động"
            tier_min = int(kh.get("DiemToiThieu") or 0)
            current_points = int(kh.get("DiemTichLuy") or 0)
            member_rate = float(kh.get("TyLeUuDai") or 0) if card_active else 0.0
            member_info = {
                "HoTen": kh["HoTen"],
                "SoDienThoai": kh["SoDienThoai"],
                "TenHang": kh.get("TenHang") or "Thường",
                "TyLeUuDai": member_rate,
                "DiemTichLuy": current_points,
                "CardActive": card_active,
                "HasCard": bool(kh.get("MaThe")),
            }

    try:
        raw_promos = menu_model.list_invoice_promotions()
        evaluated = evaluate_invoice_promotions(raw_promos, subtotal)
    except AppDBError:
        evaluated = []

    selected_promo, promo_err = resolve_promo_by_code_or_id(evaluated, promo_code=promo_code, ma_km_raw=ma_km_raw)
    promo_discount = 0
    promo_label = None
    if selected_promo:
        if selected_promo["Eligible"]:
            promo_discount = int(selected_promo["EstimatedDiscount"])
            promo_label = f"{selected_promo['MaCode']} — {selected_promo['TenKM']}"
        else:
            promo_err = selected_promo["Reason"]

    packages = available_redemption_packages(tier_min, current_points, card_active=card_active)
    redeem_discount, redeem_err = validate_redemption_request(redeem_points, tier_min, current_points, card_active)
    pricing = calculate_checkout_pricing(
        subtotal=subtotal,
        promo_discount=promo_discount,
        member_rate_pct=member_rate,
        redeem_discount=redeem_discount,
        delivery_fee=delivery_fee,
    )

    return jsonify(
        {
            "member": member_info,
            "promo_label": promo_label,
            "promo_error": promo_err,
            "selected_ma_km": int(selected_promo["MaKM"]) if (selected_promo and selected_promo["Eligible"]) else None,
            "redeem_error": redeem_err,
            "packages": packages,
            "pricing": pricing,
        }
    )


@public_bp.route("/cart/add", methods=["POST"])
def cart_add():
    kind = request.form.get("kind") or "product"
    item_id_raw = request.form.get("item_id") or ""
    qty_raw = request.form.get("so_luong") or "1"
    raw_note = (request.form.get("ghi_chu") or "").strip()

    # Gom các lựa chọn phần ăn trong combo (CHỌN GÀ, CHỌN KHOAI, CHỌN NƯỚC...) vào GhiChuMon
    combo_choices: list[str] = []
    if kind == "combo":
        opt_keys = sorted(k for k in request.form.keys() if k.startswith("combo_opt_"))
        for k in opt_keys:
            val = (request.form.get(k) or "").strip()
            if val:
                combo_choices.append(val)
    combined_parts = combo_choices + ([raw_note] if raw_note else [])
    note = " | ".join(combined_parts)[:255]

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
    phuong_thuc_tt = normalize_payment_method(request.form.get("phuong_thuc_tt"))
    ewallet_provider = normalize_ewallet_provider(request.form.get("ewallet_provider"))
    card_brand = (request.form.get("card_brand") or CARD_BRANDS[0]).strip()
    card_holder = (request.form.get("card_holder") or "").strip()
    card_last4 = (request.form.get("card_last4") or "").strip()
    promo_code = (request.form.get("promo_code") or "").strip()
    ma_km_raw = (request.form.get("ma_km") or "").strip()
    redeem_raw = (request.form.get("redeem_points") or "0").strip()
    redeem_points = int(redeem_raw) if redeem_raw.isdigit() else 0

    if phuong_thuc_tt == "Thẻ ngân hàng" and (card_holder or card_last4):
        err_msg = validate_card_metadata(card_holder, card_last4)
        if err_msg:
            flash(err_msg, "danger")
            return redirect(url_for("public.cart_view"))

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
        extra_note = None
        if phuong_thuc_tt == "Thẻ ngân hàng" and card_last4:
            extra_note = f"{card_brand} ****{card_last4}"
        elif phuong_thuc_tt == "Ví điện tử":
            extra_note = EWALLET_PROVIDERS[ewallet_provider]["name"]
        order_note = build_payment_note(phuong_thuc_tt, ghi_chu, extra=extra_note)

        ma_don = order_model.create_order_via_sp(
            ma_khach_hang=ma_kh,
            ma_nhan_vien=ma_nv,
            ma_kenh=ma_kenh,
            loai_phuc_vu=loai_phuc_vu,
            items=cart,
            so_ban=so_ban,
            so_thu_tu_mang_di=so_thu_tu,
            ghi_chu=order_note,
            delivery_info=delivery_info,
        )
        if loai_phuc_vu == "Ăn tại quán" and so_ban:
            table_model.occupy_table_for_order(so_ban, ma_don, ma_nv)
        _save_cart([])

        # Xuất hóa đơn VAT ngay khi đặt món (chuẩn cửa hàng thức ăn nhanh) nếu bật issue_invoice_now=1
        issued_invoice_id: int | None = None
        if request.form.get("issue_invoice_now") == "1":
            try:
                total_cart_amt = sum(int(i["SoLuong"]) * int(i["DonGia"]) for i in cart)
                ma_km_auto: int | None = None
                if promo_code or ma_km_raw:
                    raw_promos = menu_model.list_invoice_promotions()
                    evaluated = evaluate_invoice_promotions(raw_promos, total_cart_amt)
                    sel_p, p_err = resolve_promo_by_code_or_id(evaluated, promo_code=promo_code, ma_km_raw=ma_km_raw)
                    if not p_err and sel_p and sel_p.get("Eligible"):
                        ma_km_auto = int(sel_p["MaKM"])

                ref_auto = build_payment_reference(
                    db_method=phuong_thuc_tt,
                    ma_don_hang=ma_don,
                    card_brand=card_brand,
                    card_last4=card_last4,
                    ewallet_provider=ewallet_provider if phuong_thuc_tt == "Ví điện tử" else None,
                )
                issued_invoice_id = billing_model.create_invoice_via_sp(
                    ma_don_hang=ma_don,
                    ma_nhan_vien_lap=ma_nv,
                    phuong_thuc=phuong_thuc_tt,
                    ma_km=ma_km_auto,
                    ma_tham_chieu=ref_auto,
                )
                if redeem_points > 0 and ma_kh and sdt_khach:
                    kh_card = customer_model.find_customer_by_phone(sdt_khach)
                    if kh_card and kh_card.get("MaThe"):
                        card_active = kh_card.get("TrangThaiThe") == "Đang hoạt động"
                        r_disc, r_err = validate_redemption_request(
                            redeem_points,
                            int(kh_card.get("DiemToiThieu") or 0),
                            int(kh_card.get("DiemTichLuy") or 0),
                            card_active,
                        )
                        if not r_err and r_disc > 0:
                            billing_model.apply_member_point_redemption(
                                ma_hoa_don=issued_invoice_id,
                                ma_the=int(kh_card["MaThe"]),
                                redeem_points=redeem_points,
                                discount_vnd=r_disc,
                            )
            except AppDBError:
                issued_invoice_id = None

        recent = session.get("recent_orders")
        if not isinstance(recent, dict):
            recent = {}
        recent[str(ma_don)] = {
            "method": phuong_thuc_tt,
            "ewallet_provider": ewallet_provider,
            "card_brand": card_brand,
            "card_holder": card_holder,
            "card_last4": card_last4,
            "promo_code": promo_code,
            "ma_km": ma_km_raw,
            "redeem_points": redeem_points,
            "invoice_id": issued_invoice_id,
        }
        session["recent_orders"] = recent
        session.modified = True

        if issued_invoice_id:
            flash(
                f"Đặt hàng thành công! Đơn #{ma_don} đã xuất sẵn Hóa đơn VAT (8%) #{issued_invoice_id} — bạn có thể in hóa đơn và theo dõi tiến độ chế biến ngay bên dưới.",
                "success",
            )
        else:
            flash(f"Đặt hàng thành công! Mã đơn #{ma_don} — vui lòng hoàn tất bước thanh toán ({phuong_thuc_tt}) để xuất hóa đơn VAT.", "success")
        return redirect(url_for("public.order_payment", order_id=ma_don))
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.cart_view"))


@public_bp.route("/orders/<int:order_id>/pay")
def order_payment(order_id: int):
    """Màn hình hướng dẫn & xác nhận thanh toán cho đơn hàng vừa đặt online."""
    recent = session.get("recent_orders") if isinstance(session.get("recent_orders"), dict) else {}
    saved = recent.get(str(order_id))
    if saved is None and not current_user():
        flash("Bạn chỉ có thể thanh toán trực tuyến cho đơn hàng vừa đặt trong phiên hiện tại.", "warning")
        return redirect(url_for("public.track_order", q=str(order_id)))

    try:
        order = order_model.get_order_detail(order_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.track_order"))

    if not order:
        flash(f"Không tìm thấy đơn hàng #{order_id}.", "warning")
        return redirect(url_for("public.track_order"))

    saved = saved or {}
    selected_method = normalize_payment_method(saved.get("method"))
    subtotal = int(order["TamTinh"])
    delivery_fee = int(order["GiaoHang"]["PhiGiaoHang"]) if order.get("GiaoHang") else 0

    try:
        raw_promos = menu_model.list_invoice_promotions()
        invoice_promos = [
            p for p in evaluate_invoice_promotions(raw_promos, subtotal)
            if not p["AutoLocked"]
        ]
    except AppDBError:
        invoice_promos = []

    saved_promo_code = saved.get("promo_code") or ""
    saved_ma_km_raw = saved.get("ma_km") or ""
    selected_promo, _ = resolve_promo_by_code_or_id(invoice_promos, promo_code=saved_promo_code, ma_km_raw=saved_ma_km_raw)
    selected_ma_km = int(selected_promo["MaKM"]) if (selected_promo and selected_promo["Eligible"]) else None
    promo_discount = int(selected_promo["EstimatedDiscount"]) if (selected_promo and selected_promo["Eligible"]) else 0

    card_active = bool(order.get("MaThe")) and order.get("TrangThaiThe") == "Đang hoạt động"
    tier_min = int(order.get("HangDiemToiThieu") or 0)
    current_points = int(order.get("DiemTichLuy") or 0)
    member_rate = float(order.get("TyLeUuDai") or 0) if card_active else 0.0
    redemption_packages = available_redemption_packages(tier_min, current_points, card_active=card_active)

    saved_redeem = int(saved.get("redeem_points") or 0)
    redeem_discount, redeem_err = validate_redemption_request(saved_redeem, tier_min, current_points, card_active)
    if redeem_err:
        saved_redeem = 0
        redeem_discount = 0

    pricing = calculate_checkout_pricing(
        subtotal=subtotal,
        promo_discount=promo_discount,
        member_rate_pct=member_rate,
        redeem_discount=redeem_discount,
        delivery_fee=delivery_fee,
    )

    final_amount = int(order["HoaDon"]["TongThanhToan"]) if order.get("HoaDon") else int(pricing["TongThanhToan"])
    selected_ewallet = normalize_ewallet_provider(saved.get("ewallet_provider"))
    transfer_content = build_transfer_content(order_id)
    momo_info = build_ewallet_payment_info("MOMO", f"DH{order_id}", final_amount, transfer_content)
    zalopay_info = build_ewallet_payment_info("ZALOPAY", f"DH{order_id}", final_amount, transfer_content)

    return render_template(
        "public/payment_checkout.html",
        order=order,
        selected_method=selected_method,
        selected_ewallet=selected_ewallet,
        momo_info=momo_info,
        zalopay_info=zalopay_info,
        method_meta=describe_payment_method(selected_method),
        payment_methods=CHECKOUT_PAYMENT_METHODS,
        bank_info=BANK_TRANSFER_INFO,
        ewallet_providers=EWALLET_PROVIDERS,
        card_brands=CARD_BRANDS,
        transfer_content=transfer_content,
        saved_ref="",
        saved_card_brand=saved.get("card_brand") or CARD_BRANDS[0],
        saved_card_holder=saved.get("card_holder") or "",
        saved_card_last4=saved.get("card_last4") or "",
        invoice_promos=invoice_promos,
        selected_ma_km=selected_ma_km,
        saved_promo_code=saved_promo_code,
        redemption_packages=redemption_packages,
        saved_redeem=saved_redeem,
        card_active=card_active,
        pricing=pricing,
        member_discount=pricing["GiamHangThanhVien"],
        delivery_fee=delivery_fee,
        payable_total=final_amount,
    )


@public_bp.route("/orders/<int:order_id>/pay/confirm", methods=["POST"])
def confirm_order_payment(order_id: int):
    """Xác nhận thanh toán (Tiền mặt / Ngân hàng QR / Thẻ / Ví) kèm khuyến mãi & đổi điểm theo hạng."""
    recent = session.get("recent_orders") if isinstance(session.get("recent_orders"), dict) else {}
    if str(order_id) not in recent and not current_user():
        flash("Phiên thanh toán cho đơn hàng này không hợp lệ hoặc đã hết hạn.", "danger")
        return redirect(url_for("public.track_order", q=str(order_id)))

    method = normalize_payment_method(request.form.get("phuong_thuc_tt"))
    ewallet_provider = normalize_ewallet_provider(request.form.get("ewallet_provider"))
    card_brand = (request.form.get("card_brand") or CARD_BRANDS[0]).strip()
    card_holder = (request.form.get("card_holder") or "").strip()
    card_last4 = (request.form.get("card_last4") or "").strip()
    user_ref = (request.form.get("ma_tham_chieu") or request.form.get("ewallet_ref") or "").strip()
    promo_code = (request.form.get("promo_code") or "").strip()
    ma_km_raw = (request.form.get("ma_km") or "").strip()
    redeem_raw = (request.form.get("redeem_points") or "0").strip()
    redeem_points = int(redeem_raw) if redeem_raw.isdigit() else 0

    if method == "Thẻ ngân hàng":
        err_msg = validate_card_metadata(card_holder, card_last4)
        if err_msg:
            flash(err_msg, "danger")
            return redirect(url_for("public.order_payment", order_id=order_id))

    try:
        order = order_model.get_order_detail(order_id)
        if not order:
            flash(f"Không tìm thấy đơn hàng #{order_id}.", "warning")
            return redirect(url_for("public.track_order"))

        # Xử lý mã / lựa chọn khuyến mãi hóa đơn
        ma_km: int | None = None
        if promo_code or ma_km_raw:
            raw_promos = menu_model.list_invoice_promotions()
            evaluated = evaluate_invoice_promotions(raw_promos, int(order["TamTinh"]))
            selected_promo, promo_err = resolve_promo_by_code_or_id(evaluated, promo_code=promo_code, ma_km_raw=ma_km_raw)
            if promo_err:
                flash(promo_err, "danger")
                return redirect(url_for("public.order_payment", order_id=order_id))
            if selected_promo:
                ma_km = int(selected_promo["MaKM"])

        # Kiểm tra điều kiện đổi điểm theo hạng mức trước khi lập hóa đơn
        redeem_discount = 0
        if redeem_points > 0:
            card_active = bool(order.get("MaThe")) and order.get("TrangThaiThe") == "Đang hoạt động"
            redeem_discount, redeem_err = validate_redemption_request(
                redeem_points=redeem_points,
                tier_min_points=int(order.get("HangDiemToiThieu") or 0),
                current_points=int(order.get("DiemTichLuy") or 0),
                card_active=card_active,
            )
            if redeem_err:
                flash(redeem_err, "danger")
                return redirect(url_for("public.order_payment", order_id=order_id))

        user = current_user()
        ma_nv_lap = int(user["MaNhanVien"]) if user else auth_model.get_default_online_cashier_id()
        ref = build_payment_reference(
            db_method=method,
            ma_don_hang=order_id,
            user_ref=user_ref,
            card_brand=card_brand,
            card_last4=card_last4,
            ewallet_provider=ewallet_provider if method == "Ví điện tử" else None,
        )
        ma_hd = billing_model.create_invoice_via_sp(
            ma_don_hang=order_id,
            ma_nhan_vien_lap=ma_nv_lap,
            phuong_thuc=method,
            ma_km=ma_km,
            ma_tham_chieu=ref,
        )

        applied_redeem = 0
        if redeem_points > 0 and redeem_discount > 0 and order.get("MaThe"):
            applied_redeem = billing_model.apply_member_point_redemption(
                ma_hoa_don=ma_hd,
                ma_the=int(order["MaThe"]),
                redeem_points=redeem_points,
                discount_vnd=redeem_discount,
            )

        msg = f"Thanh toán ({method}) thành công! Hóa đơn #{ma_hd} đã được ghi nhận"
        if ma_km:
            msg += f" · Đã áp dụng KM{ma_km}"
        if applied_redeem > 0:
            msg += f" · Đổi {redeem_points} điểm (-{applied_redeem:,} đ)".replace(",", ".")
        if ref:
            msg += f" (Mã tham chiếu: {ref})"
        flash(msg + ".", "success")
        return redirect(url_for("public.track_order", q=str(order_id)))
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.order_payment", order_id=order_id))


# --- Xem & In hóa đơn VAT công khai cho khách hàng ---


@public_bp.route("/orders/<int:order_id>/invoice/view")
def public_invoice_view(order_id: int):
    """Cho phép khách hàng xem và in Hóa đơn GTGT (VAT) của đơn hàng đã đặt."""
    try:
        ma_hd = billing_model.get_invoice_id_by_order(order_id)
        if not ma_hd:
            flash(f"Đơn hàng #{order_id} chưa được xuất hóa đơn VAT.", "warning")
            return redirect(url_for("public.track_order", q=str(order_id)))
        inv = billing_model.get_invoice_for_print(ma_hd)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.track_order", q=str(order_id)))
    if not inv:
        flash(f"Không tìm thấy hóa đơn cho đơn #{order_id}.", "warning")
        return redirect(url_for("public.track_order"))
    return render_template("billing/invoice_print.html", inv=inv, is_public_view=True)


# --- Tra cứu & Theo dõi trạng thái đơn hàng công khai ---


@public_bp.route("/api/orders/<int:order_id>/status")
def api_order_status(order_id: int):
    """API đọc trạng thái hiện tại và lịch sử công đoạn của đơn hàng cho tự động cập nhật phía khách."""
    try:
        snap = order_model.get_order_status_snapshot(order_id)
    except AppDBError as exc:
        return jsonify({"error": exc.message}), 500
    if not snap:
        return jsonify({"error": "Không tìm thấy đơn hàng"}), 404
    return jsonify(snap)


@public_bp.route("/track", methods=["GET", "POST"])
def track_order():
    keyword = (request.form.get("q") if request.method == "POST" else request.args.get("q")) or ""
    keyword = keyword.strip()
    orders: list[dict[str, Any]] = []
    searched = bool(keyword)
    recent_orders_list: list[dict[str, Any]] = []

    if searched:
        try:
            orders = order_model.track_orders_public(keyword)
        except AppDBError as exc:
            flash(exc.message, "danger")
    else:
        recent = session.get("recent_orders")
        if isinstance(recent, dict) and recent:
            try:
                recent_ids = [int(k) for k in recent.keys() if str(k).isdigit()]
                recent_orders_list = order_model.list_orders_by_ids(recent_ids)
            except AppDBError:
                recent_orders_list = []

    return render_template(
        "public/track_order.html",
        keyword=keyword,
        orders=orders,
        recent_orders_list=recent_orders_list,
        searched=searched,
    )


# --- Thành viên, Sổ địa chỉ & Điểm tích lũy ---


@public_bp.route("/member", methods=["GET", "POST"])
def member_portal():
    phone = (request.form.get("phone") if request.method == "POST" else request.args.get("phone")) or ""
    phone = phone.strip()
    profile = None
    tiers: list[dict[str, Any]] = []
    invoice_promos: list[dict[str, Any]] = []
    redemption_packages = available_redemption_packages(0, 0, card_active=False)
    try:
        tiers = customer_model.list_tiers()
        invoice_promos = evaluate_invoice_promotions(menu_model.list_invoice_promotions(), 10**9)
        if phone:
            profile = customer_model.get_customer_profile(phone)
            if profile:
                card_active = profile.get("TrangThaiThe") == "Đang hoạt động"
                redemption_packages = available_redemption_packages(
                    int(profile.get("DiemToiThieu") or 0),
                    int(profile.get("DiemTichLuy") or 0),
                    card_active=card_active,
                )
            else:
                flash(f"Không tìm thấy khách hàng với số điện thoại {phone}. Bạn có thể đăng ký mới bên dưới.", "warning")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return render_template(
        "public/member.html",
        phone=phone,
        profile=profile,
        tiers=tiers,
        tier_rules=TIER_REDEMPTION_TIERS,
        invoice_promos=invoice_promos,
        redemption_packages=redemption_packages,
    )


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


# --- Gửi phản hồi & đánh giá sao công khai ---


@public_bp.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        sdt = (request.form.get("sdt") or "").strip()
        ma_don_raw = (request.form.get("ma_don_hang") or "").strip()
        kenh = request.form.get("kenh_tiep_nhan") or "Hotline"
        loai = request.form.get("loai_phan_hoi") or "Đánh giá"
        noi_dung = (request.form.get("noi_dung") or "").strip()
        so_sao_raw = (request.form.get("so_sao") or "").strip()
        so_sao = int(so_sao_raw) if so_sao_raw.isdigit() and 1 <= int(so_sao_raw) <= 5 else None

        if not noi_dung:
            flash("Vui lòng nhập nội dung góp ý, đánh giá hoặc khiếu nại.", "danger")
            return redirect(url_for("public.feedback", ma_don_hang=ma_don_raw or None))

        try:
            ma_kh = None
            if sdt:
                kh = customer_model.find_customer_by_phone(sdt)
                if kh:
                    ma_kh = int(kh["MaKhachHang"])
            ma_don = int(ma_don_raw) if ma_don_raw.isdigit() else None
            ma_ph = customer_model.create_feedback(ma_kh, ma_don, kenh, loai, noi_dung, so_sao=so_sao)
            star_msg = f" ({so_sao}★)" if so_sao else ""
            flash(f"Cảm ơn bạn! Đánh giá / Phản hồi #{ma_ph}{star_msg} đã được ghi nhận thành công.", "success")
            return redirect(url_for("public.feedback"))
        except AppDBError as exc:
            flash(exc.message, "danger")

    prefill_order = (request.args.get("ma_don_hang") or "").strip()
    try:
        rating_summary = customer_model.get_rating_summary()
        recent_reviews = customer_model.list_public_reviews(limit=12)
    except AppDBError:
        rating_summary = {"TongDanhGia": 0, "DiemTrungBinh": 0.0, "Breakdown": [(s, 0, 0) for s in (5, 4, 3, 2, 1)]}
        recent_reviews = []

    return render_template(
        "public/feedback.html",
        channels=FEEDBACK_CHANNELS,
        types=FEEDBACK_TYPES,
        prefill_order=prefill_order,
        rating_summary=rating_summary,
        recent_reviews=recent_reviews,
    )


# --- Đặt bàn trước Phòng VIP & Tổ chức tiệc tại cửa hàng ---


@public_bp.route("/party", methods=["GET", "POST"])
def vip_party():
    """Trang đặt lịch Phòng VIP kèm dịch vụ tiệc, gọi món trực tiếp, báo giá VAT & cọc bắt buộc."""
    if request.method == "POST":
        ten_kh = (request.form.get("ten_khach") or "").strip()
        sdt = (request.form.get("sdt") or "").strip()
        email = (request.form.get("email") or "").strip()
        room_code = (request.form.get("room_code") or "VIP1").strip()
        ngay_to_chuc = (request.form.get("ngay_to_chuc") or "").strip()
        gio_bat_dau = (request.form.get("gio_bat_dau") or "18:00").strip()
        thoi_luong_raw = (request.form.get("thoi_luong_gio") or "2").strip()
        so_khach_raw = (request.form.get("so_khach") or "15").strip()
        loai_su_kien = (request.form.get("loai_su_kien") or EVENT_TYPES[0]).strip()
        service_codes = request.form.getlist("services[]")
        ty_le_coc_raw = (request.form.get("ty_le_coc") or "30").strip()
        phuong_thuc_coc = (request.form.get("phuong_thuc_coc") or DEPOSIT_PAYMENT_METHODS[0]).strip()
        luu_y = (request.form.get("luu_y") or "").strip()

        thoi_luong = int(thoi_luong_raw) if thoi_luong_raw.isdigit() else 2
        so_khach = int(so_khach_raw) if so_khach_raw.isdigit() else 15
        ty_le_coc = int(ty_le_coc_raw) if ty_le_coc_raw.isdigit() else 30

        try:
            active_products = {int(p["MaSP"]): p for p in menu_model.list_products(only_active=True)}
            active_combos = {int(c["MaCombo"]): c for c in menu_model.list_combos(only_active=True)}

            food_items: list[dict[str, Any]] = []
            for key, val in request.form.items():
                if not val or not val.strip().isdigit():
                    continue
                qty = int(val.strip())
                if qty <= 0:
                    continue
                if key.startswith("party_sp_"):
                    sp_id_str = key[len("party_sp_"):]
                    if sp_id_str.isdigit() and int(sp_id_str) in active_products:
                        sp = active_products[int(sp_id_str)]
                        food_items.append(
                            {
                                "MaSP": int(sp["MaSP"]),
                                "MaCombo": None,
                                "TenMon": sp["TenSP"],
                                "SoLuong": qty,
                                "DonGia": int(sp["DonGia"]),
                                "GhiChuMon": (request.form.get(f"note_sp_{sp_id_str}") or "").strip() or None,
                            }
                        )
                elif key.startswith("party_cb_"):
                    cb_id_str = key[len("party_cb_"):]
                    if cb_id_str.isdigit() and int(cb_id_str) in active_combos:
                        cb = active_combos[int(cb_id_str)]
                        food_items.append(
                            {
                                "MaSP": None,
                                "MaCombo": int(cb["MaCombo"]),
                                "TenMon": f"[Combo] {cb['TenCombo']}",
                                "SoLuong": qty,
                                "DonGia": int(cb["GiaCombo"]),
                                "GhiChuMon": (request.form.get(f"note_cb_{cb_id_str}") or "").strip() or None,
                            }
                        )

            ma_kh = None
            if sdt:
                kh = customer_model.find_customer_by_phone(sdt)
                if kh:
                    ma_kh = int(kh["MaKhachHang"])

            ma_dt = party_model.create_party_booking(
                ten_khach=ten_kh,
                sdt=sdt,
                email=email or None,
                room_code=room_code,
                ngay_to_chuc=ngay_to_chuc,
                gio_bat_dau=gio_bat_dau,
                thoi_luong_gio=thoi_luong,
                so_khach=so_khach,
                loai_su_kien=loai_su_kien,
                service_codes=service_codes,
                food_items=food_items,
                ty_le_coc=ty_le_coc,
                phuong_thuc_coc=phuong_thuc_coc,
                luu_y=luu_y,
                ma_khach_hang=ma_kh,
            )
            flash(
                f"Đã tạo phiếu báo giá & đặt Phòng VIP #DT{ma_dt}! Vui lòng thanh toán tiền cọc theo mã QR bên dưới để khóa lịch giữ phòng.",
                "success",
            )
            return redirect(url_for("public.vip_party_detail", booking_id=ma_dt))
        except AppDBError as exc:
            flash(exc.message, "danger")

    lookup_q = (request.args.get("q") or "").strip()
    found_bookings: list[dict[str, Any]] = []
    try:
        products = menu_model.list_products(only_active=True)
        combos = menu_model.list_combos(only_active=True)
        if lookup_q:
            found_bookings = party_model.list_party_bookings(phone_or_id=lookup_q)
    except AppDBError as exc:
        flash(exc.message, "danger")
        products, combos = [], []

    min_date = (date.today() + timedelta(days=1)).isoformat()
    return render_template(
        "public/party_booking.html",
        vip_rooms=VIP_ROOMS,
        party_services=PARTY_SERVICES,
        event_types=EVENT_TYPES,
        time_slots=PARTY_TIME_SLOTS,
        deposit_rates=DEPOSIT_RATES,
        deposit_methods=DEPOSIT_PAYMENT_METHODS,
        party_rules=PARTY_NOTES_AND_RULES,
        products=products,
        combos=combos,
        min_date=min_date,
        vat_rate=DEFAULT_VAT_RATE,
        lookup_q=lookup_q,
        found_bookings=found_bookings,
    )


@public_bp.route("/party/<int:booking_id>")
def vip_party_detail(booking_id: int):
    """Phiếu báo giá chi tiết & thanh toán cọc Phòng VIP (có mã QR MoMo, ZaloPay & Ngân hàng)."""
    try:
        booking = party_model.get_party_booking(booking_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("public.vip_party"))
    if not booking:
        flash(f"Không tìm thấy lịch đặt tiệc #DT{booking_id}.", "warning")
        return redirect(url_for("public.vip_party"))

    deposit_amt = int(booking["SoTienCoc"])
    deposit_content = f"JOLLIBEE COC DT{booking_id}"
    momo_deposit = build_ewallet_payment_info("MOMO", f"COCDT{booking_id}", deposit_amt, deposit_content)
    zalopay_deposit = build_ewallet_payment_info("ZALOPAY", f"COCDT{booking_id}", deposit_amt, deposit_content)
    return render_template(
        "public/party_detail.html",
        booking=booking,
        bank_info=BANK_TRANSFER_INFO,
        deposit_content=deposit_content,
        momo_deposit=momo_deposit,
        zalopay_deposit=zalopay_deposit,
        deposit_methods=DEPOSIT_PAYMENT_METHODS,
        party_rules=PARTY_NOTES_AND_RULES,
    )


@public_bp.route("/party/<int:booking_id>/deposit", methods=["POST"])
def vip_party_confirm_deposit(booking_id: int):
    """Khách xác nhận đã chuyển tiền cọc giữ phòng VIP kèm mã giao dịch."""
    ma_gd = (request.form.get("ma_giao_dich_coc") or "").strip()
    phuong_thuc = (request.form.get("phuong_thuc_coc") or "").strip() or None
    if not ma_gd:
        ma_gd = f"COC-DT{booking_id}"
    try:
        party_model.submit_customer_deposit_ref(booking_id, ma_gd, phuong_thuc=phuong_thuc)
        flash(
            f"Đã ghi nhận mã giao dịch cọc '{ma_gd}' cho phiếu #DT{booking_id}! Cửa hàng sẽ đối soát và xác nhận giữ phòng VIP cho bạn ngay.",
            "success",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("public.vip_party_detail", booking_id=booking_id))


# --- Chatbox hỗ trợ khách hàng trực tiếp ---


@public_bp.route("/api/chat", methods=["POST"])
def api_chat():
    """Trợ lý Chatbox trực tiếp cho khách hàng hỏi về thực đơn, mã Tết, đơn hàng, Phòng VIP & thanh toán."""
    payload = request.get_json(silent=True) or {}
    msg = (payload.get("message") or request.form.get("message") or "").strip()
    return jsonify(answer_customer_chat(msg))
