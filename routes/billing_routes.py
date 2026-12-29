"""Controller lập hóa đơn (sp_LapHoaDon), thanh toán, đối soát đối tác và in hóa đơn."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from config import PAYMENT_METHODS, PAYMENT_STATUSES, ROLE_CASHIER, ROLE_MANAGER
from models import billing_model, menu_model, order_model
from utils.auth import current_user, role_required
from utils.db import AppDBError

billing_bp = Blueprint("billing", __name__)


@billing_bp.route("/orders/<int:order_id>/invoice", methods=["GET", "POST"])
@role_required(ROLE_CASHIER, ROLE_MANAGER)
def create_invoice(order_id: int):
    user = current_user()
    if request.method == "POST":
        phuong_thuc = request.form.get("phuong_thuc") or "Tiền mặt"
        ma_km_raw = (request.form.get("ma_km") or "").strip()
        ma_km = int(ma_km_raw) if ma_km_raw.isdigit() else None
        ma_tham_chieu = (request.form.get("ma_tham_chieu") or "").strip()

        try:
            ma_hd = billing_model.create_invoice_via_sp(
                ma_don_hang=order_id,
                ma_nhan_vien_lap=int(user["MaNhanVien"]),
                phuong_thuc=phuong_thuc,
                ma_km=ma_km,
                ma_tham_chieu=ma_tham_chieu or None,
            )
            flash(f"Đã lập hóa đơn #{ma_hd} và ghi nhận thanh toán thành công!", "success")
            return redirect(url_for("billing.invoice_print", invoice_id=ma_hd))
        except AppDBError as exc:
            flash(exc.message, "danger")

    try:
        order = order_model.get_order_detail(order_id)
        if not order:
            flash(f"Không tìm thấy đơn hàng #{order_id}.", "warning")
            return redirect(url_for("order.list_orders"))
        if order.get("HoaDon"):
            flash("Đơn hàng này đã được lập hóa đơn.", "info")
            return redirect(url_for("billing.invoice_print", invoice_id=order["HoaDon"]["MaHoaDon"]))
        promos = menu_model.list_invoice_promotions()
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("order.list_orders"))

    est_total = int(order.get("TamTinh") or 0) + (
        int(order["GiaoHang"]["PhiGiaoHang"]) if order.get("GiaoHang") else 0
    )
    vat_info = billing_model.compute_vat_breakdown(est_total)

    return render_template(
        "billing/invoice_create.html",
        order=order,
        promos=promos,
        payment_methods=PAYMENT_METHODS,
        vat_info=vat_info,
    )


@billing_bp.route("/billing/invoices")
@role_required(ROLE_CASHIER, ROLE_MANAGER)
def list_invoices():
    search = (request.args.get("q") or "").strip()
    try:
        invoices = billing_model.list_invoices(search=search or None)
    except AppDBError as exc:
        flash(exc.message, "danger")
        invoices = []
    return render_template("billing/invoices.html", invoices=invoices, search=search)


@billing_bp.route("/billing/invoices/<int:invoice_id>/print")
@role_required(ROLE_CASHIER, ROLE_MANAGER)
def invoice_print(invoice_id: int):
    try:
        inv = billing_model.get_invoice_for_print(invoice_id)
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("billing.list_invoices"))
    if not inv:
        flash(f"Không tìm thấy hóa đơn #{invoice_id}.", "warning")
        return redirect(url_for("billing.list_invoices"))
    return render_template("billing/invoice_print.html", inv=inv)


@billing_bp.route("/billing/payments")
@role_required(ROLE_CASHIER, ROLE_MANAGER)
def list_payments():
    status = request.args.get("status") or ""
    try:
        payments = billing_model.list_payments(status=status or None)
    except AppDBError as exc:
        flash(exc.message, "danger")
        payments = []
    return render_template(
        "billing/payments.html",
        payments=payments,
        statuses=PAYMENT_STATUSES,
        selected_status=status,
    )


@billing_bp.route("/billing/payments/<int:payment_id>/reconcile", methods=["POST"])
@role_required(ROLE_CASHIER, ROLE_MANAGER)
def reconcile_payment(payment_id: int):
    new_status = request.form.get("trang_thai") or ""
    if new_status not in PAYMENT_STATUSES:
        flash("Trạng thái thanh toán không hợp lệ.", "danger")
        return redirect(url_for("billing.list_payments"))
    try:
        billing_model.update_payment_status(payment_id, new_status)
        flash(f"Đã cập nhật giao dịch thanh toán #{payment_id} sang '{new_status}'.", "success")
    except AppDBError as exc:
        flash(exc.message, "danger")
    return redirect(url_for("billing.list_payments"))
