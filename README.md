# ỨNG DỤNG TỐI ƯU HÓA CẮT THÉP 1D (STEEL CUTTING OPTIMIZER)

Phần mềm giải bài toán **1D Cutting Stock Problem (1D-CSP)** và **Multiple Stock Size Cutting Stock Problem (MSSCSP)** kết hợp dồn phế liệu vào cây cuối cùng (Remnant Decal Optimization) phát triển bằng **Google OR-Tools CP-SAT**.

---

## 1. TÍNH NĂNG NỔI BẬT

1. **Bộ giải toán học mạnh mẽ (Google OR-Tools CP-SAT):**
   * Tối ưu đa mục tiêu: Tối thiểu số cây mua mới $\to$ Tận dụng tối đa phôi tồn kho $\to$ Tối đa hóa đoạn thừa cây cuối cùng (Decal thu hồi tái sử dụng) $\to$ Tối thiểu phế liệu vụn.
   * Xử lý cực nhanh (dưới 1 giây) cho hàng nghìn đến hàng triệu đoạn thép.

2. **Giao diện Windows trực quan (SteelCuttingGUI):**
   * Giao diện đồ họa chuẩn Windows với bảng tính đường kẻ sắc nét, phân màu xen kẽ tương phản cao (High-Contrast Zebra Striping).
   * **Điều hướng bàn phím siêu tốc:** Gõ Dài $\to$ Enter $\to$ Gõ Số lượng $\to$ Enter $\to$ Tự thêm dòng và lặp lại ngay lập tức (Hỗ trợ hoàn hảo bàn phím số Numpad).
   * **Bảo vệ phiên duy nhất (Single Instance):** Chống mở trùng lặp tiến trình, tự động kích hoạt cửa sổ đang làm việc lên màn hình.

3. **Tích hợp sâu với Microsoft Excel (.xlsx):**
   * **Nạp số liệu trực tiếp từ Excel:** Đọc định dạng 3 cột phẳng (`LOAI`, `Dài`, `Số lượng`) theo file mẫu `template_nhap_lieu.xlsx`.
   * **Xuất báo cáo Excel 2 Sheet chuyên nghiệp:**
     * `Sheet 1: 1. Bang_To_Hop_Cat`: Bảng số liệu chuẩn xưởng thi công cho kế toán và quản lý vật tư.
     * `Sheet 2: 2. So_Do_Cat_Truc_Quan`: Sơ đồ thanh cắt đồ họa màu sắc độ phân giải cao tỉ lệ milimet chuẩn xác, in ấn sắc nét cho thợ đứng máy cưa.

4. **Xuất báo cáo Web/HTML đồ họa:**
   * Sinh báo cáo tương tác HTML/SVG tự động mở trên trình duyệt (Edge, Chrome) với thẻ KPI và biểu đồ thanh trực quan.

---

## 2. HƯỚNG DẪN CÀI ĐẶT & CHẠY ỨNG DỤNG

### Chạy trực tiếp trên Windows (Không cần cài Python)
* Nháy đúp chuột vào file **`SteelCuttingGUI.exe`** để mở giao diện đồ họa.
* Nháy đúp chuột vào file **`SteelCuttingOptimizer.exe`** nếu muốn chạy giao diện dòng lệnh (CLI).

### Chạy từ mã nguồn Python
1. Cài đặt các thư viện phụ thuộc:
   ```powershell
   pip install -r requirements.txt
   ```
2. Khởi chạy giao diện đồ họa:
   ```powershell
   python gui_app.py
   ```
3. Hoặc chạy giao diện Console / Xuất báo cáo nhanh:
   ```powershell
   python app.py
   ```

---

## 3. CÁC TỆP TIN CHÍNH TRONG DỰ ÁN
* `optimizer.py`: Động cơ tối ưu hóa toán học OR-Tools CP-SAT.
* `app.py`: Logic xử lý báo cáo, đọc/xuất Excel và xuất báo cáo HTML.
* `gui_app.py`: Giao diện đồ họa Desktop Tkinter/TTK trên Windows.
* `template_nhap_lieu.xlsx`: Tệp Excel mẫu chuẩn 3 cột để nhập số liệu xưởng.
* `So_Do_Cat_Thep.xlsx`: Tệp Excel mẫu kết quả 2 Sheet (Số liệu + Sơ đồ trực quan).
* `requirements.txt`: Danh sách các thư viện Python (ortools, openpyxl, pillow, tabulate).
* `.gitignore`: Bộ lọc loại bỏ tệp rác Windows và tệp binary.
