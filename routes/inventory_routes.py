"""Controller quản lý kho nguyên vật liệu, NCC, công thức, nhập – xuất theo lô và hao hụt."""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import INGREDIENT_GROUPS, LOSS_REASONS, REPLENISH_STATUSES, ROLE_MANAGER, ROLE_WAREHOUSE
from models import inventory_model, menu_model
from utils.auth import current_user, role_required
from utils.db import AppDBError

inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@inventory_bp.route("")
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def overview():
    ref_date = (request.args.get("ref_date") or "").strip() or None
    warn_days_raw = (request.args.get("warn_days") or "7").strip()
    warn_days = int(warn_days_raw) if warn_days_raw.isdigit() and 1 <= int(warn_days_raw) <= 90 else 7
    try:
        stocks = inventory_model.list_stock_by_ingredient(ref_date=ref_date, warn_days=warn_days)
        lots = inventory_model.list_stock_by_lot(only_remaining=False, ref_date=ref_date, warn_days=warn_days)
        low_alerts = inventory_model.list_low_stock_alerts(ref_date=ref_date)
        expired_lots = inventory_model.list_expired_lots(ref_date=ref_date)
        expiring_lots = inventory_model.list_expiring_lots(days=warn_days, ref_date=ref_date)
        replenish_summary = inventory_model.count_replenishment_summary()
    except AppDBError as exc:
        flash(exc.message, "danger")
        stocks, lots, low_alerts, expired_lots, expiring_lots = [], [], [], [], []
        replenish_summary = {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}
    return render_template(
        "inventory/overview.html",
        stocks=stocks,
        lots=lots,
        low_alerts=low_alerts,
        expired_lots=expired_lots,
        expiring_lots=expiring_lots,
        replenish_summary=replenish_summary,
        ref_date=ref_date or "",
        warn_days=warn_days,
    )


# --- 22. Nguyên vật liệu, NCC, Cung cấp & Công thức ---


@inventory_bp.route("/ingredients", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def ingredients():
    if request.method == "POST":
        ten = (request.form.get("ten_nl") or "").strip()
        nhom = request.form.get("nhom_nl") or INGREDIENT_GROUPS[0]
        dvt = (request.form.get("don_vi_tinh") or "").strip()
        ton_min_raw = (request.form.get("ton_toi_thieu") or "0").strip()
        ghi_chu = (request.form.get("ghi_chu") or "").strip()
        try:
            ton_min = float(ton_min_raw)
            if not ten or not dvt:
                flash("Vui lòng nhập tên nguyên liệu và đơn vị tính.", "danger")
            else:
                inventory_model.create_ingredient(ten, nhom, dvt, ton_min, ghi_chu)
                flash(f"Đã thêm nguyên vật liệu '{ten}'.", "success")
                return redirect(url_for("inventory.ingredients"))
        except ValueError:
            flash("Mức tồn tối thiểu phải là số hợp lệ.", "danger")
        except AppDBError as exc:
            flash(exc.message, "danger")

    try:
        items = inventory_model.list_ingredients()
        stock_rows = inventory_model.list_stock_by_ingredient()
        stock_map = {int(s["MaNL"]): s for s in stock_rows}
    except AppDBError as exc:
        flash(exc.message, "danger")
        items, stock_map = [], {}
    return render_template("inventory/ingredients.html", ingredients=items, stock_map=stock_map, groups=INGREDIENT_GROUPS)


@inventory_bp.route("/ingredients/<int:nl_id>/update", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def update_ingredient(nl_id: int):
    ten = (request.form.get("ten_nl") or "").strip()
    nhom = request.form.get("nhom_nl") or INGREDIENT_GROUPS[0]
    dvt = (request.form.get("don_vi_tinh") or "").strip()
    ton_min_raw = (request.form.get("ton_toi_thieu") or "0").strip()
    ghi_chu = (request.form.get("ghi_chu") or "").strip()
    try:
        inventory_model.update_ingredient(nl_id, ten, nhom, dvt, float(ton_min_raw), ghi_chu)
        flash("Đã cập nhật nguyên vật liệu.", "success")
    except (ValueError, AppDBError) as exc:
        flash(exc.message if isinstance(exc, AppDBError) else "Dữ liệu không hợp lệ.", "danger")
    return redirect(url_for("inventory.ingredients"))


@inventory_bp.route("/suppliers", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def suppliers():
    if request.method == "POST":
        ten = (request.form.get("ten_ncc") or "").strip()
        dia_chi = (request.form.get("dia_chi") or "").strip()
        sdt = (request.form.get("sdt") or "").strip()
        nguoi_lh = (request.form.get("nguoi_lien_he") or "").strip()
        dieu_khoan = (request.form.get("dieu_khoan") or "").strip()
        ghi_chu = (request.form.get("ghi_chu") or "").strip()
        if not ten or not dia_chi or not sdt:
            flash("Vui lòng nhập đầy đủ tên, địa chỉ và số điện thoại nhà cung cấp.", "danger")
        else:
            try:
                inventory_model.create_supplier(ten, dia_chi, sdt, nguoi_lh, dieu_khoan, ghi_chu)
                flash(f"Đã thêm nhà cung cấp '{ten}'.", "success")
                return redirect(url_for("inventory.suppliers"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        supplier_list = inventory_model.list_suppliers()
        supplies = inventory_model.list_supplies()
        ingredients = inventory_model.list_ingredients()
    except AppDBError as exc:
        flash(exc.message, "danger")
        supplier_list, supplies, ingredients = [], [], []
    return render_template(
        "inventory/suppliers.html",
        suppliers=supplier_list,
        supplies=supplies,
        ingredients=ingredients,
    )


@inventory_bp.route("/supplies", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def upsert_supply():
    ncc_raw = request.form.get("ma_ncc") or ""
    nl_raw = request.form.get("ma_nl") or ""
    gia_raw = (request.form.get("gia_tham_khao") or "0").strip()
    la_chinh = request.form.get("la_ncc_chinh") == "1"
    tu_ngay = (request.form.get("hop_dong_tu") or "").strip() or None
    den_ngay = (request.form.get("hop_dong_den") or "").strip() or None
    if not ncc_raw.isdigit() or not nl_raw.isdigit() or not gia_raw.isdigit():
        flash("Vui lòng chọn NCC, nguyên liệu và giá tham khảo hợp lệ.", "danger")
    else:
        try:
            inventory_model.upsert_supply(int(ncc_raw), int(nl_raw), int(gia_raw), la_chinh, tu_ngay, den_ngay)
            flash("Đã lưu thông tin cung ứng nguyên liệu.", "success")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("inventory.suppliers"))


@inventory_bp.route("/recipes", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def recipes():
    if request.method == "POST":
        sp_raw = request.form.get("ma_sp") or ""
        nl_raw = request.form.get("ma_nl") or ""
        dm_raw = (request.form.get("dinh_muc") or "").strip()
        try:
            dm = float(dm_raw)
            if not sp_raw.isdigit() or not nl_raw.isdigit() or dm <= 0:
                flash("Vui lòng chọn món, nguyên liệu và định mức lớn hơn 0.", "danger")
            else:
                inventory_model.upsert_recipe(int(sp_raw), int(nl_raw), dm)
                flash("Đã lưu định mức công thức chế biến.", "success")
                return redirect(url_for("inventory.recipes"))
        except ValueError:
            flash("Định mức phải là số dương.", "danger")
        except AppDBError as exc:
            flash(exc.message, "danger")

    try:
        recipe_list = inventory_model.list_recipes()
        products = menu_model.list_products(only_active=False)
        ingredients = inventory_model.list_ingredients()
    except AppDBError as exc:
        flash(exc.message, "danger")
        recipe_list, products, ingredients = [], [], []
    return render_template(
        "inventory/recipes.html",
        recipes=recipe_list,
        products=products,
        ingredients=ingredients,
    )


@inventory_bp.route("/recipes/delete", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def delete_recipe():
    sp_raw = request.form.get("ma_sp") or ""
    nl_raw = request.form.get("ma_nl") or ""
    if sp_raw.isdigit() and nl_raw.isdigit():
        try:
            inventory_model.delete_recipe(int(sp_raw), int(nl_raw))
            flash("Đã xóa dòng định mức khỏi công thức.", "info")
        except AppDBError as exc:
            flash(exc.message, "danger")
    return redirect(url_for("inventory.recipes"))


# --- 23. Phiếu nhập kho theo lô & duyệt phiếu ---


@inventory_bp.route("/imports", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def imports():
    user = current_user()
    if request.method == "POST":
        ma_ncc_raw = request.form.get("ma_ncc") or ""
        ngay_nhap = (request.form.get("ngay_nhap") or "").strip() or None
        ghi_chu = (request.form.get("ghi_chu") or "").strip()

        nl_ids = request.form.getlist("ma_nl[]")
        qtys = request.form.getlist("so_luong[]")
        prices = request.form.getlist("don_gia[]")
        nsxs = request.form.getlist("ngay_sx[]")
        hsds = request.form.getlist("han_sd[]")

        lots = []
        for i in range(len(nl_ids)):
            if not nl_ids[i].isdigit() or i >= len(hsds) or not hsds[i].strip():
                continue
            try:
                sl = float(qtys[i])
                dg = int(prices[i])
            except (ValueError, IndexError):
                continue
            if sl <= 0 or dg < 0:
                continue
            lots.append(
                {
                    "MaNL": int(nl_ids[i]),
                    "SoLuongNhap": sl,
                    "DonGiaNhap": dg,
                    "NgaySanXuat": nsxs[i].strip() if i < len(nsxs) and nsxs[i].strip() else None,
                    "HanSuDung": hsds[i].strip(),
                }
            )

        if not ma_ncc_raw.isdigit() or not lots:
            flash("Vui lòng chọn nhà cung cấp và nhập ít nhất một lô hợp lệ có hạn sử dụng.", "danger")
        else:
            try:
                ma_pn = inventory_model.create_import_receipt(
                    int(ma_ncc_raw), int(user["MaNhanVien"]), ngay_nhap, ghi_chu, lots
                )
                flash(f"Đã lập phiếu nhập #{ma_pn} (trạng thái: Chờ duyệt — cần Quản lý duyệt để cộng tồn kho).", "success")
                return redirect(url_for("inventory.import_detail", pn_id=ma_pn))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        receipts = inventory_model.list_import_receipts()
        suppliers = inventory_model.list_suppliers()
        ingredients = inventory_model.list_ingredients()
    except AppDBError as exc:
        flash(exc.message, "danger")
        receipts, suppliers, ingredients = [], [], []
    today = date.today()
    prefill_nl = (request.args.get("ma_nl") or "").strip()
    prefill_ncc = (request.args.get("ma_ncc") or "").strip()
    prefill_qty = (request.args.get("qty") or "").strip()
    prefill_note = (request.args.get("note") or "").strip()
    return render_template(
        "inventory/imports.html",
        receipts=receipts,
        suppliers=suppliers,
        ingredients=ingredients,
        today_str=today.isoformat(),
        default_exp_str=(today + timedelta(days=30)).isoformat(),
        prefill_nl=int(prefill_nl) if prefill_nl.isdigit() else None,
        prefill_ncc=int(prefill_ncc) if prefill_ncc.isdigit() else None,
        prefill_qty=prefill_qty,
        prefill_note=prefill_note,
    )


@inventory_bp.route("/imports/<int:pn_id>/lots/<int:ma_lo>/expiry", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def update_import_lot_expiry(pn_id: int, ma_lo: int):
    ngay_sx = (request.form.get("ngay_sx") or "").strip() or None
    han_sd = (request.form.get("han_sd") or "").strip()
    try:
        inventory_model.update_import_lot_dates(pn_id, ma_lo, ngay_sx, han_sd)
        flash(f"Đã cập nhật ngày hết hạn cho lô #{ma_lo}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.import_detail", pn_id=pn_id))


@inventory_bp.route("/imports/<int:pn_id>")
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def import_detail(pn_id: int):
    try:
        receipt = inventory_model.get_import_receipt(pn_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("inventory.imports"))
    if not receipt:
        flash(f"Không tìm thấy phiếu nhập #{pn_id}.", "warning")
        return redirect(url_for("inventory.imports"))
    return render_template("inventory/import_detail.html", receipt=receipt)


@inventory_bp.route("/imports/<int:pn_id>/approve", methods=["POST"])
@role_required(ROLE_MANAGER)
def approve_import(pn_id: int):
    user = current_user()
    action = request.form.get("action") or "Đã duyệt"
    try:
        inventory_model.approve_import_receipt(pn_id, int(user["MaNhanVien"]), action)
        flash(f"Đã cập nhật phiếu nhập #{pn_id} sang trạng thái '{action}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.import_detail", pn_id=pn_id))


# --- 24. Xuất kho kiểm soát tồn theo lô & Hao hụt ---


@inventory_bp.route("/exports", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def exports():
    user = current_user()
    if request.method == "POST":
        ly_do = (request.form.get("ly_do_xuat") or "").strip() or "Chế biến theo đơn"
        nguoi_nhan = (request.form.get("nguoi_nhan") or "").strip()
        lot_ids = request.form.getlist("ma_lo[]")
        qtys = request.form.getlist("so_luong[]")

        items: list[tuple[int, float]] = []
        seen: set[int] = set()
        for i in range(len(lot_ids)):
            if not lot_ids[i].isdigit() or i >= len(qtys):
                continue
            try:
                sl = float(qtys[i])
            except ValueError:
                continue
            ma_lo = int(lot_ids[i])
            if sl > 0 and ma_lo not in seen:
                seen.add(ma_lo)
                items.append((ma_lo, sl))

        if not items:
            flash("Vui lòng chọn ít nhất một lô và số lượng xuất lớn hơn 0.", "danger")
        else:
            try:
                ma_px = inventory_model.create_export_receipt(ly_do, int(user["MaNhanVien"]), nguoi_nhan, items)
                flash(f"Đã lập phiếu xuất kho #{ma_px}.", "success")
                return redirect(url_for("inventory.exports"))
            except AppDBError as exc:
                flash(exc.message, "danger")

    try:
        receipts = inventory_model.list_export_receipts()
        available_lots = inventory_model.list_stock_by_lot(only_remaining=True)
        fefo_orders = inventory_model.list_orders_for_fefo_export(limit=30)
        recipe_products = inventory_model.list_products_with_recipes()
    except AppDBError as exc:
        flash(exc.message, "danger")
        receipts, available_lots, fefo_orders, recipe_products = [], [], [], []
    return render_template(
        "inventory/exports.html",
        receipts=receipts,
        available_lots=available_lots,
        fefo_orders=fefo_orders,
        recipe_products=recipe_products,
    )


@inventory_bp.route("/exports/fefo", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def export_by_recipe_fefo():
    """Lập phiếu xuất kho tự động theo định mức CONGTHUC & nguyên tắc FEFO (hết hạn trước - xuất trước)."""
    user = current_user()
    mode = (request.form.get("fefo_mode") or "order").strip()
    nguoi_nhan = (request.form.get("nguoi_nhan") or "").strip()
    ly_do = (request.form.get("ly_do_xuat") or "").strip()

    ma_don_hang: int | None = None
    ma_sp: int | None = None
    so_luong_sp = 1

    if mode == "order":
        raw_order = (request.form.get("ma_don_hang") or "").strip()
        if not raw_order.isdigit():
            flash("Vui lòng chọn đơn hàng cần xuất kho theo định mức FEFO.", "danger")
            return redirect(url_for("inventory.exports"))
        ma_don_hang = int(raw_order)
    else:
        raw_sp = (request.form.get("ma_sp") or "").strip()
        raw_qty = (request.form.get("so_luong_sp") or "1").strip()
        if not raw_sp.isdigit() or not raw_qty.isdigit() or int(raw_qty) <= 0:
            flash("Vui lòng chọn sản phẩm và số lượng phần (> 0) để xuất theo định mức FEFO.", "danger")
            return redirect(url_for("inventory.exports"))
        ma_sp = int(raw_sp)
        so_luong_sp = int(raw_qty)

    try:
        result = inventory_model.create_export_by_recipe_fefo(
            ma_nv_kho=int(user["MaNhanVien"]),
            ma_don_hang=ma_don_hang,
            ma_sp=ma_sp,
            so_luong_sp=so_luong_sp,
            nguoi_nhan=nguoi_nhan or None,
            ly_do_xuat=ly_do or None,
        )
        lot_parts = [
            f"Lô #{d['MaLo']} ({d['TenNL']}: {float(d['SoLuongXuat']):g} {d['DonViTinh']})"
            for d in result["ChiTiet"]
        ]
        summary = ", ".join(lot_parts[:5]) + ("..." if len(lot_parts) > 5 else "")
        flash(
            f"Đã tự động lập phiếu xuất kho FEFO #{result['MaPhieuXuat']} ({len(lot_parts)} dòng lô): {summary}.",
            "success",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.exports"))


@inventory_bp.route("/exports/<int:px_id>/confirm", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def confirm_export(px_id: int):
    try:
        inventory_model.confirm_export_receipt(px_id)
        flash(f"Đã xác nhận phiếu xuất kho #{px_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.exports"))


@inventory_bp.route("/losses", methods=["GET", "POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def losses():
    user = current_user()
    if request.method == "POST":
        ma_lo_raw = request.form.get("ma_lo") or ""
        sl_raw = (request.form.get("so_luong") or "").strip()
        ly_do = request.form.get("ly_do") or LOSS_REASONS[0]
        try:
            sl = float(sl_raw)
            if not ma_lo_raw.isdigit() or sl <= 0:
                flash("Vui lòng chọn lô hợp lệ và số lượng hao hụt lớn hơn 0.", "danger")
            else:
                inventory_model.create_loss(int(ma_lo_raw), sl, ly_do, int(user["MaNhanVien"]))
                flash("Đã ghi nhận hao hụt (chờ Quản lý phê duyệt).", "success")
                return redirect(url_for("inventory.losses"))
        except ValueError:
            flash("Số lượng hao hụt phải là số dương.", "danger")
        except AppDBError as exc:
            flash(exc.message, "danger")

    try:
        loss_list = inventory_model.list_losses()
        available_lots = inventory_model.list_stock_by_lot(only_remaining=True)
    except AppDBError as exc:
        flash(exc.message, "danger")
        loss_list, available_lots = [], []
    return render_template(
        "inventory/losses.html",
        losses=loss_list,
        available_lots=available_lots,
        reasons=LOSS_REASONS,
    )


@inventory_bp.route("/losses/<int:hh_id>/approve", methods=["POST"])
@role_required(ROLE_MANAGER)
def approve_loss(hh_id: int):
    user = current_user()
    try:
        inventory_model.approve_loss(hh_id, int(user["MaNhanVien"]))
        flash(f"Đã phê duyệt bản ghi hao hụt #{hh_id}.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.losses"))


# --- 25. Chu trình tiếp nhận & xuất bổ sung nguyên liệu theo yêu cầu từ Bếp ---


@inventory_bp.route("/requests")
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def kitchen_requests():
    selected_status = (request.args.get("status") or "").strip()
    try:
        requests_list = inventory_model.list_replenishment_requests(status=selected_status or None)
        available_lots = inventory_model.list_stock_by_lot(only_remaining=True)
        summary = inventory_model.count_replenishment_summary()
    except AppDBError as exc:
        flash(exc.message, "danger")
        requests_list, available_lots = [], []
        summary = {"ChoKhoXuLy": 0, "KhanCap": 0, "ChoBepXacNhan": 0, "ChoNhapNCC": 0}

    lots_by_nl: dict[int, list[dict]] = {}
    for lot in available_lots:
        if lot.get("ExpiryInfo", {}).get("code") == "expired":
            continue
        lots_by_nl.setdefault(int(lot["MaNL"]), []).append(lot)

    return render_template(
        "inventory/requests.html",
        requests_list=requests_list,
        lots_by_nl=lots_by_nl,
        statuses=REPLENISH_STATUSES,
        selected_status=selected_status,
        summary=summary,
    )


@inventory_bp.route("/requests/<int:req_id>/status", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def update_kitchen_request_status(req_id: int):
    user = current_user()
    trang_thai = (request.form.get("trang_thai") or "").strip()
    phan_hoi = (request.form.get("phan_hoi_kho") or "").strip()
    try:
        inventory_model.warehouse_update_replenishment_status(
            req_id, trang_thai, int(user["MaNhanVien"]), phan_hoi_kho=phan_hoi
        )
        flash(f"Đã cập nhật phiếu yêu cầu #{req_id} sang trạng thái '{trang_thai}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.kitchen_requests"))


@inventory_bp.route("/requests/<int:req_id>/fulfill", methods=["POST"])
@role_required(ROLE_WAREHOUSE, ROLE_MANAGER)
def fulfill_kitchen_request(req_id: int):
    user = current_user()
    ma_lo_raw = (request.form.get("ma_lo") or "").strip()
    sl_raw = (request.form.get("so_luong_thuc_xuat") or "").strip()
    phan_hoi = (request.form.get("phan_hoi_kho") or "").strip()

    custom_ma_lo = int(ma_lo_raw) if ma_lo_raw.isdigit() else None
    custom_qty = None
    if sl_raw:
        try:
            custom_qty = float(sl_raw)
        except ValueError:
            flash("Số lượng xuất không hợp lệ.", "danger")
            return redirect(url_for("inventory.kitchen_requests"))

    try:
        ma_px = inventory_model.warehouse_fulfill_replenishment_fefo(
            req_id,
            int(user["MaNhanVien"]),
            phan_hoi_kho=phan_hoi,
            custom_ma_lo=custom_ma_lo,
            so_luong_thuc_xuat=custom_qty,
        )
        flash(
            f"Đã tự động lập phiếu xuất kho #{ma_px} (theo lô FEFO) và chuyển phiếu #{req_id} sang 'Đã xuất sang bếp'!",
            "success",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("inventory.kitchen_requests"))
