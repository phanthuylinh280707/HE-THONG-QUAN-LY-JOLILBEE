"""Bộ kiểm thử tự động cho Website Quản lý Jollibee (Flask MVC).

Bao phủ xác thực, phân quyền RBAC (TC01–TC03), bảo vệ CSRF, dịch mã lỗi SQL (TC04–TC18),
giao diện công khai và xuất báo cáo Excel/PDF (TC19–TC20).
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

# Đảm bảo import được từ thư mục dự án
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from app import create_app
from config import ROLE_CASHIER, ROLE_KITCHEN, ROLE_MANAGER, ROLE_SECURITY, ROLE_SERVER, ROLE_WAREHOUSE
from utils.auth import hash_password, verify_password
from utils.db import AppDBError, translate_sql_error
from utils.exporters import build_revenue_csv, build_revenue_excel, build_revenue_pdf
from utils.payment import build_payment_reference, normalize_payment_method, validate_card_metadata
from utils.uploads import ImageUploadError, resolve_image_url, save_uploaded_image


SAMPLE_SHA256 = "707decd41e2cd8af7774cbe492c7bf4ae8f740445d8f7a283eff476bc03a81da"


class JollibeeWebTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app({"TESTING": True, "CSRF_ENABLED": False, "SECRET_KEY": "test-secret"})
        self.client = self.app.test_client()

    def _login_as(self, emp_id: int, name: str, role: str) -> None:
        with self.client.session_transaction() as sess:
            sess["user"] = {
                "MaNhanVien": emp_id,
                "HoTen": name,
                "TenDangNhap": f"nv0{emp_id}",
                "MaChucVu": 1,
                "TenChucVu": role,
                "MoTaQuyen": "",
            }

    # --- 1. Kiểm thử băm & xác thực mật khẩu ---

    def test_password_hashing_and_legacy_sha256(self) -> None:
        self.assertTrue(verify_password("Jollibee@123", SAMPLE_SHA256))
        self.assertFalse(verify_password("WrongPass", SAMPLE_SHA256))

        bc_hash = hash_password("MatKhauMoi@2026")
        self.assertTrue(bc_hash.startswith("$2"))
        self.assertTrue(verify_password("MatKhauMoi@2026", bc_hash))
        self.assertFalse(verify_password("Jollibee@123", bc_hash))

    # --- 2. TC01 & TC02: Đăng nhập đúng / sai / nghỉ việc / bảo vệ ---

    @patch("models.auth_model.find_employee_for_login")
    def test_tc01_login_success_cashier(self, mock_find) -> None:
        mock_find.return_value = {
            "MaNhanVien": 2,
            "HoTen": "Trần Thị Mai",
            "TenDangNhap": "nv02",
            "MatKhau": SAMPLE_SHA256,
            "TrangThai": "Đang làm việc",
            "MaChucVu": 2,
            "TenChucVu": ROLE_CASHIER,
            "MoTaQuyen": "Tạo đơn, lập hóa đơn",
        }
        res = self.client.post("/login", data={"username": "nv02", "password": "Jollibee@123"})
        self.assertEqual(res.status_code, 302)
        self.assertIn("/orders", res.location)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess["user"]["TenDangNhap"], "nv02")
            self.assertNotIn("MatKhau", sess["user"])

    @patch("models.auth_model.find_employee_for_login")
    def test_tc02_login_wrong_password_no_session(self, mock_find) -> None:
        mock_find.return_value = {
            "MaNhanVien": 2,
            "HoTen": "Trần Thị Mai",
            "TenDangNhap": "nv02",
            "MatKhau": SAMPLE_SHA256,
            "TrangThai": "Đang làm việc",
            "MaChucVu": 2,
            "TenChucVu": ROLE_CASHIER,
            "MoTaQuyen": "",
        }
        res = self.client.post("/login", data={"username": "nv02", "password": "SaiMatKhau"})
        self.assertEqual(res.status_code, 401)
        with self.client.session_transaction() as sess:
            self.assertNotIn("user", sess)

    @patch("models.auth_model.find_employee_for_login")
    def test_login_blocked_for_inactive_and_security(self, mock_find) -> None:
        mock_find.return_value = {
            "MaNhanVien": 12,
            "HoTen": "Phan Thị Ngọc",
            "TenDangNhap": "nv12",
            "MatKhau": SAMPLE_SHA256,
            "TrangThai": "Đã nghỉ việc",
            "MaChucVu": 2,
            "TenChucVu": ROLE_CASHIER,
            "MoTaQuyen": "",
        }
        res = self.client.post("/login", data={"username": "nv12", "password": "Jollibee@123"})
        self.assertEqual(res.status_code, 403)

        mock_find.return_value["TrangThai"] = "Đang làm việc"
        mock_find.return_value["TenChucVu"] = ROLE_SECURITY
        res2 = self.client.post("/login", data={"username": "nv11", "password": "Jollibee@123"})
        self.assertEqual(res2.status_code, 403)

    # --- 3. TC03: Phân quyền RBAC phía server ---

    def test_tc03_rbac_kitchen_denied_promotions_and_reports(self) -> None:
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        self.assertEqual(self.client.get("/admin/promotions").status_code, 403)
        self.assertEqual(self.client.get("/reports").status_code, 403)
        self.assertEqual(self.client.get("/inventory").status_code, 403)

    def test_rbac_warehouse_cannot_approve_import(self) -> None:
        self._login_as(8, "Bùi Thị Thu", ROLE_WAREHOUSE)
        res = self.client.post("/inventory/imports/6/approve", data={"action": "Đã duyệt"})
        self.assertEqual(res.status_code, 403)

    def test_rbac_anonymous_redirected_to_login(self) -> None:
        res = self.client.get("/reports")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.location)

    # --- 4. Bảo vệ CSRF ---

    def test_csrf_blocks_post_without_token(self) -> None:
        csrf_app = create_app({"TESTING": True, "CSRF_ENABLED": True, "SECRET_KEY": "csrf-secret"})
        client = csrf_app.test_client()
        res = client.post("/login", data={"username": "nv01", "password": "Jollibee@123"})
        self.assertEqual(res.status_code, 400)

    # --- 5. Giao diện công khai & Giỏ hàng ---

    @patch("models.report_model.get_best_sellers", return_value=[])
    @patch("models.customer_model.list_public_reviews", return_value=[])
    @patch("models.customer_model.get_rating_summary", return_value={"TongDanhGia": 0, "DiemTrungBinh": 0.0, "Breakdown": [(5, 0, 0)]})
    @patch("models.menu_model.list_invoice_promotions", return_value=[])
    @patch("models.menu_model.list_promotions", return_value=[])
    @patch("models.menu_model.list_combos", return_value=[])
    @patch("models.menu_model.list_products", return_value=[])
    @patch("models.menu_model.list_categories", return_value=[])
    def test_public_home_and_menu_render(self, *_mocks) -> None:
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/menu").status_code, 200)
        self.assertEqual(self.client.get("/track").status_code, 200)
        self.assertEqual(self.client.get("/feedback").status_code, 200)

    @patch("models.menu_model.get_product")
    def test_cart_add_active_and_reject_stopped_product(self, mock_get_sp) -> None:
        mock_get_sp.return_value = {"MaSP": 1, "TenSP": "Gà giòn", "DonGia": 39000, "TrangThai": "Đang bán"}
        res = self.client.post("/cart/add", data={"kind": "product", "item_id": "1", "so_luong": "2"})
        self.assertEqual(res.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertEqual(len(sess["cart"]), 1)
            self.assertEqual(sess["cart"][0]["SoLuong"], 2)

        # TC06: Chặn món ngừng bán
        mock_get_sp.return_value = {"MaSP": 20, "TenSP": "Gà viên popcorn", "DonGia": 38000, "TrangThai": "Ngừng bán"}
        self.client.post("/cart/add", data={"kind": "product", "item_id": "20", "so_luong": "1"})
        with self.client.session_transaction() as sess:
            self.assertEqual(len(sess["cart"]), 1)

    # --- 6. Dịch mã lỗi SQL nghiệp vụ (TC05–TC18) ---

    def test_sql_error_translation_for_business_rules(self) -> None:
        cases = [
            ("(50040) Không thể thêm món", 50040, "ngừng bán"),
            ("(50041) Không được sửa đơn giá", 50041, "đơn giá"),
            ("(50012) Hủy đơn cần duyệt", 50012, "Quản lý"),
            ("(50013) Nhảy bước", 50013, "tuần tự"),
            ("(50021) Lập hóa đơn trùng", 50021, "trùng"),
            ("(50022) Khuyến mãi không đủ ĐK", 50022, "Khuyến mãi"),
            ("(50050) Lô chưa duyệt", 50050, "chưa được duyệt"),
            ("(50051) Xuất vượt tồn", 50051, "vượt quá"),
            ("(2627) Violation of UNIQUE KEY UQ_KHACHHANG_SoDienThoai", 2627, "Số điện thoại"),
            ("(547) CHECK constraint CK_DONHANG_NghiepVu1", 547, "số bàn"),
            ("(547) DELETE statement conflicted with the REFERENCE constraint", 547, "Không thể xóa"),
        ]
        for raw, expected_code, keyword in cases:
            err = translate_sql_error(Exception(raw))
            self.assertEqual(err.code, expected_code)
            self.assertIn(keyword.lower(), err.message.lower())

    # --- 7. TC19 & TC20: Dashboard & Xuất báo cáo PDF/Excel ---

    def test_tc19_tc20_excel_and_pdf_exporters(self) -> None:
        by_day = [
            {"Ngay": date(2026, 11, 23), "SoHoaDon": 7, "TongTienHang": 1272000, "TongGiamGia": 65288, "TongPhiGiao": 30000, "DoanhThu": 1236712},
            {"Ngay": date(2026, 11, 24), "SoHoaDon": 5, "TongTienHang": 636000, "TongGiamGia": 25700, "TongPhiGiao": 35000, "DoanhThu": 645300},
        ]
        by_channel = [
            {"TenKenh": "Tại quầy", "SoHoaDon": 8, "DoanhThu": 1017312},
            {"TenKenh": "GrabFood", "SoHoaDon": 1, "DoanhThu": 344000},
            {"TenKenh": "Ứng dụng Jollibee", "SoHoaDon": 1, "DoanhThu": 233000},
            {"TenKenh": "ShopeeFood", "SoHoaDon": 1, "DoanhThu": 153700},
            {"TenKenh": "Website", "SoHoaDon": 1, "DoanhThu": 134000},
        ]

        xlsx_stream = build_revenue_excel("2026-11-23", "2026-11-25", by_day, by_channel)
        wb = load_workbook(xlsx_stream)
        self.assertEqual(wb.sheetnames, ["DoanhThuTheoNgay", "DoanhThuTheoKenh"])
        ws = wb["DoanhThuTheoNgay"]
        # Dòng tổng cộng (hàng 8): 12 hóa đơn, tổng doanh thu 1.882.012 đ
        self.assertEqual(ws["B8"].value, 12)
        self.assertEqual(ws["F8"].value, 1882012)

        pdf_stream = build_revenue_pdf("2026-11-23", "2026-11-25", by_day, by_channel)
        pdf_bytes = pdf_stream.read()
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 1500)

        csv_stream = build_revenue_csv("2026-11-23", "2026-11-25", by_day, by_channel)
        csv_text = csv_stream.read().decode("utf-8-sig")
        self.assertIn("TỔNG CỘNG,12,", csv_text)
        self.assertIn("1882012", csv_text)
        self.assertIn("GrabFood", csv_text)

    @patch("models.report_model.get_best_sellers", return_value=[])
    @patch("models.report_model.get_quarterly_revenue_comparison", return_value=[])
    @patch("models.report_model.get_monthly_revenue_comparison", return_value=[])
    @patch("models.report_model.list_revenue_invoices", return_value=[])
    @patch("models.report_model.get_revenue_by_payment_method", return_value=[])
    @patch("models.report_model.get_revenue_by_category", return_value=[])
    @patch("models.report_model.get_revenue_report_via_sp", return_value=([], []))
    @patch(
        "models.report_model.get_revenue_by_period",
        return_value=[
            {
                "KyBaoCao": "11/2026",
                "SoHoaDon": 12,
                "TongTienHang": 1908000,
                "TongGiamGia": 90988,
                "TongPhiGiao": 65000,
                "DoanhThu": 1882012,
            }
        ],
    )
    @patch("models.order_model.list_channels", return_value=[])
    @patch("models.report_model.get_default_report_date_range", return_value=("2026-11-23", "2026-11-25"))
    def test_revenue_report_page_rbac_and_render(self, *_mocks) -> None:
        # Không phải Quản lý -> bị chặn 403
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.get("/reports/revenue").status_code, 403)
        self.assertEqual(self.client.get("/reports/export/csv").status_code, 403)

        # Quản lý -> 200 và hiển thị đúng tổng doanh thu
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.get("/reports/revenue?tu_ngay=2026-11-01&den_ngay=2026-11-30&group_by=month")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Báo cáo Doanh thu chi tiết", html)
        self.assertIn("1.882.012 đ", html)

    @patch("models.report_model.get_revenue_report_via_sp")
    def test_export_csv_route(self, mock_sp) -> None:
        mock_sp.return_value = (
            [{"Ngay": date(2026, 11, 23), "SoHoaDon": 7, "TongTienHang": 1272000, "TongGiamGia": 65288, "TongPhiGiao": 30000, "DoanhThu": 1236712}],
            [{"TenKenh": "Tại quầy", "SoHoaDon": 7, "DoanhThu": 1236712}],
        )
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.get("/reports/export/csv?tu_ngay=2026-11-23&den_ngay=2026-11-25")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.content_type)
        self.assertIn("1236712", res.get_data().decode("utf-8-sig"))

    def test_revenue_by_period_rejects_invalid_date_range(self) -> None:
        from models import report_model

        with self.assertRaises(AppDBError) as ctx:
            report_model.get_revenue_by_period("2026-12-01", "2026-11-01")
        self.assertEqual(ctx.exception.code, 50030)

    @patch("models.report_model.get_quarterly_revenue_comparison", return_value=[])
    @patch("models.report_model.get_monthly_revenue_comparison", return_value=[])
    @patch("models.inventory_model.list_expiring_lots", return_value=[])
    @patch("models.inventory_model.list_low_stock_alerts", return_value=[])
    @patch("models.report_model.get_revenue_by_payment_method", return_value=[])
    @patch("models.report_model.get_top_selling_combos", return_value=[])
    @patch("models.report_model.get_top_selling_products", return_value=[])
    @patch("models.report_model.get_revenue_report_via_sp", return_value=([], []))
    @patch("models.report_model.get_kpi_counters", return_value={})
    @patch("models.report_model.get_default_report_date_range", return_value=("2026-11-23", "2026-11-25"))
    def test_manager_dashboard_renders_200(self, *_mocks) -> None:
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.get("/reports")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Dashboard", res.get_data(as_text=True))

    # --- 8. Tải ảnh và chuẩn hóa URL ảnh món ăn ---

    def test_resolve_image_url_variants(self) -> None:
        with self.app.test_request_context():
            self.assertTrue(resolve_image_url(None).endswith("/static/images/food-placeholder.svg"))
            self.assertEqual(resolve_image_url("/images/sp01.jpg"), "/static/images/sp01.jpg")
            self.assertEqual(resolve_image_url("/static/images/uploads/sp_1.png"), "/static/images/uploads/sp_1.png")
            self.assertEqual(resolve_image_url("https://example.com/ga.jpg"), "https://example.com/ga.jpg")

    @patch("models.menu_model.update_product")
    @patch("models.menu_model.create_product")
    def test_admin_product_image_upload_and_reject_bad_ext(self, mock_create, mock_update) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.app.config["UPLOAD_BASE_DIR"] = Path(tmp)
            self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)

            # Tải ảnh PNG hợp lệ khi thêm sản phẩm
            res = self.client.post(
                "/admin/products",
                data={
                    "ten_sp": "Gà rán mới",
                    "ma_loai_sp": "1",
                    "don_vi_tinh": "phần",
                    "don_gia": "49000",
                    "image_file": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "ga_ran.png"),
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(res.status_code, 302)
            mock_create.assert_called_once()
            saved_url = mock_create.call_args[0][5]
            self.assertTrue(saved_url.startswith("/static/images/uploads/sp_"))
            self.assertTrue((Path(tmp) / saved_url.lstrip("/")).exists())

            # Cập nhật ảnh món đã có
            res2 = self.client.post(
                "/admin/products/1/update",
                data={
                    "ten_sp": "Gà giòn",
                    "ma_loai_sp": "1",
                    "don_vi_tinh": "miếng",
                    "don_gia": "39000",
                    "image_file": (io.BytesIO(b"\xff\xd8\xff\xe0fake"), "new_pic.jpg"),
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(res2.status_code, 302)
            mock_update.assert_called_once()
            updated_url = mock_update.call_args[0][6]
            self.assertTrue(updated_url.startswith("/static/images/uploads/sp1_"))

            # Từ chối định dạng tệp không phải ảnh
            from werkzeug.datastructures import FileStorage

            bad_file = FileStorage(stream=io.BytesIO(b"bad"), filename="malware.exe")
            with self.assertRaises(ImageUploadError):
                save_uploaded_image(bad_file, Path(tmp))

    def test_db_connect_windows_auth_connection_string(self) -> None:
        import db_connect

        env_win = {
            "DB_HOST": r"localhost\SQLEXPRESS",
            "DB_NAME": "JollibeeDB",
            "DB_TRUSTED_CONNECTION": "yes",
            "DB_TRUST_CERT": "yes",
        }
        with patch.dict(os.environ, env_win, clear=True):
            with patch.object(db_connect, "_resolve_odbc_driver", return_value="ODBC Driver 17 for SQL Server"):
                conn_str = db_connect._build_connection_string()
                self.assertIn("Trusted_Connection=yes;", conn_str)
                self.assertNotIn("UID=", conn_str)

    # --- 9. Phương thức thanh toán khi đặt hàng (Tiền mặt, Ngân hàng QR, Thẻ) ---

    def test_payment_helpers_cash_bank_card(self) -> None:
        self.assertEqual(normalize_payment_method("cash"), "Tiền mặt")
        self.assertEqual(normalize_payment_method("bank"), "Quét mã QR")
        self.assertEqual(normalize_payment_method("card"), "Thẻ ngân hàng")
        self.assertIsNone(build_payment_reference("Tiền mặt", 16))
        self.assertTrue(build_payment_reference("Quét mã QR", 16).startswith("BANK-"))
        self.assertIn("-4589-DH16", build_payment_reference("Thẻ ngân hàng", 16, card_brand="Visa", card_last4="4589"))
        self.assertIsNone(validate_card_metadata("NGUYEN VAN A", "4589"))
        self.assertIsNotNone(validate_card_metadata("NGUYEN VAN A", "12"))

    @patch("models.menu_model.list_invoice_promotions", return_value=[])
    @patch("models.billing_model.create_invoice_via_sp", return_value=99)
    @patch("models.auth_model.get_default_online_cashier_id", return_value=2)
    @patch("models.order_model.get_order_detail")
    @patch("models.order_model.create_order_via_sp", return_value=55)
    @patch("models.order_model.get_channel_id_by_name", return_value=2)
    @patch("models.order_model.next_takeaway_number", return_value=108)
    def test_online_checkout_and_payment_confirm_flow(
        self, _m_takeaway, _m_channel, mock_create_order, mock_order_detail, _m_cashier, mock_create_inv, _m_promos
    ) -> None:
        mock_order_detail.return_value = {
            "MaDonHang": 55,
            "NgayDat": datetime(2026, 12, 12, 16, 15),
            "LoaiPhucVu": "Mang đi",
            "SoBan": None,
            "SoThuTuMangDi": 108,
            "TrangThaiDon": "Chờ xác nhận",
            "ChiTiet": [{"STT": 1, "TenMon": "Gà giòn", "SoLuong": 2, "DonGiaBan": 39000, "ThanhTien": 78000, "GhiChuMon": None}],
            "TamTinh": 78000,
            "GiaoHang": None,
            "HoaDon": None,
            "TenHang": None,
            "TyLeUuDai": 0,
        }

        with self.client.session_transaction() as sess:
            sess["cart"] = [{"Key": "sp:1:", "Kind": "product", "MaSP": 1, "MaCombo": None, "TenMon": "Gà giòn", "DonGia": 39000, "SoLuong": 2, "GhiChuMon": ""}]

        # 1. Đặt hàng chọn chuyển khoản ngân hàng
        res = self.client.post("/orders", data={"loai_phuc_vu": "Mang đi", "phuong_thuc_tt": "Quét mã QR"})
        self.assertEqual(res.status_code, 302)
        self.assertIn("/orders/55/pay", res.location)
        mock_create_order.assert_called_once()

        # 2. Xem trang thanh toán có STK ngân hàng & mã QR
        pay_page = self.client.get("/orders/55/pay")
        self.assertEqual(pay_page.status_code, 200)
        html = pay_page.get_data(as_text=True)
        self.assertIn("0161001560999", html)
        self.assertIn("JOLLIBEE DH55", html)

        # 3. Xác nhận thanh toán bằng thẻ -> gọi sp_LapHoaDon với 'Thẻ ngân hàng'
        confirm = self.client.post(
            "/orders/55/pay/confirm",
            data={
                "phuong_thuc_tt": "Thẻ ngân hàng",
                "card_brand": "Visa",
                "card_holder": "TRAN THI MAI",
                "card_last4": "8899",
            },
        )
        self.assertEqual(confirm.status_code, 302)
        mock_create_inv.assert_called_once()
        self.assertEqual(mock_create_inv.call_args.kwargs["phuong_thuc"], "Thẻ ngân hàng")
        self.assertIn("8899", mock_create_inv.call_args.kwargs["ma_tham_chieu"])

    @patch("models.menu_model.update_product_image", return_value=1)
    def test_quick_product_image_upload_banner_route(self, mock_update_img) -> None:
        # Không phải Quản lý -> bị chặn 403
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        denied = self.client.post(
            "/admin/products/quick-image",
            data={"sp_id": "1", "hinh_anh": "/images/sp01.jpg", "next": "/"},
        )
        self.assertEqual(denied.status_code, 403)

        # Quản lý -> cập nhật ảnh thành công
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        ok_res = self.client.post(
            "/admin/products/quick-image",
            data={"sp_id": "1", "hinh_anh": "/images/sp01.jpg", "next": "/"},
        )
        self.assertEqual(ok_res.status_code, 302)
        mock_update_img.assert_called_once_with(1, "/images/sp01.jpg")

    @patch("models.menu_model.list_categories", return_value=[{"MaLoaiSP": 1, "TenLoaiSP": "Gà rán"}])
    @patch(
        "models.menu_model.list_products",
        return_value=[
            {"MaSP": 1, "TenSP": "Gà giòn vui vẻ (1 miếng)", "MaLoaiSP": 1, "DonGia": 39000, "HinhAnh": "/images/sp01.jpg", "TrangThai": "Đang bán"},
            {"MaSP": 2, "TenSP": "Gà sốt cay (1 miếng)", "MaLoaiSP": 1, "DonGia": 42000, "HinhAnh": "/images/sp02.jpg", "TrangThai": "Đang bán"},
            {"MaSP": 13, "TenSP": "Pepsi (vừa)", "MaLoaiSP": 6, "DonGia": 19000, "HinhAnh": "/images/sp13.jpg", "TrangThai": "Đang bán"},
            {"MaSP": 15, "TenSP": "Trà đào", "MaLoaiSP": 6, "DonGia": 29000, "HinhAnh": "/images/sp15.jpg", "TrangThai": "Đang bán"},
        ],
    )
    @patch(
        "models.menu_model.get_combo",
        return_value={
            "MaCombo": 1,
            "TenCombo": "Combo Gà 2 miếng + Nước",
            "GiaCombo": 89000,
            "GiaLeTong": 97000,
            "MoTa": "Combo ưu đãi",
            "HinhAnh": "/images/cb01.jpg",
            "TrangThai": "Đang bán",
            "ChiTiet": [
                {"MaSP": 1, "SoLuong": 2, "TenSP": "Gà giòn vui vẻ (1 miếng)", "DonGia": 39000, "DonViTinh": "miếng", "MaLoaiSP": 1, "TenLoaiSP": "Gà rán", "HinhAnh": "/images/sp01.jpg"},
                {"MaSP": 13, "SoLuong": 1, "TenSP": "Pepsi (vừa)", "DonGia": 19000, "DonViTinh": "ly", "MaLoaiSP": 6, "TenLoaiSP": "Đồ uống", "HinhAnh": "/images/sp13.jpg"},
            ],
        },
    )
    def test_combo_customizer_detail_and_cart_options(self, *_mocks) -> None:
        res = self.client.get("/menu/combo/1")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("CHỌN GÀ", html)
        self.assertIn("CHỌN NƯỚC", html)
        self.assertIn("Gà sốt cay (1 miếng)", html)
        self.assertIn("Trà đào", html)

        add_res = self.client.post(
            "/cart/add",
            data={
                "kind": "combo",
                "item_id": "1",
                "so_luong": "1",
                "combo_opt_g1": "Chọn gà (2 phần): Gà sốt cay (1 miếng)",
                "combo_opt_g2": "Chọn nước: Trà đào",
                "ghi_chu": "Ít đá",
            },
        )
        self.assertEqual(add_res.status_code, 302)
        with self.client.session_transaction() as sess:
            cart = sess.get("cart") or []
            self.assertEqual(len(cart), 1)
            self.assertEqual(cart[0]["MaCombo"], 1)
            self.assertIn("Gà sốt cay (1 miếng)", cart[0]["GhiChuMon"])
            self.assertIn("Trà đào", cart[0]["GhiChuMon"])
            self.assertIn("Ít đá", cart[0]["GhiChuMon"])

    @patch("models.inventory_model.update_import_lot_dates")
    def test_import_lot_expiry_validation_and_update(self, mock_update_dates) -> None:
        from models.inventory_model import validate_lot_dates
        from utils.db import AppDBError

        # HSD <= NSX -> báo lỗi
        with self.assertRaises(AppDBError):
            validate_lot_dates("2026-12-26", "2026-12-26", "2026-12-25")

        # HSD < Ngày nhập (hàng đã hết hạn) -> báo lỗi
        with self.assertRaises(AppDBError):
            validate_lot_dates("2026-12-26", "2026-12-01", "2026-12-20")

        # Hợp lệ
        nsx, hsd = validate_lot_dates("2026-12-26", "2026-12-26", "2027-01-25")
        self.assertEqual((nsx, hsd), ("2026-12-26", "2027-01-25"))

        # Nhân viên kho cập nhật ngày hết hạn lô đang Chờ duyệt -> 302 OK
        self._login_as(8, "Bùi Thị Thu", ROLE_WAREHOUSE)
        res = self.client.post(
            "/inventory/imports/5/lots/12/expiry",
            data={"ngay_sx": "2026-12-26", "han_sd": "2027-01-25"},
        )
        self.assertEqual(res.status_code, 302)
        mock_update_dates.assert_called_once_with(5, 12, "2026-12-26", "2027-01-25")

    def test_expiry_classification_levels(self) -> None:
        from models.inventory_model import classify_expiry_status

        self.assertEqual(classify_expiry_status(-2, 7)["code"], "expired")
        self.assertEqual(classify_expiry_status(0, 7)["code"], "urgent")
        self.assertEqual(classify_expiry_status(3, 7)["code"], "urgent")
        self.assertEqual(classify_expiry_status(5, 7)["code"], "warning")
        self.assertEqual(classify_expiry_status(15, 7)["code"], "safe")
        self.assertEqual(classify_expiry_status(None, 7)["code"], "none")

    # --- 10. Nhập / chọn khuyến mãi trực tiếp & đổi điểm theo hạng thành viên ---

    def test_promo_helpers_and_tier_redemption_rules(self) -> None:
        from utils.promo import (
            available_redemption_packages,
            calculate_checkout_pricing,
            evaluate_invoice_promotions,
            resolve_promo_by_code_or_id,
            validate_redemption_request,
        )

        raw = [
            {
                "MaKM": 1,
                "TenKM": "Giảm 15% cho hóa đơn từ 100.000đ",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "NgayBatDau": date(2026, 11, 1),
                "NgayKetThuc": date(2026, 12, 31),
                "TrangThai": "Đang diễn ra",
            },
            {
                "MaKM": 2,
                "TenKM": "Giảm 10.000đ cho hóa đơn từ 150.000đ",
                "MucUuDai": 10000,
                "DonViUuDai": "VNĐ",
                "GiaTriDonToiThieu": 150000,
                "NgayBatDau": date(2026, 11, 15),
                "NgayKetThuc": date(2026, 12, 31),
                "TrangThai": "Đang diễn ra",
            },
        ]
        ev = evaluate_invoice_promotions(raw, 120000, today=date(2026, 12, 26))
        self.assertTrue(ev[0]["Eligible"])
        self.assertEqual(ev[0]["EstimatedDiscount"], 18000)
        self.assertFalse(ev[1]["Eligible"])

        found, err = resolve_promo_by_code_or_id(ev, promo_code="km1")
        self.assertIsNone(err)
        self.assertEqual(found["MaKM"], 1)

        # Hạng Vàng (DiemToiThieu=1500) có 1915 điểm: đổi được 500 điểm, không đổi được 1000 điểm (Bạch Kim)
        pkgs = available_redemption_packages(1500, 1915, card_active=True)
        by_pts = {p["points"]: p["Eligible"] for p in pkgs}
        self.assertTrue(by_pts[100])
        self.assertTrue(by_pts[200])
        self.assertTrue(by_pts[500])
        self.assertFalse(by_pts[1000])

        disc, err_ok = validate_redemption_request(500, 1500, 1915, True)
        self.assertIsNone(err_ok)
        self.assertEqual(disc, 50000)
        _, err_bad = validate_redemption_request(1000, 1500, 1915, True)
        self.assertIsNotNone(err_bad)

        pricing = calculate_checkout_pricing(200000, promo_discount=30000, member_rate_pct=5.0, redeem_discount=50000, delivery_fee=15000)
        self.assertEqual(pricing["GiamKhuyenMai"], 30000)
        self.assertEqual(pricing["GiamHangThanhVien"], 8500)
        self.assertEqual(pricing["GiamDoiDiem"], 50000)
        self.assertEqual(pricing["TienTruocThue"], 111500)
        self.assertEqual(pricing["TienThueVAT"], 8920)
        self.assertEqual(pricing["TongThanhToan"], 135420)

    @patch(
        "models.menu_model.list_invoice_promotions",
        return_value=[
            {
                "MaKM": 1,
                "TenKM": "Giảm 15% đơn từ 100.000đ",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "NgayBatDau": date(2026, 1, 1),
                "NgayKetThuc": date(2027, 12, 31),
                "TrangThai": "Đang diễn ra",
            }
        ],
    )
    @patch(
        "models.customer_model.find_customer_by_phone",
        return_value={
            "MaKhachHang": 1,
            "HoTen": "Nguyễn Thị Ngọc Huyền",
            "SoDienThoai": "0888717607",
            "TrangThaiThe": "Đang hoạt động",
            "TenHang": "Vàng",
            "DiemToiThieu": 1500,
            "TyLeUuDai": 5,
            "DiemTichLuy": 1915,
        },
    )
    def test_api_member_promo_preview_and_confirm_with_promo_redeem(self, _m_kh, _m_promos) -> None:
        res = self.client.get("/api/member-promo-preview?phone=0888717607&subtotal=200000&promo_code=KM1&redeem_points=500")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["member"]["TenHang"], "Vàng")
        self.assertEqual(data["selected_ma_km"], 1)
        self.assertEqual(data["pricing"]["GiamKhuyenMai"], 30000)
        self.assertEqual(data["pricing"]["GiamHangThanhVien"], 8500)
        self.assertEqual(data["pricing"]["GiamDoiDiem"], 50000)
        self.assertEqual(data["pricing"]["TienThueVAT"], 8920)
        self.assertEqual(data["pricing"]["TongThanhToan"], 120420)

    @patch("models.billing_model.apply_member_point_redemption", return_value=50000)
    @patch("models.billing_model.create_invoice_via_sp", return_value=120)
    @patch("models.auth_model.get_default_online_cashier_id", return_value=2)
    @patch(
        "models.menu_model.list_invoice_promotions",
        return_value=[
            {
                "MaKM": 1,
                "TenKM": "Giảm 15% đơn từ 100.000đ",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "NgayBatDau": date(2026, 1, 1),
                "NgayKetThuc": date(2027, 12, 31),
                "TrangThai": "Đang diễn ra",
            }
        ],
    )
    @patch("models.order_model.get_order_detail")
    def test_confirm_payment_applies_promo_code_and_tier_redemption(
        self, mock_detail, _m_promos, _m_cashier, mock_inv, mock_redeem
    ) -> None:
        mock_detail.return_value = {
            "MaDonHang": 77,
            "TamTinh": 200000,
            "MaThe": 1,
            "TrangThaiThe": "Đang hoạt động",
            "TenHang": "Vàng",
            "TyLeUuDai": 5,
            "HangDiemToiThieu": 1500,
            "DiemTichLuy": 1915,
            "GiaoHang": None,
            "HoaDon": None,
        }
        with self.client.session_transaction() as sess:
            sess["recent_orders"] = {"77": {"method": "Tiền mặt"}}

        res = self.client.post(
            "/orders/77/pay/confirm",
            data={"phuong_thuc_tt": "Tiền mặt", "promo_code": "KM1", "redeem_points": "500"},
        )
        self.assertEqual(res.status_code, 302)
        mock_inv.assert_called_once()
        self.assertEqual(mock_inv.call_args.kwargs["ma_km"], 1)
        mock_redeem.assert_called_once_with(ma_hoa_don=120, ma_the=1, redeem_points=500, discount_vnd=50000)

    def test_invoice_vat_breakdown(self) -> None:
        from models.billing_model import compute_vat_breakdown

        v = compute_vat_breakdown(108000, vat_rate=8)
        self.assertEqual(v["ThueSuatVAT"], 8)
        self.assertEqual(v["TienTruocThue"], 100000)
        self.assertEqual(v["TienThueVAT"], 8000)
        self.assertEqual(v["TienTruocThue"] + v["TienThueVAT"], 108000)

    @patch("models.menu_model.update_promotion_max_discount")
    def test_promo_max_discount_cap_and_admin_route(self, mock_cap) -> None:
        from utils.promo import evaluate_invoice_promotions

        promos = [
            {
                "MaKM": 1,
                "TenKM": "Giảm 15% cho hóa đơn từ 100.000đ (tối đa 50.000đ)",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "GiamToiDa": 50000,
                "NgayBatDau": date(2026, 1, 1),
                "NgayKetThuc": date(2027, 12, 31),
                "TrangThai": "Đang diễn ra",
            }
        ]
        # Đơn 200.000đ -> 15% = 30.000đ (chưa chạm trần 50.000đ)
        ev_small = evaluate_invoice_promotions(promos, 200000, today=date(2026, 12, 26))[0]
        self.assertEqual(ev_small["EstimatedDiscount"], 30000)
        self.assertFalse(ev_small["CapApplied"])

        # Đơn 500.000đ -> 15% = 75.000đ -> bị giới hạn đúng bằng trần 50.000đ
        ev_big = evaluate_invoice_promotions(promos, 500000, today=date(2026, 12, 26))[0]
        self.assertEqual(ev_big["EstimatedDiscount"], 50000)
        self.assertTrue(ev_big["CapApplied"])

        # Fallback nhận diện 'tối đa 50.000đ' từ TenKM khi GiamToiDa chưa có
        promos_no_col = [dict(promos[0], GiamToiDa=None)]
        ev_fb = evaluate_invoice_promotions(promos_no_col, 500000, today=date(2026, 12, 26))[0]
        self.assertEqual(ev_fb["GiamToiDa"], 50000)
        self.assertEqual(ev_fb["EstimatedDiscount"], 50000)

        # Kiểm tra route cập nhật trần giảm tối đa (chỉ Quản lý được phép)
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.post("/admin/promotions/1/cap", data={"giam_toi_da": "50000"}).status_code, 403)

        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.post("/admin/promotions/1/cap", data={"giam_toi_da": "50000"})
        self.assertEqual(res.status_code, 302)
        mock_cap.assert_called_once_with(1, 50000)

    # --- 12. Công thức định lượng món ăn & Chu trình Bếp <-> Kho bổ sung nguyên liệu ---

    def test_fefo_lot_allocation_logic(self) -> None:
        from models.inventory_model import allocate_fefo_lots

        lots = [
            {"MaLo": 10, "ConLai": 3.0, "HanSuDung": date(2026, 12, 30)},
            {"MaLo": 11, "ConLai": 5.0, "HanSuDung": date(2027, 1, 15)},
        ]
        # Tự động chia qua 2 lô theo thứ tự hạn sử dụng sớm nhất trước (FEFO)
        alloc = allocate_fefo_lots(lots, 6.5)
        self.assertEqual(alloc, [(10, 3.0), (11, 3.5)])

        # Yêu cầu vượt tổng tồn còn lại -> báo lỗi rõ ràng hướng dẫn chuyển chờ nhập NCC
        with self.assertRaises(AppDBError) as ctx:
            allocate_fefo_lots(lots, 10.0)
        self.assertIn("Chờ nhập hàng NCC", ctx.exception.message)

    @patch("models.inventory_model.count_replenishment_summary", return_value={"ChoKhoXuLy": 1, "KhanCap": 1, "ChoBepXacNhan": 0, "ChoNhapNCC": 0})
    @patch("models.menu_model.list_categories", return_value=[{"MaLoaiSP": 1, "TenLoaiSP": "Gà rán"}])
    @patch("models.inventory_model.list_recipes_grouped_by_dish")
    def test_kitchen_recipes_grouped_page_and_rbac(self, mock_dishes, *_mocks) -> None:
        mock_dishes.return_value = [
            {
                "MaSP": 1,
                "TenSP": "Gà giòn vui vẻ",
                "TenLoai": "Gà rán",
                "DonViTinh": "Miếng",
                "OutCount": 0,
                "LowCount": 1,
                "MaxServings": 100,
                "DishStatus": {"code": "low", "label": "1 NL sắp hết", "badge": "warning text-dark"},
                "Ingredients": [
                    {
                        "MaNL": 1,
                        "TenNL": "Thịt gà đông lạnh",
                        "DinhMuc": 0.15,
                        "DinhMucNum": 0.15,
                        "DonViNL": "kg",
                        "TonKho": 15.0,
                        "MaxServings": 100,
                        "IsOutOfStock": False,
                        "IsLowStock": True,
                        "SuggestedQty": 5.0,
                        "GhiChuBaoQuan": "Bảo quản -18°C",
                        "StockStatus": {"code": "low", "label": "Sắp hết (dưới tối thiểu)", "badge": "warning text-dark"},
                    }
                ],
            }
        ]
        # Thu ngân không có quyền xem trang công thức bếp -> 403
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.get("/kitchen/recipes").status_code, 403)

        # Nhân viên bếp -> 200, hiển thị món, định mức, bộ tính N phần và nút Báo kho
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        res = self.client.get("/kitchen/recipes")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Gà giòn vui vẻ", html)
        self.assertIn("Thịt gà đông lạnh", html)
        self.assertIn("portionMultiplier", html)
        self.assertIn("Báo kho", html)

    @patch("models.inventory_model.kitchen_confirm_replenishment_received")
    @patch("models.inventory_model.create_replenishment_request", return_value=42)
    def test_kitchen_replenishment_request_and_confirm_flow(self, mock_create, mock_confirm) -> None:
        # Nhân viên kho không được tạo phiếu từ tuyến của Bếp -> 403
        self._login_as(8, "Bùi Thị Thu", ROLE_WAREHOUSE)
        self.assertEqual(
            self.client.post("/kitchen/requests", data={"ma_nl": "1", "so_luong": "5", "muc_do_uu_tien": "Khẩn cấp"}).status_code,
            403,
        )

        # Bếp gửi phiếu báo hết nguyên liệu sang Kho
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        res = self.client.post(
            "/kitchen/requests",
            data={"ma_nl": "1", "ma_sp": "1", "so_luong": "5", "muc_do_uu_tien": "Khẩn cấp", "ly_do": "Hết gà tại bếp"},
        )
        self.assertEqual(res.status_code, 302)
        mock_create.assert_called_once_with(
            ma_nl=1,
            so_luong=5.0,
            muc_do_uu_tien="Khẩn cấp",
            ma_nv_bep=6,
            ly_do="Hết gà tại bếp",
            ma_sp=1,
        )

        # Bếp xác nhận đã nhận đủ nguyên liệu sau khi kho xuất
        res_confirm = self.client.post("/kitchen/requests/42/confirm")
        self.assertEqual(res_confirm.status_code, 302)
        mock_confirm.assert_called_once_with(42, 6)

    @patch("models.inventory_model.warehouse_fulfill_replenishment_fefo", return_value=88)
    @patch("models.inventory_model.warehouse_update_replenishment_status")
    def test_warehouse_replenishment_fulfill_and_rbac(self, mock_status, mock_fulfill) -> None:
        # Nhân viên bếp không được tự xuất kho trên tuyến của Kho -> 403
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        self.assertEqual(self.client.get("/inventory/requests").status_code, 403)
        self.assertEqual(self.client.post("/inventory/requests/42/fulfill").status_code, 403)

        # Nhân viên kho xuất bổ sung FEFO -> tạo PHIEUXUATKHO #88
        self._login_as(8, "Bùi Thị Thu", ROLE_WAREHOUSE)
        res = self.client.post(
            "/inventory/requests/42/fulfill",
            data={"so_luong_thuc_xuat": "5", "phan_hoi_kho": "Đã xuất lô FEFO"},
        )
        self.assertEqual(res.status_code, 302)
        mock_fulfill.assert_called_once_with(
            42,
            8,
            phan_hoi_kho="Đã xuất lô FEFO",
            custom_ma_lo=None,
            so_luong_thuc_xuat=5.0,
        )

        # Nhân viên kho báo kho cũng hết -> chuyển Chờ nhập hàng NCC
        res2 = self.client.post(
            "/inventory/requests/42/status",
            data={"trang_thai": "Chờ nhập hàng NCC", "phan_hoi_kho": "Đang đặt NCC Việt Phát"},
        )
        self.assertEqual(res2.status_code, 302)
        mock_status.assert_called_once_with(42, "Chờ nhập hàng NCC", 8, phan_hoi_kho="Đang đặt NCC Việt Phát")

    # --- 13. Hóa đơn VAT xuất ngay khi đặt, Theo dõi tiến độ đơn, Đánh giá sao & Sơ đồ bàn ---

    @patch("models.billing_model.get_invoice_for_print")
    @patch("models.billing_model.get_invoice_id_by_order", return_value=201)
    @patch("models.billing_model.create_invoice_via_sp", return_value=201)
    @patch("models.auth_model.get_default_online_cashier_id", return_value=2)
    @patch("models.order_model.create_order_via_sp", return_value=88)
    @patch("models.order_model.get_channel_id_by_name", return_value=2)
    @patch("models.order_model.next_takeaway_number", return_value=115)
    def test_instant_vat_invoice_on_online_order_and_public_view(
        self, _m_tk, _m_ch, _m_order, _m_nv, mock_inv, _m_get_id, mock_print
    ) -> None:
        mock_print.return_value = {
            "MaHoaDon": 201,
            "MaDonHang": 88,
            "NgayLap": datetime(2026, 12, 28, 20, 30),
            "TongTienHang": 100000,
            "TienGiamGia": 0,
            "TienTruocThue": 100000,
            "ThueVATPhanTram": 8,
            "TienThueVAT": 8000,
            "PhiGiaoHang": 0,
            "TongThanhToan": 108000,
            "NhanVienLap": "Trần Thị Mai",
            "TenKM": None,
            "LoaiPhucVu": "Mang đi",
            "SoBan": None,
            "SoThuTuMangDi": 115,
            "GhiChu": None,
            "TenKenh": "Website",
            "TenKhachHang": None,
            "SDTKhach": None,
            "TenHang": None,
            "DiemTichLuy": 0,
            "ChiTiet": [{"STT": 1, "TenMon": "Gà giòn", "SoLuong": 2, "DonGiaBan": 50000, "ThanhTien": 100000, "GhiChuMon": None}],
            "GiaoHang": None,
            "ThanhToan": [{"PhuongThuc": "Tiền mặt", "SoTien": 108000, "TrangThai": "Thành công", "MaThamChieu": None}],
            "DiemCong": None,
        }
        with self.client.session_transaction() as sess:
            sess["cart"] = [{"Key": "sp:1:", "Kind": "product", "MaSP": 1, "MaCombo": None, "TenMon": "Gà giòn", "DonGia": 50000, "SoLuong": 2, "GhiChuMon": ""}]

        res = self.client.post(
            "/orders",
            data={"loai_phuc_vu": "Mang đi", "phuong_thuc_tt": "Tiền mặt", "issue_invoice_now": "1"},
        )
        self.assertEqual(res.status_code, 302)
        mock_inv.assert_called_once()

        inv_page = self.client.get("/orders/88/invoice/view")
        self.assertEqual(inv_page.status_code, 200)
        html = inv_page.get_data(as_text=True)
        self.assertIn("HÓA ĐƠN GIÁ TRỊ GIA TĂNG (VAT) #201", html)
        self.assertIn("8.000 đ", html)
        self.assertIn("108.000 đ", html)

    @patch("models.order_model.get_order_status_snapshot")
    @patch("models.order_model.track_orders_public")
    def test_online_order_live_status_tracker_and_api(self, mock_track, mock_snap) -> None:
        mock_track.return_value = [
            {
                "MaDonHang": 88,
                "NgayDat": datetime(2026, 12, 28, 20, 30),
                "TenKenh": "Website",
                "LoaiPhucVu": "Mang đi",
                "SoBan": None,
                "SoThuTuMangDi": 115,
                "TrangThaiDon": "Đang chế biến",
                "StepIndex": 2,
                "MaHoaDon": 201,
                "ThueVATPhanTram": 8,
                "TienThueVAT": 8000,
                "TamTinh": 100000,
                "TongThanhToan": 108000,
                "PhuongThuc": "Tiền mặt",
                "TrangThaiTT": "Thành công",
                "ChiTiet": [{"STT": 1, "TenMon": "Gà giòn", "SoLuong": 2, "DonGiaBan": 50000, "ThanhTien": 100000, "GhiChuMon": None}],
                "NhatKy": [],
                "GiaoHang": None,
            }
        ]
        mock_snap.return_value = {
            "MaDonHang": 88,
            "TrangThaiDon": "Đang chế biến",
            "StepIndex": 2,
            "IsCanceled": False,
            "MaHoaDon": 201,
            "PhuongThuc": "Tiền mặt",
            "TrangThaiTT": "Thành công",
            "Logs": [],
        }

        page = self.client.get("/track?q=88")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn("Tiến độ xử lý đơn hàng (6 công đoạn)", html)
        self.assertIn("Hóa đơn VAT #201", html)

        api_res = self.client.get("/api/orders/88/status")
        self.assertEqual(api_res.status_code, 200)
        self.assertEqual(api_res.get_json()["StepIndex"], 2)

    @patch("models.customer_model.create_feedback", return_value=33)
    @patch("models.customer_model.list_public_reviews", return_value=[])
    @patch("models.customer_model.get_rating_summary", return_value={"TongDanhGia": 5, "DiemTrungBinh": 4.8, "Breakdown": [(5, 4, 80), (4, 1, 20), (3, 0, 0), (2, 0, 0), (1, 0, 0)]})
    def test_star_rating_feedback_page_and_submit(self, _m_sum, _m_rev, mock_create) -> None:
        page = self.client.get("/feedback?ma_don_hang=88")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn("starPicker", html)
        self.assertIn("4.8", html)

        res = self.client.post(
            "/feedback",
            data={"loai_phan_hoi": "Đánh giá", "kenh_tiep_nhan": "Hotline", "ma_don_hang": "88", "so_sao": "5", "noi_dung": "Gà rất giòn và nóng!"},
        )
        self.assertEqual(res.status_code, 302)
        mock_create.assert_called_once_with(None, 88, "Hotline", "Đánh giá", "Gà rất giòn và nóng!", so_sao=5)

    @patch("models.table_model.update_table_status")
    @patch("models.table_model.list_tables")
    def test_table_map_cinema_workflow_and_rbac(self, mock_tables, mock_update) -> None:
        mock_tables.return_value = [
            {"SoBan": 1, "TenBan": "Bàn 01", "KhuVuc": "Tầng 1 — Khu gần quầy", "SoChoNgoi": 2, "TrangThai": "Trống", "MaDonHangHienTai": None, "GhiChu": None, "NguoiCapNhat": None, "CapNhatLuc": None, "TrangThaiDonHienTai": None},
            {"SoBan": 5, "TenBan": "Bàn 05", "KhuVuc": "Tầng 1 — Khu gần quầy", "SoChoNgoi": 4, "TrangThai": "Chờ dọn", "MaDonHangHienTai": None, "GhiChu": "Chờ dọn", "NguoiCapNhat": "Trần Thị Mai", "CapNhatLuc": datetime(2026, 12, 28, 20, 35), "TrangThaiDonHienTai": None},
        ]

        # Bếp không có quyền vào sơ đồ bàn -> 403
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        self.assertEqual(self.client.get("/tables").status_code, 403)

        # Phục vụ mở sơ đồ bàn và bấm báo Bàn 05 Trống -> 200 & 302
        self._login_as(4, "Phạm Quốc Bảo", ROLE_SERVER)
        res = self.client.get("/tables")
        self.assertEqual(res.status_code, 200)
        self.assertIn("Sơ đồ bàn ăn trực quan", res.get_data(as_text=True))

        post_res = self.client.post("/tables/5/status", data={"trang_thai": "Trống", "ghi_chu": "Đã dọn sạch"})
        self.assertEqual(post_res.status_code, 302)
        mock_update.assert_called_once_with(so_ban=5, trang_thai="Trống", actor_id=4, ghi_chu="Đã dọn sạch", clear_order=True)

        # Thu ngân gọi API đồng bộ bàn trực tiếp -> 200 JSON
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        api_res = self.client.get("/api/tables/status")
        self.assertEqual(api_res.status_code, 200)
        self.assertEqual(api_res.get_json()["summary"]["Trong"], 1)

    # --- 14. Mã QR Ví MoMo/ZaloPay & Đặt bàn trước Phòng VIP kèm gọi món và cọc ---

    def test_momo_and_zalopay_qr_payment_code_generation(self) -> None:
        from utils.payment import build_ewallet_payment_info, build_payment_reference

        momo = build_ewallet_payment_info("MOMO", "DH88", 108000, "JOLLIBEE DH88")
        self.assertEqual(momo["payment_code"], "MOMO-DH88-108000")
        self.assertIn("<svg", momo["qr_svg"])
        self.assertIn("#a50064", momo["qr_svg"])

        zlp = build_ewallet_payment_info("ZALOPAY", "DH88", 108000, "JOLLIBEE DH88")
        self.assertEqual(zlp["payment_code"], "ZLP-DH88-108000")
        self.assertIn("<svg", zlp["qr_svg"])
        self.assertIn("#0068ff", zlp["qr_svg"])

        self.assertTrue(build_payment_reference("Ví điện tử", 88, ewallet_provider="MOMO").startswith("MOMO-"))
        self.assertTrue(build_payment_reference("Ví điện tử", 88, ewallet_provider="ZALOPAY").startswith("ZLP-"))

    def test_vip_party_quote_calculation_with_vat_and_deposit(self) -> None:
        from utils.party import calculate_party_quote

        quote = calculate_party_quote(
            room_code_or_name="VIP1",
            service_codes=["DECOR", "MASCOT"],
            food_items=[{"SoLuong": 10, "DonGia": 50000}],
            deposit_pct=30,
            vat_rate_pct=8.0,
        )
        # Phòng 500k + Dịch vụ 1.100k + Món ăn 500k = 2.100k; VAT 8% = 168k -> Tổng 2.268k; Cọc 30% = 680.400đ
        self.assertEqual(quote["TienPhongVIP"], 500000)
        self.assertEqual(quote["TienDichVu"], 1100000)
        self.assertEqual(quote["TienMonAn"], 500000)
        self.assertEqual(quote["TienThueVAT"], 168000)
        self.assertEqual(quote["TongBaoGia"], 2268000)
        self.assertEqual(quote["SoTienCoc"], 680400)
        self.assertEqual(quote["SoTienConLai"], 1587600)

    @patch("models.party_model.staff_update_party_booking")
    @patch("models.party_model.list_party_bookings", return_value=[])
    @patch("models.party_model.submit_customer_deposit_ref")
    @patch("models.party_model.get_party_booking")
    @patch("models.party_model.create_party_booking", return_value=7)
    @patch("models.customer_model.find_customer_by_phone", return_value=None)
    @patch("models.menu_model.list_combos", return_value=[{"MaCombo": 1, "TenCombo": "Combo Gà 2 miếng", "GiaCombo": 89000}])
    @patch("models.menu_model.list_products", return_value=[{"MaSP": 1, "TenSP": "Gà giòn", "DonGia": 39000}])
    def test_vip_party_booking_flow_deposit_and_staff_rbac(
        self, _m_sp, _m_cb, _m_kh, mock_create, mock_get, mock_dep, _m_list, mock_staff_upd
    ) -> None:
        mock_get.return_value = {
            "MaDatTiec": 7,
            "TenKhachHang": "Nguyễn Thị Ngọc Huyền",
            "SoDienThoai": "0888717607",
            "Email": None,
            "LoaiPhong": "Phòng VIP 1 — Sinh nhật Gia đình (10–20 khách)",
            "NgayToChuc": date(2027, 1, 10),
            "GioBatDau": "18:00",
            "ThoiLuongGio": 2,
            "SoKhach": 18,
            "LoaiSuKien": "Sinh nhật bé",
            "DichVuDaChon": "Trang trí Backdrop (600.000đ)",
            "TienPhongVIP": 500000,
            "TienDichVu": 600000,
            "TienMonAn": 890000,
            "TienThueVAT": 159200,
            "TongBaoGia": 2149200,
            "TyLeCocPhanTram": 30,
            "SoTienCoc": 644760,
            "SoTienConLai": 1504440,
            "PhuongThucCoc": "Ví MoMo",
            "MaGiaoDichCoc": None,
            "TrangThaiCoc": "Chờ xác nhận cọc",
            "TrangThaiLich": "Chờ xác nhận",
            "LuuYKhachHang": "Bé Minh Anh 6 tuổi",
            "MonAn": [{"STT": 1, "TenMon": "[Combo] Combo Gà 2 miếng", "SoLuong": 10, "DonGia": 89000, "ThanhTien": 890000, "GhiChuMon": "Không cay"}],
        }

        # 1. Trang đặt tiệc công khai hiển thị đủ Phòng VIP, dịch vụ, thực đơn & bảng báo giá
        res_get = self.client.get("/party")
        self.assertEqual(res_get.status_code, 200)
        self.assertIn("Phòng VIP 1", res_get.get_data(as_text=True))

        # 2. Khách đặt phòng VIP kèm gọi 10 combo tiệc -> redirect sang phiếu báo giá & QR đặt cọc #DT7
        res_post = self.client.post(
            "/party",
            data={
                "ten_khach": "Nguyễn Thị Ngọc Huyền",
                "sdt": "0888717607",
                "room_code": "VIP1",
                "ngay_to_chuc": "2027-01-10",
                "gio_bat_dau": "18:00",
                "thoi_luong_gio": "2",
                "so_khach": "18",
                "loai_su_kien": "Sinh nhật bé",
                "services[]": ["DECOR"],
                "party_cb_1": "10",
                "note_cb_1": "Không cay",
                "ty_le_coc": "30",
                "phuong_thuc_coc": "Ví MoMo",
                "luu_y": "Bé Minh Anh 6 tuổi",
            },
        )
        self.assertEqual(res_post.status_code, 302)
        self.assertIn("/party/7", res_post.location)
        mock_create.assert_called_once()

        # 3. Trang chi tiết báo giá hiển thị mã QR MoMo & ZaloPay cho khoản tiền cọc
        detail_res = self.client.get("/party/7")
        self.assertEqual(detail_res.status_code, 200)
        html = detail_res.get_data(as_text=True)
        self.assertIn("MOMO-COCDT7-644760", html)
        self.assertIn("ZLP-COCDT7-644760", html)

        # 4. Khách gửi xác nhận mã giao dịch cọc
        dep_res = self.client.post("/party/7/deposit", data={"ma_giao_dich_coc": "MOMO-COCDT7-644760", "phuong_thuc_coc": "Ví MoMo"})
        self.assertEqual(dep_res.status_code, 302)
        mock_dep.assert_called_once_with(7, "MOMO-COCDT7-644760", phuong_thuc="Ví MoMo")

        # 5. Phân quyền nội bộ: Bếp bị chặn 403, Thu ngân duyệt cọc & giữ phòng VIP -> 302
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        self.assertEqual(self.client.get("/party/manage").status_code, 403)

        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.get("/party/manage").status_code, 200)
        upd_res = self.client.post("/party/7/staff-update", data={"trang_thai_coc": "Đã nhận cọc", "trang_thai_lich": "Đã giữ phòng VIP"})
        self.assertEqual(upd_res.status_code, 302)
        mock_staff_upd.assert_called_once_with(7, 2, trang_thai_coc="Đã nhận cọc", trang_thai_lich="Đã giữ phòng VIP")

    # --- 15. Thời khóa biểu ca tuần, Xin nghỉ/Thay ca, Xuất Excel & Bàn giao chuyển ca tự động ---

    def test_weekly_schedule_excel_export_builder(self) -> None:
        from models.auth_model import get_week_bounds
        from utils.exporters import build_weekly_schedule_excel

        week = get_week_bounds("2026-12-28")
        shifts = [{"MaCa": 1, "TenCa": "Ca sáng", "GioBatDau": "08:00:00", "GioKetThuc": "14:00:00"}]
        day0 = week["days"][0]["iso"]
        entry_leave = {
            "MaPhanCong": 10,
            "NgayLam": date(2026, 12, 28),
            "TenCa": "Ca sáng",
            "HoTen": "Trần Thị Mai",
            "TenChucVu": "Thu ngân",
            "LaTruongCa": 1,
            "TrangThaiCa": "Xin nghỉ",
            "GhiChu": "Ốm đột xuất",
            "TenNguoiThayThe": "Nguyễn Thị Kim Anh",
        }
        entry_sub = {
            "MaPhanCong": 11,
            "NgayLam": date(2026, 12, 28),
            "TenCa": "Ca sáng",
            "HoTen": "Nguyễn Thị Kim Anh",
            "TenChucVu": "Thu ngân",
            "LaTruongCa": 1,
            "TrangThaiCa": "Trực thay",
            "GhiChu": "Trực thay Trần Thị Mai",
            "TenNguoiThayThe": None,
        }
        timetable = {
            "week": week,
            "shifts": shifts,
            "grid": {1: {d["iso"]: ([entry_leave, entry_sub] if d["iso"] == day0 else []) for d in week["days"]}},
            "staff_summary": [
                {"HoTen": "Nguyễn Thị Kim Anh", "TenChucVu": "Thu ngân", "DiLam": 3, "TrucThay": 1, "XinNghi": 0, "ThucTe": 4},
                {"HoTen": "Trần Thị Mai", "TenChucVu": "Thu ngân", "DiLam": 2, "TrucThay": 0, "XinNghi": 1, "ThucTe": 2},
            ],
            "leave_records": [entry_leave],
        }
        stream = build_weekly_schedule_excel(timetable)
        wb = load_workbook(stream)
        self.assertEqual(wb.sheetnames, ["ThoiKhoaBieuTuan", "TongHopNhanSu_XinNghi"])
        ws1 = wb["ThoiKhoaBieuTuan"]
        self.assertIn("XIN NGHỈ", str(ws1["B6"].value))
        self.assertIn("TRỰC THAY", str(ws1["B6"].value))

    @patch("models.auth_model.mark_leave_and_substitute", return_value={"orig_name": "Trần Thị Mai", "sub_name": "Nguyễn Thị Kim Anh"})
    @patch("models.auth_model.generate_weekly_schedule", return_value=84)
    @patch("models.auth_model.get_weekly_timetable")
    def test_weekly_shifts_routes_leave_and_excel_rbac(self, mock_tt, mock_gen, mock_leave) -> None:
        from models.auth_model import get_week_bounds

        week = get_week_bounds("2026-12-28")
        mock_tt.return_value = {
            "week": week,
            "shifts": [{"MaCa": 1, "TenCa": "Ca sáng", "GioBatDau": "08:00:00", "GioKetThuc": "14:00:00"}],
            "grid": {1: {d["iso"]: [] for d in week["days"]}},
            "rows": [],
            "staff_summary": [],
            "leave_records": [],
        }
        # Thu ngân không được sửa lịch tuần hay xuất Excel lịch tuần -> 403
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.get("/admin/shifts/export/excel").status_code, 403)
        self.assertEqual(self.client.post("/admin/shifts/10/leave", data={"ly_do_nghi": "Ốm"}).status_code, 403)

        # Quản lý tạo lịch tuần, báo nghỉ + thay ca và xuất Excel -> thành công
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res_gen = self.client.post("/admin/shifts/generate-week", data={"week_start": "2026-12-28"})
        self.assertEqual(res_gen.status_code, 302)
        mock_gen.assert_called_once_with("2026-12-28")

        res_lv = self.client.post("/admin/shifts/10/leave", data={"ly_do_nghi": "Ốm", "ma_nv_thay_the": "14"})
        self.assertEqual(res_lv.status_code, 302)
        mock_leave.assert_called_once_with(10, "Ốm", ma_nv_thay_the=14)

        res_xlsx = self.client.get("/admin/shifts/export/excel?week_start=2026-12-28")
        self.assertEqual(res_xlsx.status_code, 200)
        self.assertIn("spreadsheetml", res_xlsx.content_type)

    @patch("models.auth_model.create_handover", return_value=25)
    def test_handover_requires_note_on_mismatch_and_links_next_shift(self, mock_ho) -> None:
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        # Thiếu quỹ nhưng không nhập giải trình -> chặn không gọi create_handover
        res_missing_note = self.client.post(
            "/admin/handovers",
            data={"ma_phan_cong": "10", "ma_nv_nhan": "14", "tien_dau_ca": "1000000", "tong_thu_he_thong": "500000", "tien_mat_thuc_te": "480000", "ghi_chu": ""},
        )
        self.assertEqual(res_missing_note.status_code, 302)
        mock_ho.assert_not_called()

        # Khớp quỹ + liên kết ca kế tiếp -> gọi create_handover thành công
        res_ok = self.client.post(
            "/admin/handovers",
            data={"ma_phan_cong": "10", "ma_nv_nhan": "14", "tien_dau_ca": "1000000", "tong_thu_he_thong": "500000", "tien_mat_thuc_te": "500000", "ma_pc_ke_tiep": "11", "ghi_chu": "Khớp quỹ"},
        )
        self.assertEqual(res_ok.status_code, 302)
        mock_ho.assert_called_once_with(10, 14, 500000, 500000, "Khớp quỹ", tien_dau_ca=1000000, ma_pc_ke_tiep=11)

    @patch(
        "models.customer_model.run_periodic_tier_review",
        return_value={"SoTheDaXet": 3, "SoTheHaHang": 1, "SoTheNangHang": 1, "SoTheGiuNguyen": 1},
    )
    def test_periodic_tier_review_route_and_rbac(self, mock_review) -> None:
        # Thu ngân không có quyền chạy xét hạng định kỳ -> 403
        self._login_as(2, "Trần Thị Mai", ROLE_CASHIER)
        self.assertEqual(self.client.post("/admin/customers/review-tiers").status_code, 403)
        mock_review.assert_not_called()

        # Quản lý chạy xét hạng định kỳ -> 302 & gọi đúng sp_XetHangThanhVienDinhKy
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.post("/admin/customers/review-tiers")
        self.assertEqual(res.status_code, 302)
        mock_review.assert_called_once_with()

    @patch(
        "models.inventory_model.create_export_by_recipe_fefo",
        return_value={
            "MaPhieuXuat": 99,
            "ChiTiet": [
                {"MaLo": 1, "SoLuongXuat": 2.0, "TenNL": "Thịt gà tươi", "DonViTinh": "miếng"},
            ],
        },
    )
    def test_fefo_recipe_export_route_and_sql_error_translation(self, mock_fefo) -> None:
        # Bếp không có quyền lập phiếu xuất kho -> 403
        self._login_as(6, "Võ Minh Tuấn", ROLE_KITCHEN)
        self.assertEqual(self.client.post("/inventory/exports/fefo", data={"fefo_mode": "order", "ma_don_hang": "1"}).status_code, 403)
        mock_fefo.assert_not_called()

        # Nhân viên kho xuất tự động theo đơn hàng (FEFO)
        self._login_as(8, "Phạm Thị Nga", ROLE_WAREHOUSE)
        res_order = self.client.post(
            "/inventory/exports/fefo",
            data={"fefo_mode": "order", "ma_don_hang": "1", "nguoi_nhan": "Võ Minh Tuấn"},
        )
        self.assertEqual(res_order.status_code, 302)
        mock_fefo.assert_called_once_with(
            ma_nv_kho=8,
            ma_don_hang=1,
            ma_sp=None,
            so_luong_sp=1,
            nguoi_nhan="Võ Minh Tuấn",
            ly_do_xuat=None,
        )

        # Kiểm tra ánh xạ lỗi SQL 50052 (thiếu tồn khả dụng còn hạn)
        err = translate_sql_error(Exception("[SQL Server] (50052) Không đủ tồn kho còn hạn"))
        self.assertEqual(err.code, 50052)
        self.assertIn("FEFO", err.message)

    @patch("models.auth_model.employee_request_shift_leave")
    @patch("models.auth_model.get_employee_weekly_schedule")
    def test_my_shifts_personal_schedule_for_warehouse_and_server(self, mock_sched, mock_req_leave) -> None:
        from models.auth_model import get_week_bounds

        week = get_week_bounds("2026-12-28")
        mock_sched.return_value = {
            "week": week,
            "by_day": {d["iso"]: [] for d in week["days"]},
            "rows": [],
            "stats": {"DiLam": 4, "TrucThay": 1, "XinNghi": 0, "ThucTe": 5},
            "upcoming": [],
        }

        # Chưa đăng nhập -> redirect login
        self.assertEqual(self.client.get("/my-shifts").status_code, 302)

        # Nhân viên kho (nv08) xem được lịch ca của mình -> 200
        self._login_as(8, "Bùi Thị Thu", ROLE_WAREHOUSE)
        res_kho = self.client.get("/my-shifts")
        self.assertEqual(res_kho.status_code, 200)
        self.assertIn("Lịch ca làm việc của tôi", res_kho.get_data(as_text=True))

        # Nhân viên phục vụ (nv04) xem được lịch ca và gửi xin nghỉ ca sắp tới
        self._login_as(4, "Phạm Quốc Bảo", ROLE_SERVER)
        res_pv = self.client.get("/my-shifts")
        self.assertEqual(res_pv.status_code, 200)
        res_lv = self.client.post("/my-shifts/55/leave", data={"ly_do_nghi": "Bận thi cuối kỳ"})
        self.assertEqual(res_lv.status_code, 302)
        mock_req_leave.assert_called_once_with(55, 4, "Bận thi cuối kỳ")

    # --- 16. Doanh thu nhân viên, Bảng lương x1/x2/x3, Thưởng/Phạt & Phân quyền Quản lý ---

    def test_payroll_computation_overtime_x2_holiday_x3_bonus_and_leave_penalty(self) -> None:
        from models.payroll_model import compute_employee_payroll, detect_holiday

        # Kiểm tra nhận diện ngày Lễ / Tết x3
        self.assertTrue(detect_holiday(date(2027, 1, 1))[0])
        self.assertTrue(detect_holiday(date(2027, 2, 6))[0])
        self.assertFalse(detect_holiday(date(2027, 3, 15))[0])

        # 1. KHỐI THU NGÂN (có doanh thu): 8 ca thường + 2 tăng ca x2 + 1 ngày lễ x3 = 11 ca, 1 trực thay, 0 nghỉ, DT 6.000.000đ
        # Lương ca: 8*250k + 2*500k + 1*750k = 3.750.000đ
        # Thưởng DT: 2% * 6tr (120k) + mốc 5tr (300k) = 420.000đ; Thưởng trực thay: 100.000đ
        # Thưởng chuyên cần: 500.000đ; Top 2 chăm chỉ: 600.000đ -> Tổng thưởng = 1.620.000đ
        p1 = compute_employee_payroll(
            luong_theo_ca=250000,
            ca_thuong=8,
            ca_tang_ca_x2=2,
            ca_le_tet_x3=1,
            so_buoi_nghi=0,
            doanh_thu_thang=6000000,
            ten_chuc_vu=ROLE_CASHIER,
            so_ca_truc_thay=1,
            thuong_cham_chi_nhat=600000,
        )
        self.assertTrue(p1["LaKhoiDoanhThu"])
        self.assertEqual(p1["TongCaLam"], 11)
        self.assertEqual(p1["TongLuongCa"], 3750000)
        self.assertEqual(p1["ThuongDoanhThu"], 420000)
        self.assertEqual(p1["ThuongHieuSuat"], 100000)
        self.assertEqual(p1["ThuongChuyenCan"], 500000)
        self.assertEqual(p1["ThuongChamChiNhat"], 600000)
        self.assertEqual(p1["PhatNghiNhieu"], 0)
        self.assertEqual(p1["ThucLinh"], 5370000)

        # 2. KHỐI BẾP (không tính doanh thu -> thưởng Hiệu suất + Trực thay + Top 1 Chăm chỉ)
        p_bep = compute_employee_payroll(
            luong_theo_ca=260000,
            ca_thuong=10,
            ca_tang_ca_x2=2,
            ca_le_tet_x3=1,
            so_buoi_nghi=0,
            doanh_thu_thang=0,
            ten_chuc_vu=ROLE_KITCHEN,
            so_ca_truc_thay=2,
            thuong_cham_chi_nhat=1000000,
        )
        self.assertFalse(p_bep["LaKhoiDoanhThu"])
        self.assertEqual(p_bep["ThuongDoanhThu"], 0)
        # 13 ca * 50k (650k) + vượt chuẩn >=12 ca (200k) + 2 trực thay (200k) = 1.050.000đ
        self.assertEqual(p_bep["ThuongHieuSuat"], 1050000)
        self.assertEqual(p_bep["ThuongChamChiNhat"], 1000000)

        # 3. NV PHỤC VỤ nghỉ 4 buổi (> 2 buổi miễn phạt => vượt 2 buổi => phạt 400.000đ, không có thưởng chuyên cần)
        p2 = compute_employee_payroll(
            luong_theo_ca=220000,
            ca_thuong=10,
            ca_tang_ca_x2=0,
            ca_le_tet_x3=0,
            so_buoi_nghi=4,
            doanh_thu_thang=0,
            ten_chuc_vu=ROLE_SERVER,
            so_don_tiep_nhan=4,
        )
        self.assertFalse(p2["LaKhoiDoanhThu"])
        self.assertEqual(p2["ThuongDoanhThu"], 0)
        self.assertEqual(p2["ThuongChuyenCan"], 0)
        self.assertEqual(p2["SoBuoiNghiVuot"], 2)
        self.assertEqual(p2["PhatNghiNhieu"], 400000)
        # Lương 10*220k=2.200k + Hiệu suất (4*15k + 10*35k = 410k) - Phạt 400k = 2.210.000đ
        self.assertEqual(p2["ThucLinh"], 2210000)

    @patch("models.payroll_model.update_shift_pay_type")
    @patch("models.payroll_model.get_monthly_staff_revenue_and_payroll")
    def test_staff_payroll_strict_manager_only_rbac_and_excel(self, mock_payroll, mock_pay_type) -> None:
        sample_row = {
            "MaNhanVien": 2,
            "HoTen": "Trần Thị Mai",
            "TenDangNhap": "nv02",
            "TenChucVu": "Thu ngân",
            "LaKhoiDoanhThu": True,
            "LuongTheoCa": 250000,
            "SoDonTiepNhan": 18,
            "SoHoaDonLap": 18,
            "SoDonGiao": 0,
            "SoPhieuKho": 0,
            "SoCaTrucThay": 1,
            "DoanhThuThang": 6000000,
            "TyLeDongGopPct": 100.0,
            "CaThuong": 8,
            "CaTangCaX2": 2,
            "CaLeTetX3": 1,
            "TongCaLam": 11,
            "SoBuoiNghi": 0,
            "DiemChamChi": 138,
            "HangChamChi": 1,
            "DanhHieuChamChi": "🏆 Chăm chỉ nhất tháng",
            "CoSoHieuSuat": "2% DT + mốc 5Tr · 1 trực thay",
            "LuongCaThuong": 2000000,
            "LuongTangCaX2": 1000000,
            "LuongNgayLeX3": 750000,
            "TongLuongCa": 3750000,
            "ThuongTrucThay": 100000,
            "ThuongDoanhThu": 420000,
            "ThuongHieuSuat": 100000,
            "ThuongChuyenCan": 500000,
            "ThuongChamChiNhat": 1000000,
            "TongThuong": 2020000,
            "SoBuoiNghiVuot": 0,
            "PhatNghiNhieu": 0,
            "ThucLinh": 5770000,
        }
        mock_payroll.return_value = {
            "month": "2027-01",
            "start_date": "2027-01-01",
            "end_date": "2027-01-31",
            "rows": [sample_row],
            "cashier_revenue": [sample_row],
            "top_revenue": [sample_row],
            "top_diligence": [sample_row],
            "diligence_winners": [sample_row],
            "totals": {
                "TongDoanhThu": 6000000,
                "TongHoaDon": 18,
                "TongCaLam": 11,
                "TongCaTangCa": 2,
                "TongCaLeTet": 1,
                "TongCaTrucThay": 1,
                "TongBuoiNghi": 0,
                "TongLuongCa": 3750000,
                "TongLuongX2": 1000000,
                "TongLuongX3": 750000,
                "TongThuongDoanhThu": 420000,
                "TongThuongHieuSuat": 100000,
                "TongThuongChamChi": 1500000,
                "TongThuong": 2020000,
                "TongPhat": 0,
                "TongThucLinh": 5770000,
                "SoNVPhatNghi": 0,
            },
            "rules": {
                "max_free_leaves": 2,
                "leave_penalty": 200000,
                "attendance_min_shifts": 10,
                "attendance_bonus": 500000,
                "commission_pct": 2,
                "substitute_bonus": 100000,
            },
        }

        # Chưa đăng nhập -> redirect login
        self.assertEqual(self.client.get("/reports/staff-payroll").status_code, 302)

        # Tất cả các vai trò không phải Quản lý đều bị chặn 403
        for emp_id, role in [
            (2, ROLE_CASHIER),
            (4, ROLE_SERVER),
            (6, ROLE_KITCHEN),
            (8, ROLE_WAREHOUSE),
        ]:
            self._login_as(emp_id, "Nhân viên", role)
            self.assertEqual(self.client.get("/reports/staff-payroll").status_code, 403)
            self.assertEqual(self.client.get("/reports/staff-payroll/export/excel").status_code, 403)
            self.assertEqual(self.client.post("/admin/shifts/10/pay-type", data={"loai_cong": "Tăng ca (x2)"}).status_code, 403)
        mock_payroll.assert_not_called()
        mock_pay_type.assert_not_called()

        # Chỉ Quản lý được phép xem trang bảng lương & xuất Excel & cập nhật hệ số x2/x3
        self._login_as(1, "Nguyễn Văn Hùng", ROLE_MANAGER)
        res = self.client.get("/reports/staff-payroll?month=2027-01")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Trần Thị Mai", html)
        self.assertIn("5.770.000 đ", html)
        self.assertIn("Chăm chỉ nhất tháng", html)

        res_xls = self.client.get("/reports/staff-payroll/export/excel?month=2027-01")
        self.assertEqual(res_xls.status_code, 200)
        self.assertIn("spreadsheetml", res_xls.content_type)
        wb = load_workbook(io.BytesIO(res_xls.data))
        self.assertIn("LuongThuongDoanhThuNV", wb.sheetnames)

        res_pt = self.client.post("/admin/shifts/10/pay-type", data={"loai_cong": "Tăng ca (x2)"})
        self.assertEqual(res_pt.status_code, 302)
        mock_pay_type.assert_called_once_with(10, "Tăng ca (x2)")

    # --- 17. Mã khuyến mãi Tết 2027 rõ ràng, tự động khóa mã hết hạn & Chatbox trực tiếp ---

    def test_tet_promo_clear_codes_and_auto_lock_expired(self) -> None:
        from utils.promo import evaluate_invoice_promotions, resolve_promo_by_code_or_id

        promos = [
            {
                "MaKM": 6,
                "MaCode": "TET2027",
                "TenKM": "Tết 2027 - Giảm 20% đơn từ 150.000đ",
                "MucUuDai": 20,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 150000,
                "GiamToiDa": 60000,
                "NgayBatDau": date(2027, 1, 1),
                "NgayKetThuc": date(2027, 2, 28),
                "TrangThai": "Đang diễn ra",
            },
            {
                "MaKM": 1,
                "MaCode": "NOEL2026",
                "TenKM": "Khuyến mãi Giáng sinh cũ",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "GiamToiDa": 50000,
                "NgayBatDau": date(2026, 12, 1),
                "NgayKetThuc": date(2026, 12, 31),
                "TrangThai": "Đang diễn ra",
            },
        ]
        ev = evaluate_invoice_promotions(promos, 200000, today=date(2027, 1, 15))
        self.assertEqual(ev[0]["MaCode"], "TET2027")
        self.assertTrue(ev[0]["Eligible"])
        self.assertFalse(ev[0]["AutoLocked"])
        self.assertEqual(ev[0]["EstimatedDiscount"], 40000)

        # Mã quá hạn -> tự động khóa (AutoLocked=True, Eligible=False)
        self.assertEqual(ev[1]["MaCode"], "NOEL2026")
        self.assertTrue(ev[1]["AutoLocked"])
        self.assertFalse(ev[1]["Eligible"])
        self.assertIn("tự động khóa", ev[1]["Reason"].lower())

        found, err = resolve_promo_by_code_or_id(ev, promo_code="tet2027")
        self.assertIsNone(err)
        self.assertEqual(found["MaKM"], 6)

    @patch(
        "models.menu_model.list_invoice_promotions",
        return_value=[
            {
                "MaKM": 6,
                "MaCode": "TET2027",
                "TenKM": "Khai Xuân 2027 - Giảm 20%",
                "MucUuDai": 20,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 150000,
                "GiamToiDa": 60000,
                "NgayBatDau": date(2027, 1, 1),
                "NgayKetThuc": date(2027, 12, 31),
                "TrangThai": "Đang diễn ra",
            }
        ],
    )
    def test_customer_chatbox_api_endpoint(self, _m_promos) -> None:
        res = self.client.post("/api/chat", json={"message": "Cho hỏi mã khuyến mãi Tết 2027"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("TET2027", data["reply"])
        self.assertTrue(len(data["links"]) >= 1)

        res_vip = self.client.post("/api/chat", json={"message": "Đặt tiệc phòng VIP báo giá thế nào?"})
        self.assertEqual(res_vip.status_code, 200)
        self.assertIn("VIP", res_vip.get_json()["reply"])

    # --- 18. So sánh doanh thu các Tháng / các Quý (Tăng / Giảm) & Món Best Seller ---

    def test_period_revenue_comparison_up_down_and_best_sellers(self) -> None:
        from models.report_model import compute_period_comparisons

        series = [
            {"KyBaoCao": "Quý 1/2026", "SoHoaDon": 20, "DoanhThu": 10000000},
            {"KyBaoCao": "Quý 2/2026", "SoHoaDon": 30, "DoanhThu": 15000000},
            {"KyBaoCao": "Quý 3/2026", "SoHoaDon": 24, "DoanhThu": 12000000},
            {"KyBaoCao": "Quý 4/2026", "SoHoaDon": 24, "DoanhThu": 12000000},
        ]
        comp = compute_period_comparisons(series)
        self.assertEqual(comp[0]["XuHuong"], "base")
        self.assertIsNone(comp[0]["ChenhLech"])

        # Q2 tăng +5.000.000đ (+50.0%)
        self.assertEqual(comp[1]["XuHuong"], "up")
        self.assertEqual(comp[1]["ChenhLech"], 5000000)
        self.assertEqual(comp[1]["TyLeTangTruongPct"], 50.0)

        # Q3 giảm -3.000.000đ (-20.0%)
        self.assertEqual(comp[2]["XuHuong"], "down")
        self.assertEqual(comp[2]["ChenhLech"], -3000000)
        self.assertEqual(comp[2]["TyLeTangTruongPct"], -20.0)

        # Q4 không đổi (0%)
        self.assertEqual(comp[3]["XuHuong"], "flat")
        self.assertEqual(comp[3]["TyLeTangTruongPct"], 0.0)

    @patch("models.report_model.get_best_sellers", return_value=[])
    @patch("models.table_model.list_tables", return_value=[])
    @patch("models.menu_model.list_promotions", return_value=[])
    @patch("models.menu_model.list_combos", return_value=[])
    @patch("models.menu_model.list_products", return_value=[])
    @patch("models.menu_model.list_categories", return_value=[])
    @patch(
        "models.menu_model.list_invoice_promotions",
        return_value=[
            {
                "MaKM": 6,
                "MaCode": "TET2027",
                "TenKM": "Tết 2027 - Giảm 20%",
                "MucUuDai": 20,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 150000,
                "GiamToiDa": 60000,
                "NgayBatDau": date(2027, 1, 1),
                "NgayKetThuc": date(2027, 12, 31),
                "TrangThai": "Đang diễn ra",
            },
            {
                "MaKM": 1,
                "MaCode": "EXPIRED2026",
                "TenKM": "Mã đã hết hạn cũ",
                "MucUuDai": 15,
                "DonViUuDai": "%",
                "GiaTriDonToiThieu": 100000,
                "GiamToiDa": 50000,
                "NgayBatDau": date(2026, 1, 1),
                "NgayKetThuc": date(2026, 12, 31),
                "TrangThai": "Đã kết thúc",
            },
        ],
    )
    def test_expired_locked_promos_hidden_on_customer_pages(self, *_mocks) -> None:
        # Trang chủ chỉ hiển thị TET2027, ẩn hoàn toàn EXPIRED2026
        home_html = self.client.get("/").get_data(as_text=True)
        self.assertIn("TET2027", home_html)
        self.assertNotIn("EXPIRED2026", home_html)

        # Giỏ hàng cũng chỉ hiển thị TET2027, ẩn hoàn toàn EXPIRED2026
        with self.client.session_transaction() as sess:
            sess["cart"] = [
                {"Key": "sp:1:", "Kind": "product", "MaSP": 1, "MaCombo": None, "TenMon": "Gà giòn", "DonGia": 200000, "SoLuong": 1, "GhiChuMon": ""}
            ]
        cart_html = self.client.get("/cart").get_data(as_text=True)
        self.assertIn("TET2027", cart_html)
        self.assertNotIn("EXPIRED2026", cart_html)

    @patch("models.report_model.get_best_sellers", return_value=[])
    @patch("models.menu_model.list_invoice_promotions", return_value=[])
    @patch("models.menu_model.list_promotions", return_value=[])
    @patch("models.menu_model.list_combos", return_value=[])
    @patch("models.menu_model.list_products", return_value=[])
    @patch("models.menu_model.list_categories", return_value=[])
    @patch(
        "models.inventory_model.get_global_urgent_alerts",
        return_value={
            "has_alerts": True,
            "total_count": 3,
            "urgent_requests": [
                {
                    "MaYeuCau": 12,
                    "TenNL": "Thịt gà tươi",
                    "SoLuongYeuCau": 10,
                    "DonViTinh": "kg",
                    "NhanVienBep": "Võ Minh Tuấn",
                    "TenSP": "Gà giòn vui vẻ",
                    "TrangThai": "Chờ kho xử lý",
                }
            ],
            "pending_requests_count": 1,
            "expired_lots": [
                {"MaLo": 5, "TenNL": "Bột chiên giòn", "HanSuDung": date(2026, 12, 20), "ConLai": 4, "DonViTinh": "kg", "SoNgayQuaHan": 12}
            ],
            "expiring_lots": [],
            "low_stock": [
                {"TenNL": "Dầu ăn thực vật", "TonToiThieu": 20, "TonHienTai": 0, "DonViTinh": "lít"}
            ],
            "out_of_stock": [
                {"TenNL": "Dầu ăn thực vật", "TonToiThieu": 20, "TonHienTai": 0, "DonViTinh": "lít"}
            ],
            "signature": "u:1:12|ex:1:5|soon:0|low:1",
        },
    )
    def test_global_center_screen_urgent_alert_modal_visibility(self, *_mocks) -> None:
        alert_app = create_app(
            {"TESTING": True, "CSRF_ENABLED": False, "SECRET_KEY": "alert-secret", "ENABLE_GLOBAL_ALERTS_IN_TEST": True}
        )
        client = alert_app.test_client()

        # Khách vãng lai KHÔNG thấy modal cảnh báo kho nội bộ
        anon_html = client.get("/").get_data(as_text=True)
        self.assertNotIn('id="jbGlobalUrgentModal"', anon_html)

        # Nhân viên kho / Quản lý thấy hộp thoại cảnh báo khẩn cấp cỡ lớn giữa màn hình
        with client.session_transaction() as sess:
            sess["user"] = {
                "MaNhanVien": 8,
                "HoTen": "Bùi Thị Thu",
                "TenDangNhap": "nv08",
                "MaChucVu": 5,
                "TenChucVu": ROLE_WAREHOUSE,
                "MoTaQuyen": "",
            }
        wh_html = client.get("/").get_data(as_text=True)
        self.assertIn('id="jbGlobalUrgentModal"', wh_html)
        self.assertIn("CẢNH BÁO KHẨN CẤP", wh_html)
        self.assertIn("Thịt gà tươi", wh_html)
        self.assertIn("Bột chiên giòn", wh_html)
        self.assertIn("HẾT SẠCH HÀNG", wh_html)


if __name__ == "__main__":
    unittest.main()
