<p align="center">
  <img src="app_logo_preview.png" width="140" alt="Steel Cutting Optimizer Logo" />
  <h1 align="center">ỨNG DỤNG TỐI ƯU HÓA CẮT THÉP 1D (STEEL CUTTING OPTIMIZER)</h1>
  <p align="center"><b>Giải pháp tối ưu hóa 1D-CSP & MSSCSP công nghiệp: Khớp 1-1 bảo tồn phôi, tối đa xả kho và gom Decal thu hồi cây cuối bằng Google OR-Tools CP-SAT</b></p>
</p>

---

## 1. TÍNH NĂNG NỔI BẬT

1. **Bộ giải toán học mạnh mẽ (Google OR-Tools CP-SAT):**
   * **Khớp trực tiếp 1-1 (Exact Match Pre-assignment):** Tự động nhận diện phôi tồn có kích thước trùng khít với chi tiết cần cắt để bảo toàn nguyên cây, 0 phế liệu, không tốn nhát cắt.
   * **Tối ưu đa mục tiêu:** Tối thiểu số cây mua mới $\to$ Tận dụng tối đa phôi tồn kho $\to$ Ép phế liệu vụn về sát 0 $\to$ Gom đoạn thừa vào cây cuối cùng (**Decal thu hồi tái sử dụng**).
   * **Chế độ ghép phôi tồn kho (Giai đoạn 1):** Cho phép để trống cây mua mới để ưu tiên xả sạch phôi lẻ tại xưởng, kèm nút 1-click chuyển danh sách còn thiếu sang Bảng 1 để cắt đợt 2.
   * Xử lý cực nhanh (dưới 1 giây) cho hàng nghìn đến hàng triệu đoạn thép.

2. **Giao diện Windows chuyên nghiệp (SteelCuttingGUI):**
   * **Biểu tượng nhận diện đặc trưng (The Optimized I-Beam):** Tích hợp Icon đa tầng Windows (`.ico`) trên thanh tiêu đề, Taskbar và nhúng vào file `.exe`.
   * **Tự động lưu phiên làm việc (Session Persistence):** Tự động lưu và khôi phục dữ liệu đang nhập dở khi mở lại ứng dụng.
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
