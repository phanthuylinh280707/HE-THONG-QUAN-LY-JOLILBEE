"""Controller vận hành đơn hàng: POS đa kênh, vòng đời đơn, điều chỉnh/hủy, hàng đợi bếp (KDS) và giao hàng."""

from __future__ import annotations

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from config import (
    ORDER_STATUS_ALL,
    PAYMENT_METHODS,
    REPLENISH_PRIORITIES,
    REPLENISH_STATUSES,
    ROLE_CASHIER,
    ROLE_DELIVERY,
    ROLE_KITCHEN,
    ROLE_MANAGER,
    ROLE_SERVER,
    SERVICE_TYPES,
    TABLE_STATUSES,
)
from models import auth_model, billing_model, customer_model, inventory_model, menu_model, order_model, party_model, table_model
from utils.auth import current_user, role_required
from utils.db import AppDBError
from utils.party import PARTY_BOOKING_STATUSES, PARTY_DEPOSIT_STATUSES
from utils.payment import build_payment_reference

order_bp = Blueprint("order", __name__)


@order_bp.route("/orders/pos", methods=["GET", "POST"])
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def pos():
    """Tạo đơn hàng đa kênh tại quầy (bao gồm nhập đơn đối tác GrabFood/ShopeeFood)."""
    user = current_user()
    if request.method == "POST":
        ma_kenh_raw = request.form.get("ma_kenh") or "1"
        loai_phuc_vu = request.form.get("loai_phuc_vu") or "Ăn tại quán"
        so_ban_raw = (request.form.get("so_ban") or "").strip()
        so_thu_tu_raw = (request.form.get("so_thu_tu") or "").strip()
        sdt_khach = (request.form.get("sdt_khach") or "").strip()
        ghi_chu = (request.form.get("ghi_chu") or "").strip()

        item_types = request.form.getlist("item_type[]")
        item_ids = request.form.getlist("item_id[]")
        item_qtys = request.form.getlist("item_qty[]")
        item_notes = request.form.getlist("item_note[]")

        items = []
        for idx in range(len(item_ids)):
            id_raw = item_ids[idx].strip()
            qty_raw = item_qtys[idx].strip() if idx < len(item_qtys) else "0"
            kind = item_types[idx] if idx < len(item_types) else "sp"
            note = item_notes[idx].strip() if idx < len(item_notes) else ""
            if not id_raw.isdigit() or not qty_raw.isdigit() or int(qty_raw) <= 0:
                continue
            items.append(
                {
                    "MaSP": int(id_raw) if kind == "sp" else None,
                    "MaCombo": int(id_raw) if kind == "combo" else None,
                    "SoLuong": int(qty_raw),
                    "GhiChuMon": note or None,
                }
            )

        if not items:
            flash("Vui lòng chọn ít nhất một món hoặc combo với số lượng lớn hơn 0.", "danger")
            return redirect(url_for("order.pos"))

        try:
            ma_kh = None
            if sdt_khach:
                kh = customer_model.find_customer_by_phone(sdt_khach)
                if kh:
                    ma_kh = int(kh["MaKhachHang"])
                else:
                    flash(f"Không tìm thấy khách hàng SĐT {sdt_khach}; đơn sẽ được tạo như khách vãng lai.", "info")

            so_ban = int(so_ban_raw) if so_ban_raw.isdigit() else None
            so_thu_tu = int(so_thu_tu_raw) if so_thu_tu_raw.isdigit() else None
            if loai_phuc_vu == "Mang đi" and not so_thu_tu:
                so_thu_tu = order_model.next_takeaway_number()

            delivery_info = None
            if loai_phuc_vu == "Giao hàng tận nơi":
                phi_raw = (request.form.get("phi_giao_hang") or "15000").strip()
                delivery_info = {
                    "TenNguoiNhan": (request.form.get("ten_nguoi_nhan") or "").strip(),
                    "SoDienThoaiNhan": (request.form.get("sdt_nhan") or "").strip(),
                    "DiaChiGiao": (request.form.get("dia_chi_giao") or "").strip(),
                    "GhiChuDuongDi": (request.form.get("ghi_chu_duong_di") or "").strip(),
                    "PhiGiaoHang": int(phi_raw) if phi_raw.isdigit() else 15000,
                    "ThoiGianHenGiao": (request.form.get("thoi_gian_hen_giao") or "").replace("T", " ") or None,
                }

            ma_don = order_model.create_order_via_sp(
                ma_khach_hang=ma_kh,
                ma_nhan_vien=int(user["MaNhanVien"]),
                ma_kenh=int(ma_kenh_raw),
                loai_phuc_vu=loai_phuc_vu,
                items=items,
                so_ban=so_ban,
                so_thu_tu_mang_di=so_thu_tu,
                ghi_chu=ghi_chu,
                delivery_info=delivery_info,
            )
            if loai_phuc_vu == "Ăn tại quán" and so_ban:
                table_model.occupy_table_for_order(so_ban, ma_don, int(user["MaNhanVien"]))

            pay_now_method = (request.form.get("pay_now_method") or "").strip()
            if pay_now_method in PAYMENT_METHODS and user["TenChucVu"] in (ROLE_CASHIER, ROLE_MANAGER):
                raw_ref = (request.form.get("pay_now_ref") or "").strip()
                ref = build_payment_reference(pay_now_method, ma_don, user_ref=raw_ref)
                ma_hd = billing_model.create_invoice_via_sp(
                    ma_don_hang=ma_don,
                    ma_nhan_vien_lap=int(user["MaNhanVien"]),
                    phuong_thuc=pay_now_method,
                    ma_km=None,
                    ma_tham_chieu=ref,
                )
                flash(f"Đã tạo đơn #{ma_don} và xuất ngay Hóa đơn VAT ({pay_now_method}) — Hóa đơn #{ma_hd}.", "success")
                return redirect(url_for("billing.invoice_print", invoice_id=ma_hd))

            flash(f"Đã tạo đơn hàng #{ma_don} thành công.", "success")
            return redirect(url_for("order.order_detail", order_id=ma_don))
        except AppDBError as exc:
            flash(exc.message, "danger")
            return redirect(url_for("order.pos"))

    prefill_table_raw = (request.args.get("so_ban") or "").strip()
    prefill_table = int(prefill_table_raw) if prefill_table_raw.isdigit() else None
    try:
        channels = order_model.list_channels()
        products = menu_model.list_products(only_active=True)
        combos = menu_model.list_combos(only_active=True)
        next_takeaway = order_model.next_takeaway_number()
        tables = table_model.list_tables()
        table_summary = table_model.summarize_tables(tables)
    except AppDBError as exc:
        flash(exc.message, "danger")
        channels, products, combos, next_takeaway = [], [], [], 101
        tables, table_summary = [], {"Tong": 0, "Trong": 0, "DangPhucVu": 0, "ChoDon": 0, "DaGiuCho": 0}

    return render_template(
        "orders/pos.html",
        channels=channels,
        products=products,
        combos=combos,
        service_types=SERVICE_TYPES,
        payment_methods=PAYMENT_METHODS,
        next_takeaway=next_takeaway,
        tables=tables,
        table_summary=table_summary,
        prefill_table=prefill_table,
    )


@order_bp.route("/orders")
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_KITCHEN, ROLE_DELIVERY, ROLE_MANAGER)
def list_orders():
    status = request.args.get("status") or ""
    channel_raw = request.args.get("channel") or ""
    channel_id = int(channel_raw) if channel_raw.isdigit() else None
    search = (request.args.get("q") or "").strip()

    try:
        orders = order_model.list_orders(status=status or None, channel_id=channel_id, search=search or None)
        channels = order_model.list_channels()
    except AppDBError as exc:
        flash(exc.message, "danger")
        orders, channels = [], []

    return render_template(
        "orders/list.html",
        orders=orders,
        channels=channels,
        statuses=ORDER_STATUS_ALL,
        selected_status=status,
        selected_channel=channel_id,
        search=search,
    )


@order_bp.route("/orders/<int:order_id>")
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_KITCHEN, ROLE_DELIVERY, ROLE_MANAGER)
def order_detail(order_id: int):
    try:
        order = order_model.get_order_detail(order_id)
        if not order:
            flash(f"Không tìm thấy đơn hàng #{order_id}.", "warning")
            return redirect(url_for("order.list_orders"))
        products = menu_model.list_products(only_active=True)
        combos = menu_model.list_combos(only_active=True)
        managers = auth_model.list_active_employees_by_role(ROLE_MANAGER)
        next_status = order_model.next_status_of(order["TrangThaiDon"])
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("order.list_orders"))

    return render_template(
        "orders/detail.html",
        order=order,
        next_status=next_status,
        products=products,
        combos=combos,
        managers=managers,
    )


@order_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_KITCHEN, ROLE_DELIVERY, ROLE_MANAGER)
def update_status(order_id: int):
    user = current_user()
    new_status = (request.form.get("trang_thai_moi") or "").strip()
    ly_do = (request.form.get("ly_do") or "").strip()
    duyet_raw = (request.form.get("ma_nv_duyet") or "").strip()

    ma_nv_duyet = None
    if user["TenChucVu"] == ROLE_MANAGER:
        ma_nv_duyet = int(user["MaNhanVien"])
    elif duyet_raw.isdigit():
        ma_nv_duyet = int(duyet_raw)

    try:
        order_model.update_order_status_via_sp(
            ma_don_hang=order_id,
            trang_thai_moi=new_status,
            ma_nhan_vien=int(user["MaNhanVien"]),
            ly_do=ly_do or None,
            ma_nhan_vien_duyet=ma_nv_duyet,
        )
        table_model.sync_table_after_order_status(order_id, new_status, int(user["MaNhanVien"]))
        flash(f"Đã cập nhật đơn #{order_id} sang trạng thái '{new_status}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")

    return redirect(request.referrer or url_for("order.order_detail", order_id=order_id))


@order_bp.route("/orders/<int:order_id>/adjust", methods=["POST"])
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def adjust_order(order_id: int):
    user = current_user()
    action = request.form.get("action") or "add_item"
    ly_do = (request.form.get("ly_do") or "").strip()
    ma_nv_duyet = int(user["MaNhanVien"]) if user["TenChucVu"] == ROLE_MANAGER else None

    try:
        if action == "change_address":
            dia_chi_moi = (request.form.get("dia_chi_moi") or "").strip()
            ghi_chu_duong = (request.form.get("ghi_chu_duong") or "").strip()
            if not dia_chi_moi:
                flash("Vui lòng nhập địa chỉ giao hàng mới.", "danger")
            else:
                order_model.adjust_order_delivery_address(
                    order_id, dia_chi_moi, ghi_chu_duong, ly_do, int(user["MaNhanVien"]), ma_nv_duyet
                )
                flash("Đã cập nhật địa chỉ giao hàng và lưu nhật ký.", "success")
        else:
            kind = request.form.get("kind") or "sp"
            item_id_raw = request.form.get("item_id") or ""
            qty_raw = request.form.get("so_luong") or "1"
            ghi_chu_mon = (request.form.get("ghi_chu_mon") or "").strip()
            if not item_id_raw.isdigit() or not qty_raw.isdigit() or int(qty_raw) <= 0:
                flash("Vui lòng chọn món hợp lệ và số lượng > 0.", "danger")
            else:
                order_model.adjust_order_add_item(
                    ma_don_hang=order_id,
                    ma_sp=int(item_id_raw) if kind == "sp" else None,
                    ma_combo=int(item_id_raw) if kind == "combo" else None,
                    so_luong=int(qty_raw),
                    ghi_chu_mon=ghi_chu_mon,
                    ly_do=ly_do,
                    ma_nv_thuc_hien=int(user["MaNhanVien"]),
                    ma_nv_duyet=ma_nv_duyet,
                )
                flash("Đã thêm món vào đơn hàng và ghi nhật ký.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")

    return redirect(url_for("order.order_detail", order_id=order_id))


# --- Màn hình Hàng đợi Bếp (KDS) ---


@order_bp.route("/kitchen")
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen():
    try:
        queue = order_model.list_kitchen_queue()
        replenish_summary = inventory_model.count_replenishment_summary()
    except AppDBError as exc:
        flash(exc.message, "danger")
        queue = []
        replenish_summary = {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}
    return render_template("orders/kitchen.html", queue=queue, replenish_summary=replenish_summary)


@order_bp.route("/kitchen/<int:order_id>/status", methods=["POST"])
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen_update_status(order_id: int):
    user = current_user()
    new_status = request.form.get("trang_thai_moi") or ""
    if new_status not in ("Đang chế biến", "Đã hoàn thành", "Sẵn sàng phục vụ/giao"):
        flash("Bếp chỉ được cập nhật trạng thái chế biến và hoàn thành.", "danger")
        return redirect(url_for("order.kitchen"))
    try:
        order_model.update_order_status_via_sp(order_id, new_status, int(user["MaNhanVien"]))
        flash(f"Đơn #{order_id} đã chuyển sang '{new_status}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.kitchen"))


@order_bp.route("/kitchen/recipes")
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen_recipes():
    category_raw = (request.args.get("category") or "").strip()
    category_id = int(category_raw) if category_raw.isdigit() else None
    search = (request.args.get("q") or "").strip()
    only_shortage = request.args.get("shortage") == "1"

    try:
        dishes = inventory_model.list_recipes_grouped_by_dish(
            category_id=category_id,
            search=search or None,
            only_shortage=only_shortage,
        )
        categories = menu_model.list_categories()
        replenish_summary = inventory_model.count_replenishment_summary()
    except AppDBError as exc:
        flash(exc.message, "danger")
        dishes, categories = [], []
        replenish_summary = {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}

    return render_template(
        "orders/kitchen_recipes.html",
        dishes=dishes,
        categories=categories,
        selected_category=category_id,
        search=search,
        only_shortage=only_shortage,
        replenish_summary=replenish_summary,
    )


@order_bp.route("/kitchen/requests", methods=["GET", "POST"])
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen_requests():
    """Chu trình Bếp báo thiếu/hết nguyên liệu sang bộ phận Kho và xác nhận đã nhận đủ."""
    user = current_user()
    if request.method == "POST":
        ma_nl_raw = (request.form.get("ma_nl") or "").strip()
        ma_sp_raw = (request.form.get("ma_sp") or "").strip()
        sl_raw = (request.form.get("so_luong") or "").strip()
        uu_tien = (request.form.get("muc_do_uu_tien") or "Khẩn cấp").strip()
        ly_do = (request.form.get("ly_do") or "").strip()

        try:
            sl = float(sl_raw)
            if not ma_nl_raw.isdigit() or sl <= 0:
                flash("Vui lòng chọn nguyên liệu và nhập số lượng cần bổ sung lớn hơn 0.", "danger")
            else:
                req_id = inventory_model.create_replenishment_request(
                    ma_nl=int(ma_nl_raw),
                    so_luong=sl,
                    muc_do_uu_tien=uu_tien,
                    ma_nv_bep=int(user["MaNhanVien"]),
                    ly_do=ly_do,
                    ma_sp=int(ma_sp_raw) if ma_sp_raw.isdigit() else None,
                )
                flash(
                    f"Đã gửi phiếu yêu cầu bổ sung #{req_id} ({uu_tien}) sang bộ phận Kho. "
                    "Nhân viên kho sẽ kiểm tra tồn và xuất theo lô FEFO.",
                    "success",
                )
                return redirect(url_for("order.kitchen_requests"))
        except ValueError:
            flash("Số lượng yêu cầu phải là số dương hợp lệ.", "danger")
        except AppDBError as exc:
            flash(exc.message, "danger")

    selected_status = (request.args.get("status") or "").strip()
    prefill_nl = (request.args.get("ma_nl") or "").strip()
    prefill_sp = (request.args.get("ma_sp") or "").strip()
    prefill_qty = (request.args.get("qty") or "").strip()
    prefill_note = (request.args.get("note") or "").strip()

    try:
        requests_list = inventory_model.list_replenishment_requests(status=selected_status or None)
        ingredients = inventory_model.list_stock_by_ingredient()
        products = menu_model.list_products(only_active=True)
        summary = inventory_model.count_replenishment_summary()
    except AppDBError as exc:
        flash(exc.message, "danger")
        requests_list, ingredients, products = [], [], []
        summary = {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}

    return render_template(
        "orders/kitchen_requests.html",
        requests_list=requests_list,
        ingredients=ingredients,
        products=products,
        priorities=REPLENISH_PRIORITIES,
        statuses=REPLENISH_STATUSES,
        selected_status=selected_status,
        summary=summary,
        prefill_nl=int(prefill_nl) if prefill_nl.isdigit() else None,
        prefill_sp=int(prefill_sp) if prefill_sp.isdigit() else None,
        prefill_qty=prefill_qty,
        prefill_note=prefill_note,
    )


@order_bp.route("/kitchen/requests/<int:req_id>/confirm", methods=["POST"])
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen_confirm_request(req_id: int):
    user = current_user()
    try:
        inventory_model.kitchen_confirm_replenishment_received(req_id, int(user["MaNhanVien"]))
        flash(f"Đã xác nhận Bếp nhận đủ nguyên liệu cho phiếu #{req_id} và chốt phiếu xuất kho!", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.kitchen_requests"))


@order_bp.route("/kitchen/requests/<int:req_id>/cancel", methods=["POST"])
@role_required(ROLE_KITCHEN, ROLE_MANAGER)
def kitchen_cancel_request(req_id: int):
    ly_do = (request.form.get("ly_do_huy") or "").strip()
    try:
        inventory_model.cancel_replenishment_request(req_id, ly_do_huy=ly_do)
        flash(f"Đã hủy phiếu yêu cầu bổ sung #{req_id}.", "info")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.kitchen_requests"))


# --- Điều phối & Giao hàng tận nơi ---


@order_bp.route("/delivery")
@role_required(ROLE_DELIVERY, ROLE_CASHIER, ROLE_MANAGER)
def delivery():
    only_active = request.args.get("all") != "1"
    try:
        deliveries = order_model.list_deliveries(only_active=only_active)
        drivers = auth_model.list_active_employees_by_role(ROLE_DELIVERY)
    except AppDBError as exc:
        flash(exc.message, "danger")
        deliveries, drivers = [], []
    return render_template(
        "orders/delivery.html",
        deliveries=deliveries,
        drivers=drivers,
        only_active=only_active,
    )


@order_bp.route("/delivery/<int:order_id>/assign", methods=["POST"])
@role_required(ROLE_CASHIER, ROLE_MANAGER, ROLE_DELIVERY)
def delivery_assign(order_id: int):
    driver_raw = request.form.get("ma_nv_giao") or ""
    if not driver_raw.isdigit():
        flash("Vui lòng chọn nhân viên giao hàng.", "danger")
        return redirect(url_for("order.delivery"))
    try:
        order_model.assign_delivery_driver(order_id, int(driver_raw))
        flash(f"Đã phân công giao hàng cho đơn #{order_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.delivery"))


@order_bp.route("/delivery/<int:order_id>/complete", methods=["POST"])
@role_required(ROLE_DELIVERY, ROLE_MANAGER)
def delivery_complete(order_id: int):
    user = current_user()
    try:
        order_model.complete_delivery(order_id, int(user["MaNhanVien"]))
        flash(f"Đã xác nhận giao thành công đơn #{order_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.delivery"))


# --- Sơ đồ bàn ăn trực quan tại quán (Phục vụ & Thu ngân) ---


@order_bp.route("/tables")
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def table_map():
    """Sơ đồ bàn trực quan kiểu chọn ghế rạp chiếu phim — Phục vụ báo bàn trống, Thu ngân xếp khách."""
    try:
        tables = table_model.list_tables()
        zones = table_model.group_tables_by_zone(tables)
        summary = table_model.summarize_tables(tables)
    except AppDBError as exc:
        flash(exc.message, "danger")
        tables, zones = [], []
        summary = {"Tong": 0, "Trong": 0, "DangPhucVu": 0, "ChoDon": 0, "DaGiuCho": 0}
    return render_template(
        "orders/tables.html",
        tables=tables,
        zones=zones,
        summary=summary,
        table_statuses=TABLE_STATUSES,
    )


@order_bp.route("/tables/<int:so_ban>/status", methods=["POST"])
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def update_table_status_route(so_ban: int):
    user = current_user()
    trang_thai = (request.form.get("trang_thai") or "").strip()
    ghi_chu = (request.form.get("ghi_chu") or "").strip()
    try:
        table_model.update_table_status(
            so_ban=so_ban,
            trang_thai=trang_thai,
            actor_id=int(user["MaNhanVien"]),
            ghi_chu=ghi_chu or None,
            clear_order=(trang_thai in ("Trống", "Chờ dọn")),
        )
        flash(f"Đã cập nhật Bàn {so_ban:02d} sang trạng thái '{trang_thai}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.table_map"))


@order_bp.route("/api/tables/status")
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def api_tables_status():
    """API đồng bộ thời gian thực trạng thái bàn giữa nhân viên Phục vụ và Thu ngân."""
    try:
        tables = table_model.list_tables()
        summary = table_model.summarize_tables(tables)
        payload = [
            {
                "SoBan": int(t["SoBan"]),
                "TenBan": t["TenBan"],
                "KhuVuc": t["KhuVuc"],
                "SoChoNgoi": int(t["SoChoNgoi"]),
                "TrangThai": t["TrangThai"],
                "MaDonHangHienTai": int(t["MaDonHangHienTai"]) if t.get("MaDonHangHienTai") else None,
                "NguoiCapNhat": t.get("NguoiCapNhat") or "",
                "GhiChu": t.get("GhiChu") or "",
            }
            for t in tables
        ]
        return jsonify({"summary": summary, "tables": payload})
    except AppDBError as exc:
        return jsonify({"error": exc.message}), 500


# --- Quản lý lịch Đặt tiệc Phòng VIP & Duyệt cọc (Thu ngân / Phục vụ / Quản lý) ---


@order_bp.route("/party/manage")
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def manage_parties():
    selected_status = (request.args.get("status") or "").strip()
    search = (request.args.get("q") or "").strip()
    try:
        bookings = party_model.list_party_bookings(status=selected_status or None, phone_or_id=search or None)
    except AppDBError as exc:
        flash(exc.message, "danger")
        bookings = []
    return render_template(
        "orders/party_manage.html",
        bookings=bookings,
        statuses=PARTY_BOOKING_STATUSES,
        deposit_statuses=PARTY_DEPOSIT_STATUSES,
        selected_status=selected_status,
        search=search,
    )


@order_bp.route("/party/<int:booking_id>/staff-update", methods=["POST"])
@role_required(ROLE_SERVER, ROLE_CASHIER, ROLE_MANAGER)
def update_party_booking_staff(booking_id: int):
    user = current_user()
    trang_thai_coc = (request.form.get("trang_thai_coc") or "").strip() or None
    trang_thai_lich = (request.form.get("trang_thai_lich") or "").strip() or None
    try:
        party_model.staff_update_party_booking(
            booking_id,
            int(user["MaNhanVien"]),
            trang_thai_coc=trang_thai_coc,
            trang_thai_lich=trang_thai_lich,
        )
        flash(f"Đã cập nhật lịch đặt tiệc Phòng VIP #DT{booking_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("order.manage_parties"))
