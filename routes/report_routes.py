"""Controller Dashboard thống kê tổng quan, Báo cáo doanh thu chi tiết và xuất PDF / Excel / CSV."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for

from config import ROLE_MANAGER
from models import inventory_model, order_model, payroll_model, report_model
from utils.auth import role_required
from utils.db import AppDBError
from utils.exporters import build_revenue_csv, build_revenue_excel, build_revenue_pdf, build_staff_payroll_excel

report_bp = Blueprint("report", __name__, url_prefix="/reports")


def _resolve_dates() -> tuple[str, str]:
    default_from, default_to = ("2026-11-23", "2026-11-25")
    try:
        default_from, default_to = report_model.get_default_report_date_range()
    except AppDBError:
        pass
    tu_ngay = (request.args.get("tu_ngay") or "").strip() or default_from
    den_ngay = (request.args.get("den_ngay") or "").strip() or default_to
    return tu_ngay, den_ngay


@report_bp.route("")
@role_required(ROLE_MANAGER)
def dashboard():
    tu_ngay, den_ngay = _resolve_dates()
    alert_date = (request.args.get("alert_date") or "").strip() or den_ngay

    try:
        kpis = report_model.get_kpi_counters()
        by_day, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        top_products = report_model.get_top_selling_products(tu_ngay, den_ngay, limit=5)
        top_combos = report_model.get_top_selling_combos(tu_ngay, den_ngay, limit=5)
        by_payment = report_model.get_revenue_by_payment_method(tu_ngay, den_ngay)
        low_alerts = inventory_model.list_low_stock_alerts(ref_date=alert_date)
        expiring_lots = inventory_model.list_expiring_lots(days=7, ref_date=alert_date)
        monthly_comparison = report_model.get_monthly_revenue_comparison()
        quarterly_comparison = report_model.get_quarterly_revenue_comparison()
    except AppDBError as exc:
        flash(exc.message, "danger")
        kpis, by_day, by_channel, top_products, top_combos, by_payment, low_alerts, expiring_lots = {}, [], [], [], [], [], [], []
        monthly_comparison, quarterly_comparison = [], []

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
        monthly_comparison=monthly_comparison,
        quarterly_comparison=quarterly_comparison,
    )


@report_bp.route("/revenue")
@role_required(ROLE_MANAGER)
def revenue():
    """Trang Báo cáo doanh thu chuyên sâu: theo Ngày/Tháng/Quý, Kênh, Nhóm hàng, Thanh toán & Bảng kê HĐ."""
    tu_ngay, den_ngay = _resolve_dates()
    group_by = request.args.get("group_by") or "day"
    if group_by not in ("day", "month", "quarter"):
        group_by = "day"
    channel_raw = (request.args.get("channel") or "").strip()
    channel_id = int(channel_raw) if channel_raw.isdigit() else None

    try:
        channels = order_model.list_channels()
        by_period = report_model.get_revenue_by_period(tu_ngay, den_ngay, group_by=group_by, channel_id=channel_id)
        _, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        by_category = report_model.get_revenue_by_category(tu_ngay, den_ngay, channel_id=channel_id)
        by_payment = report_model.get_revenue_by_payment_method(tu_ngay, den_ngay, channel_id=channel_id)
        invoices = report_model.list_revenue_invoices(tu_ngay, den_ngay, channel_id=channel_id)
        monthly_comparison = report_model.get_monthly_revenue_comparison(channel_id=channel_id)
        quarterly_comparison = report_model.get_quarterly_revenue_comparison(channel_id=channel_id)
        best_sellers = report_model.get_best_sellers(limit=8, tu_ngay=tu_ngay, den_ngay=den_ngay)
        if not best_sellers:
            best_sellers = report_model.get_best_sellers(limit=8)
    except AppDBError as exc:
        flash(exc.message, "danger")
        channels, by_period, by_channel, by_category, by_payment, invoices = [], [], [], [], [], []
        monthly_comparison, quarterly_comparison, best_sellers = [], [], []

    total_hd = sum(int(r.get("SoHoaDon") or 0) for r in by_period)
    total_dt = sum(int(r.get("DoanhThu") or 0) for r in by_period)
    summary = {
        "SoHoaDon": total_hd,
        "TongTienHang": sum(int(r.get("TongTienHang") or 0) for r in by_period),
        "TongGiamGia": sum(int(r.get("TongGiamGia") or 0) for r in by_period),
        "TongPhiGiao": sum(int(r.get("TongPhiGiao") or 0) for r in by_period),
        "DoanhThu": total_dt,
        "TrungBinhHoaDon": round(total_dt / total_hd) if total_hd > 0 else 0,
    }

    return render_template(
        "reports/revenue.html",
        tu_ngay=tu_ngay,
        den_ngay=den_ngay,
        group_by=group_by,
        selected_channel=channel_id,
        channels=channels,
        summary=summary,
        by_period=by_period,
        by_channel=by_channel,
        by_category=by_category,
        by_payment=by_payment,
        invoices=invoices,
        monthly_comparison=monthly_comparison,
        quarterly_comparison=quarterly_comparison,
        best_sellers=best_sellers,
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
        return redirect(url_for("report.revenue", tu_ngay=tu_ngay, den_ngay=den_ngay))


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
        return redirect(url_for("report.revenue", tu_ngay=tu_ngay, den_ngay=den_ngay))


@report_bp.route("/export/csv")
@role_required(ROLE_MANAGER)
def export_csv():
    tu_ngay = (request.args.get("tu_ngay") or "2026-11-23").strip()
    den_ngay = (request.args.get("den_ngay") or "2026-11-25").strip()
    try:
        by_day, by_channel = report_model.get_revenue_report_via_sp(tu_ngay, den_ngay)
        stream = build_revenue_csv(tu_ngay, den_ngay, by_day, by_channel)
        filename = f"BaoCaoDoanhThu_Jollibee_{tu_ngay}_den_{den_ngay}.csv"
        return send_file(
            stream,
            as_attachment=True,
            download_name=filename,
            mimetype="text/csv; charset=utf-8",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("report.revenue", tu_ngay=tu_ngay, den_ngay=den_ngay))


@report_bp.route("/staff-payroll")
@role_required(ROLE_MANAGER)
def staff_payroll():
    """Thống kê doanh thu theo từng nhân viên & Bảng lương - thưởng - phạt tháng (CHỈ QUẢN LÝ)."""
    month_param = (request.args.get("month") or "").strip() or None
    try:
        data = payroll_model.get_monthly_staff_revenue_and_payroll(month_param)
    except AppDBError as exc:
        flash(exc.message, "danger")
        m_key, s_iso, e_iso = payroll_model.resolve_month_bounds(month_param)
        data = {
            "month": m_key,
            "start_date": s_iso,
            "end_date": e_iso,
            "rows": [],
            "top_revenue": [],
            "totals": {"TongDoanhThu": 0, "TongHoaDon": 0, "TongLuongCa": 0, "TongLuongX2": 0, "TongLuongX3": 0, "TongThuong": 0, "TongPhat": 0, "TongThucLinh": 0, "SoNVPhatNghi": 0},
            "rules": {
                "max_free_leaves": payroll_model.MAX_FREE_LEAVES_PER_MONTH,
                "leave_penalty": payroll_model.LEAVE_PENALTY_PER_DAY,
                "attendance_min_shifts": payroll_model.ATTENDANCE_MIN_SHIFTS,
                "attendance_bonus": payroll_model.ATTENDANCE_BONUS_VND,
                "commission_pct": int(payroll_model.REVENUE_COMMISSION_RATE * 100),
            },
        }
    return render_template("reports/staff_payroll.html", data=data)


@report_bp.route("/staff-payroll/export/excel")
@role_required(ROLE_MANAGER)
def export_staff_payroll_excel():
    """Xuất Excel bảng doanh thu nhân viên & bảng lương tháng (CHỈ QUẢN LÝ)."""
    month_param = (request.args.get("month") or "").strip() or None
    try:
        data = payroll_model.get_monthly_staff_revenue_and_payroll(month_param)
        stream = build_staff_payroll_excel(data)
        filename = f"BangLuong_DoanhThuNhanVien_Jollibee_{data['month']}.xlsx"
        return send_file(
            stream,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except AppDBError as exc:
        flash(exc.message, "danger")
        return redirect(url_for("report.staff_payroll", month=month_param))
