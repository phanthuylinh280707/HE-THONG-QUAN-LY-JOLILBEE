"""Điểm khởi chạy chính của Website Quản lý Đặt hàng và Bán hàng Jollibee (Flask MVC)."""

from __future__ import annotations

from flask import Flask, render_template, session

from config import (
    Config,
    DEFAULT_VAT_RATE,
    ORDER_STATUS_FLOW,
    ROLE_CASHIER,
    ROLE_DELIVERY,
    ROLE_KITCHEN,
    ROLE_MANAGER,
    ROLE_SERVER,
    ROLE_WAREHOUSE,
)
from models import inventory_model
from models.billing_model import compute_vat_breakdown
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.billing_routes import billing_bp
from routes.inventory_routes import inventory_bp
from routes.order_routes import order_bp
from routes.public_routes import public_bp
from routes.report_routes import report_bp
from utils.auth import current_user
from utils.formatting import (
    format_date,
    format_datetime,
    format_number,
    format_vnd,
    get_csrf_token,
    status_badge,
    validate_csrf,
)
from utils.uploads import resolve_image_url


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Bộ lọc Jinja2 tiếng Việt
    app.jinja_env.filters["vnd"] = format_vnd
    app.jinja_env.filters["num"] = format_number
    app.jinja_env.filters["dt"] = format_datetime
    app.jinja_env.filters["d"] = format_date
    app.jinja_env.filters["badge"] = status_badge
    app.jinja_env.filters["img_url"] = resolve_image_url

    # Kiểm tra CSRF cho mọi POST/PUT/DELETE (có thể tắt trong unit test qua WTF_CSRF_ENABLED=False)
    @app.before_request
    def _csrf_protect():
        if app.config.get("CSRF_ENABLED", True):
            validate_csrf()

    # Biến toàn cục cho tất cả template
    @app.context_processor
    def _inject_globals():
        cart = session.get("cart") or []
        cart_count = sum(int(i.get("SoLuong", 0)) for i in cart) if isinstance(cart, list) else 0
        user = current_user()
        global_alerts = {
            "has_alerts": False,
            "total_count": 0,
            "urgent_requests": [],
            "pending_requests_count": 0,
            "expired_lots": [],
            "expiring_lots": [],
            "low_stock": [],
            "out_of_stock": [],
            "signature": "",
        }
        should_load_alerts = (
            user
            and user.get("TenChucVu") in (ROLE_MANAGER, ROLE_WAREHOUSE, ROLE_KITCHEN)
            and (not app.config.get("TESTING") or app.config.get("ENABLE_GLOBAL_ALERTS_IN_TEST"))
        )
        if should_load_alerts:
            try:
                global_alerts = inventory_model.get_global_urgent_alerts(warn_days=3)
            except Exception:
                pass
        return {
            "current_user": user,
            "cart_count": cart_count,
            "global_alerts": global_alerts,
            "csrf_token": get_csrf_token,
            "vat_breakdown": compute_vat_breakdown,
            "STORE_NAME": app.config["STORE_NAME"],
            "STORE_ADDRESS": app.config["STORE_ADDRESS"],
            "STORE_HOURS": app.config["STORE_HOURS"],
            "STORE_HOTLINE": app.config["STORE_HOTLINE"],
            "STORE_TAX_CODE": app.config["STORE_TAX_CODE"],
            "DEFAULT_VAT_RATE": DEFAULT_VAT_RATE,
            "ORDER_STATUS_FLOW": ORDER_STATUS_FLOW,
            "ROLE_MANAGER": ROLE_MANAGER,
            "ROLE_CASHIER": ROLE_CASHIER,
            "ROLE_SERVER": ROLE_SERVER,
            "ROLE_KITCHEN": ROLE_KITCHEN,
            "ROLE_WAREHOUSE": ROLE_WAREHOUSE,
            "ROLE_DELIVERY": ROLE_DELIVERY,
        }

    # Đăng ký 7 Blueprint (Controllers)
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(report_bp)

    # Trang lỗi thân thiện (không lộ stack trace / SQL)
    @app.errorhandler(400)
    def handle_400(err):
        return render_template("errors/error.html", code=400, title="Yêu cầu không hợp lệ", message=getattr(err, "description", "Dữ liệu gửi lên không hợp lệ.")), 400

    @app.errorhandler(403)
    def handle_403(_err):
        return render_template("errors/error.html", code=403, title="Không có quyền truy cập", message="Tài khoản của bạn không có quyền thực hiện chức năng này."), 403

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template("errors/error.html", code=404, title="Không tìm thấy trang", message="Đường dẫn bạn truy cập không tồn tại."), 404

    @app.errorhandler(413)
    def handle_413(_err):
        return render_template("errors/error.html", code=413, title="Tệp tải lên quá lớn", message="Dung lượng ảnh tải lên vượt quá giới hạn 5MB. Vui lòng chọn ảnh nhỏ hơn."), 413

    @app.errorhandler(500)
    def handle_500(_err):
        return render_template("errors/error.html", code=500, title="Lỗi hệ thống", message="Đã xảy ra lỗi khi xử lý yêu cầu. Vui lòng thử lại hoặc kiểm tra kết nối SQL Server."), 500

    return app


app = create_app()

if __name__ == "__main__":
    display_host = "127.0.0.1" if Config.HOST in ("0.0.0.0", "") else Config.HOST
    print(f"Website Jollibee dang chay tai: http://{display_host}:{Config.PORT}", flush=True)
    print(f"Trang dang nhap Quan ly:       http://{display_host}:{Config.PORT}/login", flush=True)
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
