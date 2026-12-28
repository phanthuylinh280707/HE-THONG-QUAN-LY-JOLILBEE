"""Model quản lý đơn hàng, giỏ hàng (sp_TaoDonHang), trạng thái (sp_CapNhatTrangThaiDon), bếp và giao hàng."""

from __future__ import annotations

from typing import Any

from config import ORDER_STATUS_FLOW
from utils.db import AppDBError, db_cursor, execute_write, query_all, query_one, rows_to_dicts


def list_channels() -> list[dict[str, Any]]:
    return query_all("SELECT MaKenh, TenKenh, LaDoiTac, MoTa FROM KENHDATHANG ORDER BY MaKenh")


def get_channel_id_by_name(name: str) -> int:
    row = query_one("SELECT MaKenh FROM KENHDATHANG WHERE TenKenh = ?", (name,))
    if row:
        return int(row["MaKenh"])
    fallback = query_one("SELECT TOP 1 MaKenh FROM KENHDATHANG ORDER BY MaKenh")
    return int(fallback["MaKenh"]) if fallback else 1


def next_takeaway_number() -> int:
    row = query_one(
        """
        SELECT ISNULL(MAX(SoThuTuMangDi), 100) + 1 AS NextNum
        FROM DONHANG
        WHERE LoaiPhucVu = N'Mang đi' AND CAST(NgayDat AS DATE) = CAST(GETDATE() AS DATE)
        """
    )
    return int(row["NextNum"]) if row else 101


def create_order_via_sp(
    ma_khach_hang: int | None,
    ma_nhan_vien: int,
    ma_kenh: int,
    loai_phuc_vu: str,
    items: list[dict[str, Any]],
    so_ban: int | None = None,
    so_thu_tu_mang_di: int | None = None,
    ghi_chu: str | None = None,
    delivery_info: dict[str, Any] | None = None,
) -> int:
    """Gọi dbo.sp_TaoDonHang (với TVP_ChiTietDon) và tạo bản ghi GIAOHANG trong cùng transaction."""
    if not items:
        raise AppDBError("Đơn hàng phải có ít nhất một món.", code=50001)

    if loai_phuc_vu == "Giao hàng tận nơi":
        if not delivery_info or not (delivery_info.get("TenNguoiNhan") and delivery_info.get("SoDienThoaiNhan") and delivery_info.get("DiaChiGiao")):
            raise AppDBError("Đơn giao hàng tận nơi bắt buộc nhập tên người nhận, số điện thoại và địa chỉ giao.")

    # Xây dựng batch T-SQL hoàn toàn tham số hóa cho dbo.TVP_ChiTietDon
    batch_lines = ["SET NOCOUNT ON;", "DECLARE @Ct dbo.TVP_ChiTietDon;"]
    params: list[Any] = []
    for item in items:
        batch_lines.append("INSERT INTO @Ct (MaSP, MaCombo, SoLuong, GhiChuMon) VALUES (?, ?, ?, ?);")
        params.extend(
            [
                item.get("MaSP"),
                item.get("MaCombo"),
                int(item["SoLuong"]),
                item.get("GhiChuMon") or None,
            ]
        )

    batch_lines.append("DECLARE @MaDon INT;")
    batch_lines.append(
        """
        EXEC dbo.sp_TaoDonHang
            @MaKhachHang = ?,
            @MaNhanVien = ?,
            @MaKenh = ?,
            @LoaiPhucVu = ?,
            @SoBan = ?,
            @SoThuTuMangDi = ?,
            @GhiChu = ?,
            @ChiTiet = @Ct,
            @MaDonHang = @MaDon OUTPUT;
        SELECT @MaDon AS MaDonHang;
        """
    )
    params.extend(
        [
            ma_khach_hang,
            ma_nhan_vien,
            ma_kenh,
            loai_phuc_vu,
            so_ban,
            so_thu_tu_mang_di,
            ghi_chu or None,
        ]
    )

    with db_cursor(commit=True) as cur:
        cur.execute("\n".join(batch_lines), tuple(params))
        while cur.description is None and cur.nextset():
            pass
        row = cur.fetchone()
        if not row or row[0] is None:
            raise AppDBError("Không thể khởi tạo đơn hàng.")
        ma_don = int(row[0])

        if loai_phuc_vu == "Giao hàng tận nơi" and delivery_info:
            cur.execute(
                """
                INSERT INTO GIAOHANG
                    (MaDonHang, TenNguoiNhan, SoDienThoaiNhan, DiaChiGiao, GhiChuDuongDi, PhiGiaoHang, ThoiGianHenGiao)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ma_don,
                    delivery_info["TenNguoiNhan"].strip(),
                    delivery_info["SoDienThoaiNhan"].strip(),
                    delivery_info["DiaChiGiao"].strip(),
                    delivery_info.get("GhiChuDuongDi") or None,
                    int(delivery_info.get("PhiGiaoHang") or 0),
                    delivery_info.get("ThoiGianHenGiao") or None,
                ),
            )
        return ma_don


def update_order_status_via_sp(
    ma_don_hang: int,
    trang_thai_moi: str,
    ma_nhan_vien: int,
    ly_do: str | None = None,
    ma_nhan_vien_duyet: int | None = None,
) -> None:
    """Chuyển trạng thái tuần tự hoặc hủy đơn qua dbo.sp_CapNhatTrangThaiDon."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            EXEC dbo.sp_CapNhatTrangThaiDon
                @MaDonHang = ?,
                @TrangThaiMoi = ?,
                @MaNhanVien = ?,
                @LyDo = ?,
                @MaNhanVienDuyet = ?;
            """,
            (ma_don_hang, trang_thai_moi, ma_nhan_vien, ly_do or None, ma_nhan_vien_duyet),
        )


def next_status_of(current_status: str) -> str | None:
    if current_status in ORDER_STATUS_FLOW:
        idx = ORDER_STATUS_FLOW.index(current_status)
        if idx + 1 < len(ORDER_STATUS_FLOW):
            return ORDER_STATUS_FLOW[idx + 1]
    return None


def adjust_order_add_item(
    ma_don_hang: int,
    ma_sp: int | None,
    ma_combo: int | None,
    so_luong: int,
    ghi_chu_mon: str | None,
    ly_do: str,
    ma_nv_thuc_hien: int,
    ma_nv_duyet: int | None,
) -> None:
    """Thêm món vào đơn hàng đã lập, kiểm tra quyền duyệt nếu đã vào bếp và ghi NHATKY_DONHANG."""
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT TrangThaiDon FROM DONHANG WHERE MaDonHang = ?", (ma_don_hang,))
        row = cur.fetchone()
        if not row:
            raise AppDBError("Không tìm thấy đơn hàng.", code=50010)
        status = row[0]
        if status in ("Đã phục vụ/Đã giao", "Đã hủy"):
            raise AppDBError("Không thể điều chỉnh đơn đã hoàn tất hoặc đã hủy.")
        if status in ("Đang chế biến", "Đã hoàn thành", "Sẵn sàng phục vụ/giao") and not ma_nv_duyet:
            raise AppDBError("Điều chỉnh đơn sau khi đã vào bếp bắt buộc phải có Quản lý duyệt.")

        cur.execute("SELECT 1 FROM HOADON WHERE MaDonHang = ?", (ma_don_hang,))
        if cur.fetchone():
            raise AppDBError("Đơn hàng đã lập hóa đơn, không thể thêm món.")

        if ma_sp:
            cur.execute("SELECT TenSP, DonGia FROM SANPHAM WHERE MaSP = ?", (ma_sp,))
        else:
            cur.execute("SELECT TenCombo, GiaCombo FROM COMBO WHERE MaCombo = ?", (ma_combo,))
        item_row = cur.fetchone()
        if not item_row:
            raise AppDBError("Không tìm thấy sản phẩm hoặc combo được chọn.")
        ten_mon, don_gia = item_row[0], item_row[1]

        cur.execute("SELECT ISNULL(MAX(STT), 0) + 1 FROM CT_DONHANG WHERE MaDonHang = ?", (ma_don_hang,))
        next_stt = int(cur.fetchone()[0])

        cur.execute(
            """
            INSERT INTO CT_DONHANG (MaDonHang, STT, MaSP, MaCombo, SoLuong, DonGiaBan, GhiChuMon)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (ma_don_hang, next_stt, ma_sp, ma_combo, so_luong, don_gia, ghi_chu_mon or None),
        )
        cur.execute(
            """
            INSERT INTO NHATKY_DONHANG
                (MaDonHang, LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, MaNhanVienThucHien, MaNhanVienDuyet)
            VALUES (?, N'Thêm món', NULL, ?, ?, ?, ?)
            """,
            (ma_don_hang, f"Thêm {so_luong} x {ten_mon}", ly_do or "Khách gọi thêm món", ma_nv_thuc_hien, ma_nv_duyet),
        )


def adjust_order_delivery_address(
    ma_don_hang: int,
    dia_chi_moi: str,
    ghi_chu_duong: str | None,
    ly_do: str,
    ma_nv_thuc_hien: int,
    ma_nv_duyet: int | None,
) -> None:
    """Đổi địa chỉ giao hàng và lưu vết đầy đủ trong NHATKY_DONHANG."""
    with db_cursor(commit=True) as cur:
        cur.execute("SELECT DiaChiGiao FROM GIAOHANG WHERE MaDonHang = ?", (ma_don_hang,))
        row = cur.fetchone()
        if not row:
            raise AppDBError("Đơn hàng này không phải đơn giao hàng tận nơi.")
        dia_chi_cu = row[0]
        cur.execute(
            "UPDATE GIAOHANG SET DiaChiGiao = ?, GhiChuDuongDi = ? WHERE MaDonHang = ?",
            (dia_chi_moi.strip(), ghi_chu_duong or None, ma_don_hang),
        )
        cur.execute(
            """
            INSERT INTO NHATKY_DONHANG
                (MaDonHang, LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, MaNhanVienThucHien, MaNhanVienDuyet)
            VALUES (?, N'Đổi địa chỉ', ?, ?, ?, ?, ?)
            """,
            (ma_don_hang, dia_chi_cu, dia_chi_moi.strip(), ly_do or "Khách đổi địa chỉ giao", ma_nv_thuc_hien, ma_nv_duyet),
        )


def list_orders(
    status: str | None = None,
    channel_id: int | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    where = []
    params: list[Any] = []
    if status:
        where.append("dh.TrangThaiDon = ?")
        params.append(status)
    if channel_id:
        where.append("dh.MaKenh = ?")
        params.append(channel_id)
    if search:
        s = search.strip()
        if s.isdigit():
            where.append("(dh.MaDonHang = ? OR kh.SoDienThoai LIKE ?)")
            params.extend([int(s), f"%{s}%"])
        else:
            where.append("(kh.HoTen LIKE ? OR kh.SoDienThoai LIKE ? OR nv.HoTen LIKE ?)")
            like = f"%{s}%"
            params.extend([like, like, like])

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    sql = f"""
        SELECT dh.MaDonHang, dh.NgayDat, dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi,
               dh.TrangThaiDon, dh.GhiChu,
               kd.TenKenh, kd.LaDoiTac,
               kh.HoTen AS TenKhachHang, kh.SoDienThoai AS SDTKhach,
               nv.HoTen AS NhanVienTiepNhan,
               hd.MaHoaDon,
               (SELECT ISNULL(SUM(ct.SoLuong * ct.DonGiaBan), 0)
                FROM CT_DONHANG ct WHERE ct.MaDonHang = dh.MaDonHang) AS TamTinh,
               (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan
        FROM DONHANG dh
        JOIN KENHDATHANG kd   ON kd.MaKenh = dh.MaKenh
        JOIN NHANVIEN nv      ON nv.MaNhanVien = dh.MaNhanVien
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        LEFT JOIN HOADON hd   ON hd.MaDonHang = dh.MaDonHang
        {where_sql}
        ORDER BY dh.NgayDat DESC, dh.MaDonHang DESC
    """
    return query_all(sql, tuple(params))


def get_order_detail(ma_don_hang: int) -> dict[str, Any] | None:
    order = query_one(
        """
        SELECT dh.MaDonHang, dh.MaKhachHang, dh.MaNhanVien, dh.MaKenh, dh.NgayDat,
               dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi, dh.TrangThaiDon, dh.GhiChu,
               kd.TenKenh, kd.LaDoiTac,
               nv.HoTen AS NhanVienTiepNhan,
               kh.HoTen AS TenKhachHang, kh.SoDienThoai AS SDTKhach,
               t.MaThe, t.DiemTichLuy, t.TrangThai AS TrangThaiThe,
               h.TenHang, h.TyLeUuDai, h.DiemToiThieu AS HangDiemToiThieu
        FROM DONHANG dh
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        JOIN NHANVIEN nv    ON nv.MaNhanVien = dh.MaNhanVien
        LEFT JOIN KHACHHANG kh ON kh.MaKhachHang = dh.MaKhachHang
        LEFT JOIN THETHANHVIEN t ON t.MaKhachHang = kh.MaKhachHang AND t.TrangThai = N'Đang hoạt động'
        LEFT JOIN HANGTHANHVIEN h ON h.MaHang = t.MaHang
        WHERE dh.MaDonHang = ?
        """,
        (ma_don_hang,),
    )
    if not order:
        return None

    order["ChiTiet"] = query_all(
        """
        SELECT STT, TenMon, SoLuong, DonGiaBan, ThanhTien, GhiChuMon
        FROM vw_ChiTietDonHang
        WHERE MaDonHang = ?
        ORDER BY STT
        """,
        (ma_don_hang,),
    )
    order["TamTinh"] = sum(int(i["ThanhTien"]) for i in order["ChiTiet"])

    order["GiaoHang"] = query_one(
        """
        SELECT gh.*, nv.HoTen AS NhanVienGiao
        FROM GIAOHANG gh
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = gh.MaNhanVienGiao
        WHERE gh.MaDonHang = ?
        """,
        (ma_don_hang,),
    )
    order["NhatKy"] = query_all(
        """
        SELECT nk.MaNhatKy, nk.LoaiThaoTac, nk.GiaTriCu, nk.GiaTriMoi, nk.LyDo, nk.ThoiGian,
               nvt.HoTen AS NguoiThucHien, nvd.HoTen AS NguoiDuyet
        FROM NHATKY_DONHANG nk
        JOIN NHANVIEN nvt ON nvt.MaNhanVien = nk.MaNhanVienThucHien
        LEFT JOIN NHANVIEN nvd ON nvd.MaNhanVien = nk.MaNhanVienDuyet
        WHERE nk.MaDonHang = ?
        ORDER BY nk.ThoiGian ASC, nk.MaNhatKy ASC
        """,
        (ma_don_hang,),
    )
    order["HoaDon"] = query_one(
        """
        SELECT hd.*, nv.HoTen AS NhanVienLap, km.TenKM,
               ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
               ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
               (hd.TongTienHang - hd.TienGiamGia) AS TienTruocThue,
               (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan
        FROM HOADON hd
        JOIN NHANVIEN nv ON nv.MaNhanVien = hd.MaNhanVienLap
        LEFT JOIN KHUYENMAI km ON km.MaKM = hd.MaKM
        WHERE hd.MaDonHang = ?
        """,
        (ma_don_hang,),
    )
    if order["HoaDon"]:
        order["ThanhToan"] = query_all(
            """
            SELECT MaThanhToan, PhuongThuc, SoTien, ThoiGian, MaThamChieu, TrangThai
            FROM THANHTOAN
            WHERE MaHoaDon = ?
            ORDER BY ThoiGian DESC
            """,
            (int(order["HoaDon"]["MaHoaDon"]),),
        )
    else:
        order["ThanhToan"] = []
    return order


def list_orders_by_ids(order_ids: list[int]) -> list[dict[str, Any]]:
    """Lấy danh sách đơn hàng theo tập mã đơn (dùng cho đơn vừa đặt trong phiên trình duyệt của khách)."""
    clean_ids = [int(i) for i in order_ids if str(i).isdigit()]
    if not clean_ids:
        return []
    placeholders = ",".join("?" for _ in clean_ids)
    rows = query_all(
        f"""
        SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.SoBan,
               dh.SoThuTuMangDi, dh.TrangThaiDon, hd.MaHoaDon,
               ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
               ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
               (SELECT ISNULL(SUM(ct.SoLuong * ct.DonGiaBan), 0) FROM CT_DONHANG ct WHERE ct.MaDonHang = dh.MaDonHang) AS TamTinh,
               (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan,
               tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
        FROM DONHANG dh
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        LEFT JOIN HOADON hd ON hd.MaDonHang = dh.MaDonHang
        OUTER APPLY (
            SELECT TOP 1 PhuongThuc, TrangThai FROM THANHTOAN WHERE MaHoaDon = hd.MaHoaDon ORDER BY ThoiGian DESC
        ) tt
        WHERE dh.MaDonHang IN ({placeholders})
        ORDER BY dh.NgayDat DESC, dh.MaDonHang DESC
        """,
        tuple(clean_ids),
    )
    for r in rows:
        _hydrate_public_order_row(r)
    return rows


def _hydrate_public_order_row(r: dict[str, Any]) -> None:
    ma_don = int(r["MaDonHang"])
    r["ChiTiet"] = query_all(
        "SELECT STT, TenMon, SoLuong, DonGiaBan, ThanhTien, GhiChuMon FROM vw_ChiTietDonHang WHERE MaDonHang = ? ORDER BY STT",
        (ma_don,),
    )
    r["NhatKy"] = query_all(
        """
        SELECT LoaiThaoTac, GiaTriCu, GiaTriMoi, LyDo, ThoiGian
        FROM NHATKY_DONHANG
        WHERE MaDonHang = ?
        ORDER BY ThoiGian ASC, MaNhatKy ASC
        """,
        (ma_don,),
    )
    r["GiaoHang"] = query_one(
        """
        SELECT gh.TenNguoiNhan, gh.DiaChiGiao, gh.PhiGiaoHang, gh.ThoiGianGiaoThucTe, nv.HoTen AS NhanVienGiao
        FROM GIAOHANG gh
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = gh.MaNhanVienGiao
        WHERE gh.MaDonHang = ?
        """,
        (ma_don,),
    )
    status = r.get("TrangThaiDon") or ""
    r["StepIndex"] = ORDER_STATUS_FLOW.index(status) if status in ORDER_STATUS_FLOW else -1


def track_orders_public(keyword: str) -> list[dict[str, Any]]:
    """Tra cứu đơn hàng công khai theo mã đơn, mã hóa đơn hoặc số điện thoại khách hàng."""
    kw = keyword.strip()
    if not kw:
        return []

    if kw.isdigit() and len(kw) <= 8:
        num = int(kw)
        rows = query_all(
            """
            SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.SoBan,
                   dh.SoThuTuMangDi, dh.TrangThaiDon, hd.MaHoaDon,
                   ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
                   ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
                   (SELECT ISNULL(SUM(ct.SoLuong * ct.DonGiaBan), 0) FROM CT_DONHANG ct WHERE ct.MaDonHang = dh.MaDonHang) AS TamTinh,
                   (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan,
                   tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
            FROM DONHANG dh
            JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
            LEFT JOIN HOADON hd ON hd.MaDonHang = dh.MaDonHang
            OUTER APPLY (
                SELECT TOP 1 PhuongThuc, TrangThai FROM THANHTOAN WHERE MaHoaDon = hd.MaHoaDon ORDER BY ThoiGian DESC
            ) tt
            WHERE dh.MaDonHang = ? OR hd.MaHoaDon = ?
            ORDER BY dh.NgayDat DESC
            """,
            (num, num),
        )
    else:
        rows = query_all(
            """
            SELECT dh.MaDonHang, dh.NgayDat, kd.TenKenh, dh.LoaiPhucVu, dh.SoBan,
                   dh.SoThuTuMangDi, dh.TrangThaiDon, hd.MaHoaDon,
                   ISNULL(hd.ThueVATPhanTram, 0) AS ThueVATPhanTram,
                   ISNULL(hd.TienThueVAT, 0) AS TienThueVAT,
                   (SELECT ISNULL(SUM(ct.SoLuong * ct.DonGiaBan), 0) FROM CT_DONHANG ct WHERE ct.MaDonHang = dh.MaDonHang) AS TamTinh,
                   (hd.TongTienHang - hd.TienGiamGia + ISNULL(hd.TienThueVAT, 0) + hd.PhiGiaoHang) AS TongThanhToan,
                   tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
            FROM KHACHHANG kh
            JOIN DONHANG dh ON dh.MaKhachHang = kh.MaKhachHang
            JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
            LEFT JOIN HOADON hd ON hd.MaDonHang = dh.MaDonHang
            OUTER APPLY (
                SELECT TOP 1 PhuongThuc, TrangThai FROM THANHTOAN WHERE MaHoaDon = hd.MaHoaDon ORDER BY ThoiGian DESC
            ) tt
            WHERE kh.SoDienThoai = ?
            ORDER BY dh.NgayDat DESC
            """,
            (kw,),
        )

    for r in rows:
        _hydrate_public_order_row(r)
    return rows


def get_order_status_snapshot(ma_don_hang: int) -> dict[str, Any] | None:
    """Trả về trạng thái hiện tại + lịch sử công đoạn của 1 đơn cho API tự động cập nhật phía khách hàng."""
    row = query_one(
        """
        SELECT dh.MaDonHang, dh.TrangThaiDon, dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi,
               hd.MaHoaDon, tt.PhuongThuc, tt.TrangThai AS TrangThaiTT
        FROM DONHANG dh
        LEFT JOIN HOADON hd ON hd.MaDonHang = dh.MaDonHang
        OUTER APPLY (
            SELECT TOP 1 PhuongThuc, TrangThai FROM THANHTOAN WHERE MaHoaDon = hd.MaHoaDon ORDER BY ThoiGian DESC
        ) tt
        WHERE dh.MaDonHang = ?
        """,
        (int(ma_don_hang),),
    )
    if not row:
        return None
    status = row["TrangThaiDon"]
    logs = query_all(
        """
        SELECT LoaiThaoTac, GiaTriMoi, LyDo, CONVERT(VARCHAR(16), ThoiGian, 120) AS ThoiGian
        FROM NHATKY_DONHANG
        WHERE MaDonHang = ?
        ORDER BY ThoiGian ASC, MaNhatKy ASC
        """,
        (int(ma_don_hang),),
    )
    return {
        "MaDonHang": int(row["MaDonHang"]),
        "TrangThaiDon": status,
        "StepIndex": ORDER_STATUS_FLOW.index(status) if status in ORDER_STATUS_FLOW else -1,
        "IsCanceled": status == "Đã hủy",
        "MaHoaDon": int(row["MaHoaDon"]) if row.get("MaHoaDon") else None,
        "PhuongThuc": row.get("PhuongThuc"),
        "TrangThaiTT": row.get("TrangThaiTT"),
        "Logs": logs,
    }


def list_kitchen_queue() -> list[dict[str, Any]]:
    """Hàng đợi bếp đọc từ DONHANG + vw_ChiTietDonHang cho các đơn đang chờ/chế biến."""
    orders = query_all(
        """
        SELECT dh.MaDonHang, dh.NgayDat, dh.LoaiPhucVu, dh.SoBan, dh.SoThuTuMangDi,
               dh.TrangThaiDon, dh.GhiChu, kd.TenKenh
        FROM DONHANG dh
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        WHERE dh.TrangThaiDon IN (N'Đã xác nhận', N'Đang chế biến', N'Đã hoàn thành')
        ORDER BY CASE dh.TrangThaiDon
                    WHEN N'Đang chế biến' THEN 0
                    WHEN N'Đã xác nhận' THEN 1
                    ELSE 2 END,
                 dh.NgayDat ASC
        """
    )
    if not orders:
        return []
    details = query_all(
        """
        SELECT MaDonHang, STT, TenMon, SoLuong, GhiChuMon
        FROM vw_ChiTietDonHang
        WHERE TrangThaiDon IN (N'Đã xác nhận', N'Đang chế biến', N'Đã hoàn thành')
        ORDER BY MaDonHang, STT
        """
    )
    by_order: dict[int, list[dict[str, Any]]] = {}
    for d in details:
        by_order.setdefault(int(d["MaDonHang"]), []).append(d)
    for o in orders:
        o["ChiTiet"] = by_order.get(int(o["MaDonHang"]), [])
    return orders


def list_deliveries(only_active: bool = False) -> list[dict[str, Any]]:
    where = "WHERE dh.TrangThaiDon NOT IN (N'Đã phục vụ/Đã giao', N'Đã hủy')" if only_active else ""
    return query_all(
        f"""
        SELECT gh.MaDonHang, gh.TenNguoiNhan, gh.SoDienThoaiNhan, gh.DiaChiGiao,
               gh.GhiChuDuongDi, gh.PhiGiaoHang, gh.ThoiGianHenGiao,
               gh.MaNhanVienGiao, nv.HoTen AS NhanVienGiao, gh.ThoiGianGiaoThucTe,
               dh.NgayDat, dh.TrangThaiDon, kd.TenKenh
        FROM GIAOHANG gh
        JOIN DONHANG dh ON dh.MaDonHang = gh.MaDonHang
        JOIN KENHDATHANG kd ON kd.MaKenh = dh.MaKenh
        LEFT JOIN NHANVIEN nv ON nv.MaNhanVien = gh.MaNhanVienGiao
        {where}
        ORDER BY CASE WHEN gh.ThoiGianGiaoThucTe IS NULL THEN 0 ELSE 1 END, dh.NgayDat DESC
        """
    )


def assign_delivery_driver(ma_don_hang: int, ma_nv_giao: int) -> None:
    execute_write(
        "UPDATE GIAOHANG SET MaNhanVienGiao = ? WHERE MaDonHang = ?",
        (ma_nv_giao, ma_don_hang),
    )


def complete_delivery(ma_don_hang: int, actor_id: int) -> None:
    """Cập nhật thời gian giao thực tế và chuyển đơn sang 'Đã phục vụ/Đã giao' qua sp_CapNhatTrangThaiDon."""
    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            EXEC dbo.sp_CapNhatTrangThaiDon
                @MaDonHang = ?,
                @TrangThaiMoi = N'Đã phục vụ/Đã giao',
                @MaNhanVien = ?,
                @LyDo = N'Giao hàng thành công';
            """,
            (ma_don_hang, actor_id),
        )
        cur.execute(
            """
            UPDATE GIAOHANG
            SET ThoiGianGiaoThucTe = GETDATE(),
                MaNhanVienGiao = COALESCE(MaNhanVienGiao, ?)
            WHERE MaDonHang = ?
            """,
            (actor_id, ma_don_hang),
        )
