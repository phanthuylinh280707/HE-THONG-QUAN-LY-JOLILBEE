// Tiện ích giao diện cho giỏ hàng, phương thức thanh toán, xem trước ảnh món ăn & phiếu kho động

document.addEventListener("DOMContentLoaded", () => {
    // 1. Ẩn/hiện trường nhập theo loại phục vụ (Ăn tại quán / Mang đi / Giao hàng tận nơi)
    const serviceRadios = document.querySelectorAll('input[name="loai_phuc_vu"], select[name="loai_phuc_vu"]');
    const toggleServiceFields = () => {
        let selected = "";
        serviceRadios.forEach((el) => {
            if (el.tagName === "SELECT") {
                selected = el.value;
            } else if (el.checked) {
                selected = el.value;
            }
        });
        document.querySelectorAll(".service-field-dinein").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Ăn tại quán");
        });
        document.querySelectorAll(".service-field-takeaway").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Mang đi");
        });
        document.querySelectorAll(".service-field-delivery").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Giao hàng tận nơi");
        });
    };
    if (serviceRadios.length > 0) {
        serviceRadios.forEach((el) => el.addEventListener("change", toggleServiceFields));
        toggleServiceFields();
    }

    // 2. Ẩn/hiện thông tin bổ sung theo phương thức thanh toán trên trang giỏ hàng
    const payRadios = document.querySelectorAll('input[name="phuong_thuc_tt"]');
    const togglePaymentFields = () => {
        let selected = "";
        payRadios.forEach((el) => {
            if (el.checked) selected = el.value;
        });
        document.querySelectorAll(".cart-pay-bank").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Quét mã QR");
        });
        document.querySelectorAll(".cart-pay-card").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Thẻ ngân hàng");
        });
        document.querySelectorAll(".cart-pay-ewallet").forEach((el) => {
            el.classList.toggle("d-none", selected !== "Ví điện tử");
        });
    };
    if (payRadios.length > 0) {
        payRadios.forEach((el) => el.addEventListener("change", togglePaymentFields));
        togglePaymentFields();
    }

    // 3. Xem trước ảnh món ăn / combo ngay khi chọn tệp ảnh hoặc đổi món trong modal
    document.addEventListener("change", (e) => {
        const input = e.target;
        if (input.tagName === "SELECT" && input.hasAttribute("data-expiry-preset")) {
            const days = parseInt(input.value, 10);
            if (!days) return;
            const row = input.closest(".dynamic-row");
            if (!row) return;
            const nsxInput = row.querySelector('input[name="ngay_sx[]"]');
            const hsdInput = row.querySelector('input[name="han_sd[]"]');
            if (!hsdInput) return;
            const base = nsxInput && nsxInput.value ? new Date(nsxInput.value + "T00:00:00") : new Date();
            base.setDate(base.getDate() + days);
            hsdInput.value = base.toISOString().slice(0, 10);
            return;
        }
        if (input.tagName === "SELECT" && input.hasAttribute("data-image-select")) {
            const opt = input.options[input.selectedIndex];
            const modal = input.closest(".modal");
            const img = modal ? modal.querySelector("#quickFoodImagePreview") : null;
            if (img && opt && opt.dataset.img) {
                img.src = opt.dataset.img;
            }
            return;
        }
        if (input.tagName !== "INPUT" || input.type !== "file" || input.name !== "image_file") return;
        const file = input.files && input.files[0];
        if (!file) return;
        const targetSel = input.getAttribute("data-image-preview");
        const row = input.closest("tr") || input.closest(".card-body") || input.closest(".modal-body");
        const img = targetSel ? document.querySelector(targetSel) : (row ? row.querySelector("img") : null);
        if (!img) return;
        const reader = new FileReader();
        reader.onload = (ev) => {
            if (ev.target && ev.target.result) {
                img.src = ev.target.result;
            }
        };
        reader.readAsDataURL(file);
    });

    document.addEventListener("input", (e) => {
        const input = e.target;
        if (input.tagName !== "INPUT" || !input.hasAttribute("data-image-url-preview")) return;
        const val = input.value.trim();
        if (!val) return;
        const img = document.querySelector(input.getAttribute("data-image-url-preview"));
        if (img && (val.startsWith("http://") || val.startsWith("https://") || val.startsWith("/"))) {
            img.src = val;
        }
    });

    // 4. Thêm/xóa dòng động trong biểu mẫu (POS, Combo, Phiếu nhập, Phiếu xuất)
    document.querySelectorAll("[data-add-row]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-add-row");
            const container = document.getElementById(targetId);
            if (!container) return;
            const firstRow = container.querySelector(".dynamic-row");
            if (!firstRow) return;
            const clone = firstRow.cloneNode(true);
            clone.querySelectorAll("input").forEach((inp) => {
                if (inp.type === "number" || inp.type === "date") {
                    inp.value = inp.getAttribute("data-default") || (inp.type === "number" ? "1" : "");
                } else {
                    inp.value = "";
                }
            });
            container.appendChild(clone);
        });
    });

    document.addEventListener("click", (e) => {
        const thumbBtn = e.target.closest("[data-combo-thumb]");
        if (thumbBtn) {
            const mainImg = document.getElementById("comboMainImage");
            if (mainImg) {
                mainImg.src = thumbBtn.getAttribute("data-combo-thumb");
            }
            document.querySelectorAll("[data-combo-thumb]").forEach((b) => b.classList.remove("active"));
            thumbBtn.classList.add("active");
            return;
        }
        const rm = e.target.closest("[data-remove-row]");
        if (!rm) return;
        const row = rm.closest(".dynamic-row");
        const container = row ? row.parentElement : null;
        if (row && container && container.querySelectorAll(".dynamic-row").length > 1) {
            row.remove();
        }
    });
});
