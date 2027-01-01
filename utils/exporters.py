"""Xuất báo cáo doanh thu ra tệp Excel (.xlsx) và PDF (.pdf) có dấu tiếng Việt."""

from __future__ import annotations

import csv
import io
import os
from datetime import datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle

from utils.formatting import format_date, format_vnd


def _register_unicode_fonts() -> tuple[str, str]:
    """Đăng ký phông chữ TrueType hỗ trợ đầy đủ tiếng Việt cho ReportLab."""
    candidates = [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        (r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\tahomabd.ttf"),
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for regular_path, bold_path in candidates:
        if os.path.exists(regular_path):
            regular_name = "VNRegular"
            bold_name = "VNBold"
            if regular_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(regular_name, regular_path))
            if os.path.exists(bold_path):
                if bold_name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            else:
                bold_name = regular_name
            return regular_name, bold_name
    return "Helvetica", "Helvetica-Bold"


def build_revenue_excel(
    tu_ngay: str,
    den_ngay: str,
    by_day: list[dict[str, Any]],
    by_channel: list[dict[str, Any]],
) -> io.BytesIO:
    """Tạo file Excel (.xlsx) báo cáo doanh thu từ kết quả sp_ThongKeDoanhThu."""
    wb = Workbook()
    ws = wb.active
    ws.title = "DoanhThuTheoNgay"

    header_fill = PatternFill("solid", fgColor="C8102E")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Arial", size=14, bold=True, color="C8102E")
    bold_font = Font(name="Arial", size=10, bold=True)
    normal_font = Font(name="Arial", size=10)
    thin = Side(border_style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws["A1"] = "JOLLIBEE CHI NHÁNH 156 NGUYỄN HUỆ, HUẾ"
    ws["A1"].font = title_font
    ws["A2"] = f"BÁO CÁO THỐNG KÊ DOANH THU ({tu_ngay} đến {den_ngay})"
    ws["A2"].font = bold_font
    ws["A3"] = f"Ngày xuất báo cáo: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws["A3"].font = normal_font

    headers = ["Ngày", "Số hóa đơn", "Tổng tiền hàng (đ)", "Tổng giảm giá (đ)", "Tổng phí giao (đ)", "Doanh thu thực (đ)"]
    row_idx = 5
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    totals = [0, 0, 0, 0, 0]
    for item in by_day:
        row_idx += 1
        vals = [
            format_date(item.get("Ngay")),
            int(item.get("SoHoaDon") or 0),
            int(item.get("TongTienHang") or 0),
            int(item.get("TongGiamGia") or 0),
            int(item.get("TongPhiGiao") or 0),
            int(item.get("DoanhThu") or 0),
        ]
        for i in range(5):
            totals[i] += vals[i + 1]
        for col_idx, val in enumerate(vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx, value=val)
            c.font = normal_font
            c.border = border
            if col_idx >= 3:
                c.number_format = "#,##0"
                c.alignment = Alignment(horizontal="right")
            elif col_idx == 2:
                c.alignment = Alignment(horizontal="center")

    row_idx += 1
    total_row = ["TỔNG CỘNG"] + totals
    for col_idx, val in enumerate(total_row, start=1):
        c = ws.cell(row=row_idx, column=col_idx, value=val)
        c.font = bold_font
        c.border = border
        if col_idx >= 3:
            c.number_format = "#,##0"
            c.alignment = Alignment(horizontal="right")
        elif col_idx == 2:
            c.alignment = Alignment(horizontal="center")

    for col_letter, width in zip(["A", "B", "C", "D", "E", "F"], [16, 14, 22, 20, 20, 22]):
        ws.column_dimensions[col_letter].width = width

    # Sheet 2: Doanh thu theo kênh đặt hàng
    ws2 = wb.create_sheet("DoanhThuTheoKenh")
    ws2["A1"] = f"DOANH THU THEO KÊNH ĐẶT HÀNG ({tu_ngay} đến {den_ngay})"
    ws2["A1"].font = title_font
    ch_headers = ["Kênh đặt hàng", "Số hóa đơn", "Doanh thu (đ)"]
    for col_idx, text in enumerate(ch_headers, start=1):
        cell = ws2.cell(row=3, column=col_idx, value=text)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
        cell.border = border

    r = 3
    ch_hd = 0
    ch_dt = 0
    for item in by_channel:
        r += 1
        so_hd = int(item.get("SoHoaDon") or 0)
        dt = int(item.get("DoanhThu") or 0)
        ch_hd += so_hd
        ch_dt += dt
        for col_idx, val in enumerate([item.get("TenKenh"), so_hd, dt], start=1):
            c = ws2.cell(row=r, column=col_idx, value=val)
            c.font = normal_font
            c.border = border
            if col_idx == 3:
                c.number_format = "#,##0"
                c.alignment = Alignment(horizontal="right")
            elif col_idx == 2:
                c.alignment = Alignment(horizontal="center")

    r += 1
    for col_idx, val in enumerate(["TỔNG CỘNG", ch_hd, ch_dt], start=1):
        c = ws2.cell(row=r, column=col_idx, value=val)
        c.font = bold_font
        c.border = border
        if col_idx == 3:
            c.number_format = "#,##0"
            c.alignment = Alignment(horizontal="right")

    for col_letter, width in zip(["A", "B", "C"], [28, 16, 22]):
        ws2.column_dimensions[col_letter].width = width

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def build_revenue_pdf(
    tu_ngay: str,
    den_ngay: str,
    by_day: list[dict[str, Any]],
    by_channel: list[dict[str, Any]],
) -> io.BytesIO:
    """Tạo file PDF báo cáo doanh thu tiếng Việt từ kết quả sp_ThongKeDoanhThu."""
    regular_font, bold_font = _register_unicode_fonts()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )

    title_style = ParagraphStyle("TitleVN", fontName=bold_font, fontSize=14, textColor=colors.HexColor("#C8102E"), spaceAfter=4)
    sub_style = ParagraphStyle("SubVN", fontName=bold_font, fontSize=11, spaceBefore=10, spaceAfter=6)
    normal_style = ParagraphStyle("NormalVN", fontName=regular_font, fontSize=9.5, spaceAfter=4)

    elements: list[Any] = [
        Paragraph("JOLLIBEE — CHI NHÁNH 156 NGUYỄN HUỆ, HUẾ", title_style),
        Paragraph(f"BÁO CÁO THỐNG KÊ DOANH THU TỪ {tu_ngay} ĐẾN {den_ngay}", sub_style),
        Paragraph(f"Thời điểm xuất: {datetime.now().strftime('%d/%m/%Y %H:%M')}", normal_style),
        Spacer(1, 6),
        Paragraph("1. Doanh thu theo ngày", sub_style),
    ]

    day_rows: list[list[str]] = [["Ngày", "Số HĐ", "Tiền hàng", "Giảm giá", "Phí giao", "Doanh thu"]]
    totals = [0, 0, 0, 0, 0]
    for item in by_day:
        so_hd = int(item.get("SoHoaDon") or 0)
        th = int(item.get("TongTienHang") or 0)
        gg = int(item.get("TongGiamGia") or 0)
        pg = int(item.get("TongPhiGiao") or 0)
        dt = int(item.get("DoanhThu") or 0)
        totals[0] += so_hd
        totals[1] += th
        totals[2] += gg
        totals[3] += pg
        totals[4] += dt
        day_rows.append([format_date(item.get("Ngay")), str(so_hd), format_vnd(th), format_vnd(gg), format_vnd(pg), format_vnd(dt)])

    day_rows.append(["TỔNG CỘNG", str(totals[0]), format_vnd(totals[1]), format_vnd(totals[2]), format_vnd(totals[3]), format_vnd(totals[4])])

    t1 = Table(day_rows, colWidths=[26 * mm, 16 * mm, 35 * mm, 32 * mm, 32 * mm, 37 * mm])
    t1.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), bold_font),
                ("FONTNAME", (0, 1), (-1, -2), regular_font),
                ("FONTNAME", (0, -1), (-1, -1), bold_font),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C8102E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF3CD")),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t1)
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("2. Doanh thu theo kênh đặt hàng", sub_style))

    ch_rows: list[list[str]] = [["Kênh đặt hàng", "Số hóa đơn", "Doanh thu"]]
    ch_hd = 0
    ch_dt = 0
    for item in by_channel:
        so_hd = int(item.get("SoHoaDon") or 0)
        dt = int(item.get("DoanhThu") or 0)
        ch_hd += so_hd
        ch_dt += dt
        ch_rows.append([str(item.get("TenKenh") or ""), str(so_hd), format_vnd(dt)])
    ch_rows.append(["TỔNG CỘNG", str(ch_hd), format_vnd(ch_dt)])

    t2 = Table(ch_rows, colWidths=[80 * mm, 35 * mm, 63 * mm])
    t2.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), bold_font),
                ("FONTNAME", (0, 1), (-1, -2), regular_font),
                ("FONTNAME", (0, -1), (-1, -1), bold_font),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C8102E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF3CD")),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t2)

    doc.build(elements)
    buffer.seek(0)
    return buffer


def build_revenue_csv(
    tu_ngay: str,
    den_ngay: str,
    by_day: list[dict[str, Any]],
    by_channel: list[dict[str, Any]],
) -> io.BytesIO:
    """Tạo tệp CSV (UTF-8-SIG tương thích Excel tiếng Việt) cho báo cáo doanh thu."""
    text_io = io.StringIO()
    writer = csv.writer(text_io)
    writer.writerow(["JOLLIBEE CHI NHÁNH 156 NGUYỄN HUỆ, HUẾ"])
    writer.writerow([f"BÁO CÁO DOANH THU TỪ {tu_ngay} ĐẾN {den_ngay}"])
    writer.writerow([])
    writer.writerow(["1. DOANH THU THEO NGÀY"])
    writer.writerow(["Ngày", "Số hóa đơn", "Tổng tiền hàng (đ)", "Tổng giảm giá (đ)", "Tổng phí giao (đ)", "Doanh thu (đ)"])

    totals = [0, 0, 0, 0, 0]
    for item in by_day:
        vals = [
            int(item.get("SoHoaDon") or 0),
            int(item.get("TongTienHang") or 0),
            int(item.get("TongGiamGia") or 0),
            int(item.get("TongPhiGiao") or 0),
            int(item.get("DoanhThu") or 0),
        ]
        for i in range(5):
            totals[i] += vals[i]
        writer.writerow([format_date(item.get("Ngay"))] + vals)
    writer.writerow(["TỔNG CỘNG"] + totals)

    writer.writerow([])
    writer.writerow(["2. DOANH THU THEO KÊNH ĐẶT HÀNG"])
    writer.writerow(["Kênh đặt hàng", "Số hóa đơn", "Doanh thu (đ)"])
    ch_hd = 0
    ch_dt = 0
    for item in by_channel:
        so_hd = int(item.get("SoHoaDon") or 0)
        dt = int(item.get("DoanhThu") or 0)
        ch_hd += so_hd
        ch_dt += dt
        writer.writerow([item.get("TenKenh") or "", so_hd, dt])
    writer.writerow(["TỔNG CỘNG", ch_hd, ch_dt])

    raw = text_io.getvalue().encode("utf-8-sig")
    buffer = io.BytesIO(raw)
    buffer.seek(0)
    return buffer


def build_weekly_schedule_excel(timetable: dict[str, Any]) -> io.BytesIO:
    """Xuất Thời khóa biểu ca làm hằng tuần (.xlsx) gồm 2 sheet: Lịch tuần & Tổng hợp nhân sự/Xin nghỉ."""
    wb = Workbook()
    ws = wb.active
    ws.title = "ThoiKhoaBieuTuan"

    week = timetable["week"]
    shifts = timetable["shifts"]
    grid = timetable["grid"]
    staff_summary = timetable.get("staff_summary") or []
    leave_records = timetable.get("leave_records") or []

    header_fill = PatternFill("solid", fgColor="C8102E")
    sub_fill = PatternFill("solid", fgColor="FFF3CD")
    shift_fill = PatternFill("solid", fgColor="F8F9FA")
    leave_fill = PatternFill("solid", fgColor="FDE8E8")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Arial", size=14, bold=True, color="C8102E")
    bold_font = Font(name="Arial", size=10, bold=True)
    normal_font = Font(name="Arial", size=9)
    thin = Side(border_style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws["A1"] = "JOLLIBEE CHI NHÁNH 156 NGUYỄN HUỆ, HUẾ — THỜI KHÓA BIỂU CA LÀM HẰNG TUẦN"
    ws["A1"].font = title_font
    ws["A2"] = f"Tuần làm việc: {format_date(week['monday'])} đến {format_date(week['sunday'])}"
    ws["A2"].font = bold_font
    ws["A3"] = f"Xuất tự động lúc: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws["A3"].font = normal_font

    row_idx = 5
    ws.cell(row=row_idx, column=1, value="Ca làm việc").fill = header_fill
    ws.cell(row=row_idx, column=1).font = header_font
    ws.cell(row=row_idx, column=1).alignment = Alignment(horizontal="center", vertical="center")
    ws.cell(row=row_idx, column=1).border = border

    for idx, d in enumerate(week["days"], start=2):
        c = ws.cell(row=row_idx, column=idx, value=f"{d['weekday_vi']}\n({d['label_short']})")
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws.row_dimensions[row_idx].height = 30

    for ca in shifts:
        row_idx += 1
        ma_ca = int(ca["MaCa"])
        g_bd = str(ca["GioBatDau"])[:5]
        g_kt = str(ca["GioKetThuc"])[:5]
        c0 = ws.cell(row=row_idx, column=1, value=f"{ca['TenCa']}\n({g_bd} – {g_kt})")
        c0.fill = shift_fill
        c0.font = bold_font
        c0.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c0.border = border

        max_lines = 3
        for idx, d in enumerate(week["days"], start=2):
            entries = grid.get(ma_ca, {}).get(d["iso"], [])
            lines: list[str] = []
            for e in entries:
                role_tag = e["TenChucVu"]
                if e.get("TrangThaiCa") == "Xin nghỉ":
                    sub_txt = f" → Thay: {e['TenNguoiThayThe']}" if e.get("TenNguoiThayThe") else " (Chưa có người thay)"
                    lines.append(f"[XIN NGHỈ] {e['HoTen']} ({role_tag}){sub_txt}")
                elif e.get("TrangThaiCa") == "Trực thay":
                    lead = " ★Trưởng ca" if e.get("LaTruongCa") else ""
                    lines.append(f"[TRỰC THAY] {e['HoTen']} ({role_tag}{lead})")
                else:
                    lead = " ★Trưởng ca" if e.get("LaTruongCa") else ""
                    lines.append(f"• {e['HoTen']} ({role_tag}{lead})")
            max_lines = max(max_lines, len(lines) + 1)
            cell = ws.cell(row=row_idx, column=idx, value="\n".join(lines) if lines else "—")
            cell.font = normal_font
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            cell.border = border
        ws.row_dimensions[row_idx].height = max(55, max_lines * 15)

    ws.column_dimensions["A"].width = 20
    for col_letter in ["B", "C", "D", "E", "F", "G", "H"]:
        ws.column_dimensions[col_letter].width = 28

    ws2 = wb.create_sheet("TongHopNhanSu_XinNghi")
    ws2["A1"] = "TỔNG HỢP SỐ CA LÀM VIỆC THEO NHÂN VIÊN TRONG TUẦN"
    ws2["A1"].font = title_font

    sum_headers = ["Họ tên nhân viên", "Chức vụ", "Ca đi làm", "Ca trực thay", "Ca xin nghỉ", "Tổng ca thực tế"]
    for col_idx, text in enumerate(sum_headers, start=1):
        c = ws2.cell(row=3, column=col_idx, value=text)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border

    r2 = 3
    for s in staff_summary:
        r2 += 1
        vals = [s["HoTen"], s["TenChucVu"], s["DiLam"], s["TrucThay"], s["XinNghi"], s["ThucTe"]]
        for col_idx, v in enumerate(vals, start=1):
            c = ws2.cell(row=r2, column=col_idx, value=v)
            c.font = bold_font if col_idx == 6 else normal_font
            c.border = border
            if col_idx >= 3:
                c.alignment = Alignment(horizontal="center")

    r2 += 3
    ws2.cell(row=r2, column=1, value="DANH SÁCH XIN NGHỈ & ĐIỀU CHỈNH TRỰC THAY TRONG TUẦN").font = title_font
    r2 += 1
    leave_headers = ["Ngày làm", "Ca làm", "Nhân viên xin nghỉ", "Chức vụ", "Lý do nghỉ", "Người trực thay"]
    for col_idx, text in enumerate(leave_headers, start=1):
        c = ws2.cell(row=r2, column=col_idx, value=text)
        c.fill = sub_fill
        c.font = bold_font
        c.alignment = Alignment(horizontal="center")
        c.border = border

    for lv in leave_records:
        r2 += 1
        vals = [
            format_date(lv.get("NgayLam")),
            lv.get("TenCa"),
            lv.get("HoTen"),
            lv.get("TenChucVu"),
            lv.get("GhiChu") or "Xin nghỉ phép",
            lv.get("TenNguoiThayThe") or "Chưa phân công thay",
        ]
        for col_idx, v in enumerate(vals, start=1):
            c = ws2.cell(row=r2, column=col_idx, value=v)
            c.fill = leave_fill
            c.font = normal_font
            c.border = border

    for col_letter, width in zip(["A", "B", "C", "D", "E", "F"], [26, 20, 24, 18, 30, 24]):
        ws2.column_dimensions[col_letter].width = width

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def build_staff_payroll_excel(payroll_data: dict[str, Any]) -> io.BytesIO:
    """Xuất Báo cáo Doanh thu từng nhân viên & Bảng lương - thưởng - phạt tháng (.xlsx, chỉ Quản lý)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "LuongThuongDoanhThuNV"

    header_fill = PatternFill("solid", fgColor="C8102E")
    total_fill = PatternFill("solid", fgColor="FFF3CD")
    penalty_fill = PatternFill("solid", fgColor="FDE8E8")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Arial", size=14, bold=True, color="C8102E")
    bold_font = Font(name="Arial", size=10, bold=True)
    normal_font = Font(name="Arial", size=9)
    thin = Side(border_style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    month_str = payroll_data["month"]
    ws["A1"] = f"JOLLIBEE 156 NGUYỄN HUỆ, HUẾ — DOANH THU THU NGÂN, HIỆU SUẤT & BẢNG LƯƠNG THÁNG {month_str}"
    ws["A1"].font = title_font
    ws["A2"] = "Quy chế: Tăng ca ×2 · Lễ/Tết ×3 · Thu ngân thưởng 2% DT + mốc · Bộ phận khác thưởng Hiệu suất + 100k/ca trực thay · Top Chăm chỉ (+1Tr/600k/400k) · Phạt -200k/buổi nghỉ > 2"
    ws["A2"].font = bold_font

    headers = [
        "Nhân viên",
        "Chức vụ",
        "Lương/ca (đ)",
        "Ca ×1",
        "TC ×2",
        "Lễ ×3",
        "Trực thay",
        "Nghỉ",
        "Điểm CC",
        "Doanh thu Thu ngân (đ)",
        "Cơ sở Hiệu suất",
        "Tổng lương ca (đ)",
        "Thưởng DT (đ)",
        "Thưởng Hiệu suất/Thay (đ)",
        "Thưởng CC & Top (đ)",
        "Phạt nghỉ (đ)",
        "Thực lĩnh (đ)",
    ]
    r = 4
    for col_idx, text in enumerate(headers, start=1):
        c = ws.cell(row=r, column=col_idx, value=text)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws.row_dimensions[r].height = 30

    for item in payroll_data.get("rows") or []:
        r += 1
        vals = [
            item["HoTen"],
            item["TenChucVu"],
            item["LuongTheoCa"],
            item["CaThuong"],
            item["CaTangCaX2"],
            item["CaLeTetX3"],
            item.get("SoCaTrucThay", 0),
            item["SoBuoiNghi"],
            item.get("DiemChamChi", 0),
            item["DoanhThuThang"] if item.get("LaKhoiDoanhThu") else 0,
            item.get("CoSoHieuSuat", ""),
            item["TongLuongCa"],
            item.get("ThuongDoanhThu", 0),
            item.get("ThuongHieuSuat", 0),
            item.get("ThuongChuyenCan", 0) + item.get("ThuongChamChiNhat", 0),
            item["PhatNghiNhieu"],
            item["ThucLinh"],
        ]
        for col_idx, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=col_idx, value=v)
            c.font = bold_font if col_idx == 17 else normal_font
            c.border = border
            if item["PhatNghiNhieu"] > 0 and col_idx in (8, 16):
                c.fill = penalty_fill
            if col_idx in (3, 10, 12, 13, 14, 15, 16, 17):
                c.number_format = "#,##0"
                c.alignment = Alignment(horizontal="right")
            elif col_idx in (4, 5, 6, 7, 8, 9):
                c.alignment = Alignment(horizontal="center")

    r += 1
    totals = payroll_data.get("totals") or {}
    t_vals = [
        "TỔNG CỘNG TOÀN CHI NHÁNH",
        "",
        "",
        "",
        totals.get("TongCaTangCa", 0),
        totals.get("TongCaLeTet", 0),
        totals.get("TongCaTrucThay", 0),
        totals.get("TongBuoiNghi", 0),
        "",
        totals.get("TongDoanhThu", 0),
        "",
        totals.get("TongLuongCa", 0),
        totals.get("TongThuongDoanhThu", 0),
        totals.get("TongThuongHieuSuat", 0),
        totals.get("TongThuongChamChi", 0),
        totals.get("TongPhat", 0),
        totals.get("TongThucLinh", 0),
    ]
    for col_idx, v in enumerate(t_vals, start=1):
        c = ws.cell(row=r, column=col_idx, value=v)
        c.fill = total_fill
        c.font = bold_font
        c.border = border
        if col_idx in (10, 12, 13, 14, 15, 16, 17):
            c.number_format = "#,##0"
            c.alignment = Alignment(horizontal="right")
        elif col_idx in (5, 6, 7, 8):
            c.alignment = Alignment(horizontal="center")

    widths = [24, 18, 13, 9, 9, 9, 10, 9, 10, 20, 28, 17, 15, 20, 17, 15, 18]
    for idx, w in enumerate(widths, start=1):
        col_letter = chr(ord("A") + idx - 1)
        ws.column_dimensions[col_letter].width = w

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
