// Tiện ích giao diện cho giỏ hàng, POS và phiếu kho động

document.addEventListener("DOMContentLoaded", () => {
    // Ẩn/hiện trường nhập theo loại phục vụ (Ăn tại quán / Mang đi / Giao hàng tận nơi)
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

    // Thêm/xóa dòng động trong biểu mẫu (POS, Combo, Phiếu nhập, Phiếu xuất)
    document.querySelectorAll("[data-add-row]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-add-row");
            const container = document.getElementById(targetId);
            if (!container) return;
            const firstRow = container.querySelector(".dynamic-row");
            if (!firstRow) return;
            const clone = firstRow.cloneNode(true);
            clone.querySelectorAll("input").forEach((inp) => {
                if (inp.type === "number") {
                    inp.value = inp.getAttribute("data-default") || "1";
                } else {
                    inp.value = "";
                }
            });
            container.appendChild(clone);
        });
    });

    document.addEventListener("click", (e) => {
        const rm = e.target.closest("[data-remove-row]");
        if (!rm) return;
        const row = rm.closest(".dynamic-row");
        const container = row ? row.parentElement : null;
        if (row && container && container.querySelectorAll(".dynamic-row").length > 1) {
            row.remove();
        }
    });
});
