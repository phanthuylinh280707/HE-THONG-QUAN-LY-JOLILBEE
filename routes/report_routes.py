"""Controller Dashboard thống kê tổng quan, cảnh báo kho và xuất báo cáo PDF / Excel."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for

from config import ROLE_MANAGER
from models import inventory_model, report_model
from utils.auth import role_required
from utils.db import AppDBError
from utils.exporters import build_revenue_excel, build_revenue_pdf

report_bp = Blueprint("report", __name__, url_prefix="/reports")


@report_bp.route("")
@role_required(ROLE_MANAGER)
def dashboard():
    default_from, default_to = ("2026-11-23", "2026-11-25")
    try:
        default_from, default_to = report_model.get_default_report_date_range()
    except AppDBError:
        pass

    tu_ngay = (request.args.get("tu_ngay") or "").strip() or default_from
    den_ngay = (request.args.get("den_ngay") or "").strip() or default_to
    alert_date = (request.args.get("alert_date") or "").strip() or den_ngay

    try:
        kpis = report_model.get_kpi_counters()
        by_day, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        top_products = report_model.get_top_selling_products(tu_ngay, den_ngay, limit=5)
        top_combos = report_model.get_top_selling_combos(tu_ngay, den_ngay, limit=5)
        by_payment = report_model.get_revenue_by_payment_method(tu_ngay, den_ngay)
        low_alerts = inventory_model.list_low_stock_alerts(ref_date=alert_date)
        expiring_lots = inventory_model.list_expiring_lots(days=7, ref_date=alert_date)
    except AppDBError as exc:
        flash(exc.message, "danger")
        kpis, by_day, by_channel, top_products, top_combos, by_payment, low_alerts, expiring_lots = {}, [], [], [], [], [], [], []

    period_totals = {
        "SoHoaDon": sum(int(r.get("SoHoaDon") or 0) for r in by_day),
        "TongTienHang": sum(int(r.get("TongTienHang") or 0) for r in by_day),
        "TongGiamGia": sum(int(r.get("TongGiamGia") or 0) for r in by_day),
        "TongPhiGiao": sum(int(r.get("TongPhiGiao") or 0) for r in by_day),
        "DoanhThu": sum(int(r.get("DoanhThu") or 0) for r in by_day),
    }

    return render_template(
        "reports/dashboard.html",
        tu_ngay=tu_ngay,
        den_ngay=den_ngay,
        alert_date=alert_date,
        kpis=kpis,
        period_totals=period_totals,
        by_day=by_day,
        by_channel=by_channel,
        top_products=top_products,
        top_combos=top_combos,
        by_payment=by_payment,
        low_alerts=low_alerts,
        expiring_lots=expiring_lots,
    )


@report_bp.route("/export/excel")
@role_required(ROLE_MANAGER)
def export_excel():
    tu_ngay = (request.args.get("tu_ngay") or "2026-11-23").strip()
    den_ngay = (request.args.get("den_ngay") or "2026-11-25").strip()
    try:
        by_day, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        stream = build_revenue_excel(tu_ngay, den_ngay, by_day, by_channel)
        filename = f"BaoCaoDoanhThu_Jollibee_{tu_ngay}_den_{den_ngay}.xlsx"
        return send_file(
            stream,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("report.dashboard", tu_ngay=tu_ngay, den_ngay=den_ngay))


@report_bp.route("/export/pdf")
@role_required(ROLE_MANAGER)
def export_pdf():
    tu_ngay = (request.args.get("tu_ngay") or "2026-11-23").strip()
    den_ngay = (request.args.get("den_ngay") or "2026-11-25").strip()
    try:
        by_day, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        stream = build_revenue_pdf(tu_ngay, den_ngay, by_day, by_channel)
        filename = f"BaoCaoDoanhThu_Jollibee_{tu_ngay}_den_{den_ngay}.pdf"
        return send_file(
            stream,
            as_attachment=True,
            download_name=filename,
            mimetype="application/pdf",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("report.dashboard", tu_ngay=tu_ngay, den_ngay=den_ngay))
