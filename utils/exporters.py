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
