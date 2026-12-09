"""
Giao diện đồ họa Windows (Desktop GUI) cho Phần mềm Tối ưu hóa Cắt Thép 1D.
Sử dụng Tkinter / TTK bản địa, không phụ thuộc thư viện đồ họa nặng.
Hỗ trợ:
- Nhập liệu bảng Đoạn cần cắt & Bảng phôi tồn kho trực tiếp trên lưới.
- Đọc/ghi file CSV/Excel thực tế của xưởng sản xuất.
- Chế độ ghép tồn kho không cần nhập cây mua mới (Giai đoạn 1) và nút chuyển phần còn thiếu cắt lần 2.
- Tự động lưu và khôi phục phiên làm việc gần nhất (Session persistence).
- Hiển thị KPI Cards và Bảng tổ hợp cắt chuẩn xưởng.
- Nút bấm xem Báo cáo đồ họa trực quan (SVG/HTML) trên trình duyệt.
"""

import os
import sys
import json
import webbrowser
import threading
from typing import Dict, List
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from optimizer import CuttingStockOptimizer, CutPattern
from app import generate_html_report, read_csv_data, read_file_data, get_base_dir, format_number, export_to_excel


class SteelCuttingGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Tối Ưu Hóa Cắt Thép 1D - Steel Cutting Optimizer")
        self.root.geometry("1100x700")
        self.root.minsize(900, 540)
        
        # Thiết lập biểu tượng Logo đặc trưng cho cửa sổ và Taskbar Windows
        base_dir = get_base_dir()
        icon_ico = os.path.join(base_dir, "app_icon.ico")
        icon_png = os.path.join(base_dir, "app_icon.png")
        if os.path.exists(icon_ico):
            try:
                self.root.iconbitmap(icon_ico)
            except Exception:
                pass
        if os.path.exists(icon_png):
            try:
                self._app_icon_img = tk.PhotoImage(file=icon_png)
                self.root.iconphoto(False, self._app_icon_img)
            except Exception:
                pass
        
        # Thiết lập style Clam để hiển thị đường kẻ bảng (grid lines & borders) chính xác
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except Exception:
            pass
            
        # Cấu hình viền khung và tiêu đề bảng như Excel
        self.style.configure(
            "Treeview.Heading",
            background="#e2e8f0",
            foreground="#0f172a",
            font=("Segoe UI", 9, "bold"),
            relief="solid",
            borderwidth=1
        )
        self.style.map(
            "Treeview.Heading",
            background=[("active", "#cbd5e1")]
        )
        self.style.configure(
            "Treeview",
            background="#ffffff",
            fieldbackground="#ffffff",
            rowheight=26,
            bordercolor="#cbd5e1",
            borderwidth=1,
            relief="solid"
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")]
        )
                
        self.current_result = None
        self.current_report_file = None
        self._create_menu()
        self._create_widgets()
        # Nạp dữ liệu phiên làm việc gần nhất nếu có
        self._load_last_session()
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)
        
    def _create_menu(self):
        menubar = tk.Menu(self.root)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Mở nạp file Excel (.xlsx) / CSV...", command=self.import_file)
        file_menu.add_command(label="Lưu dữ liệu ra file CSV...", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Xuất kết quả ra file Excel (.xlsx)...", command=self.export_excel)
        file_menu.add_separator()
        file_menu.add_command(label="Thoát", command=self.on_exit)
        menubar.add_cascade(label="Tệp tin", menu=file_menu) if hasattr(menubar, "add_cascade") else None
        
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Hướng dẫn sử dụng", command=self.show_help)
        help_menu.add_command(label="Giới thiệu", command=self.show_about)
        menubar.add_cascade(label="Trợ giúp", menu=help_menu)
        
        self.root.config(menu=menubar)

    def _create_widgets(self):
        # Top toolbar: Cố định ở cạnh trên
        toolbar = ttk.Frame(self.root, padding="6")
        toolbar.pack(side=tk.TOP, fill=tk.X)
        
        ttk.Button(toolbar, text="📁 Mở file Excel / CSV", command=self.import_file).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="💾 Lưu file CSV", command=self.export_csv).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="🗑️ Xóa trắng bảng", command=self.clear_all).pack(side=tk.LEFT, padx=4)

        # Thanh nút hành động cố định ở cạnh dưới (Pack TRƯỚC main_paned để KHÔNG BAO GIỜ bị che/cắt mất khi thu nhỏ cửa sổ)
        action_bar = ttk.Frame(self.root, padding="6 4 6 6")
        action_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=8)
        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(side=tk.BOTTOM, fill=tk.X)

        self.btn_solve = tk.Button(
            action_bar,
            text="⚡ BẮT ĐẦU TÍNH TOÁN TỐI ƯU HÓA (F5)",
            font=("Segoe UI", 11, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief=tk.RAISED,
            padx=16,
            pady=6,
            cursor="hand2",
            command=self.solve_optimization
        )
        self.btn_solve.pack(side=tk.LEFT, padx=4)
        self.root.bind("<F5>", lambda e: self.solve_optimization())
        
        self.btn_html = ttk.Button(action_bar, text="🌐 Báo Cáo Đồ Họa (HTML)", state=tk.DISABLED, command=self.open_html_report)
        self.btn_html.pack(side=tk.LEFT, padx=4)
        
        self.btn_excel = ttk.Button(action_bar, text="📊 Xuất File Excel (.xlsx)", state=tk.DISABLED, command=self.export_excel)
        self.btn_excel.pack(side=tk.LEFT, padx=4)
        
        self.lbl_status = ttk.Label(action_bar, text="Sẵn sàng.", font=("Segoe UI", 9, "italic"), foreground="#475569")
        self.lbl_status.pack(side=tk.RIGHT, padx=8)
        
        # Main split container (Chiếm trọn phần không gian còn lại ở giữa)
        main_paned = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        main_paned.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=8, pady=4)
        
        # --- KHUNG NHẬP LIỆU (UPPER FRAME) ---
        input_frame = ttk.Frame(main_paned, padding="4")
        main_paned.add(input_frame, weight=3)
        
        input_paned = ttk.PanedWindow(input_frame, orient=tk.HORIZONTAL)
        input_paned.pack(fill=tk.BOTH, expand=True)
        
        # Cột trái: ĐOẠN CẦN CẮT (DEMANDS)
        demands_box = ttk.LabelFrame(input_paned, text=" 1. Danh Sách Các Đoạn Cần Cắt (Demands) ", padding="6")
        input_paned.add(demands_box, weight=3)
        
        dem_input_row = ttk.Frame(demands_box)
        dem_input_row.pack(fill=tk.X, pady=4)
        ttk.Label(dem_input_row, text="Dài (mm):").pack(side=tk.LEFT, padx=2)
        self.entry_dem_len = ttk.Entry(dem_input_row, width=8)
        self.entry_dem_len.pack(side=tk.LEFT, padx=2)
        self.entry_dem_len.bind("<Return>", lambda e: self._on_dem_len_enter())
        self.entry_dem_len.bind("<KP_Enter>", lambda e: self._on_dem_len_enter())
        
        ttk.Label(dem_input_row, text="Số lượng:").pack(side=tk.LEFT, padx=2)
        self.entry_dem_qty = ttk.Entry(dem_input_row, width=6)
        self.entry_dem_qty.pack(side=tk.LEFT, padx=2)
        self.entry_dem_qty.bind("<Return>", lambda e: self._on_dem_qty_enter())
        self.entry_dem_qty.bind("<KP_Enter>", lambda e: self._on_dem_qty_enter())
        
        ttk.Button(dem_input_row, text="➕ Thêm", command=self.add_demand).pack(side=tk.LEFT, padx=3)
        self.btn_update_dem = ttk.Button(dem_input_row, text="💾 Cập nhật", command=self.update_demand, state=tk.DISABLED)
        self.btn_update_dem.pack(side=tk.LEFT, padx=3)
        ttk.Button(dem_input_row, text="❌ Xóa dòng", command=self.delete_demand, takefocus=False).pack(side=tk.LEFT, padx=3)
        
        # Treeview demands
        dem_tree_frame = ttk.Frame(demands_box)
        dem_tree_frame.pack(fill=tk.BOTH, expand=True, pady=4)
        self.tree_demands = ttk.Treeview(dem_tree_frame, columns=("len", "qty"), show="headings", height=6)
        self.tree_demands.heading("len", text="Chiều Dài (mm)")
        self.tree_demands.heading("qty", text="Số Lượng (đoạn)")
        self.tree_demands.column("len", anchor="center", width=140)
        self.tree_demands.column("qty", anchor="center", width=120)
        
        self.tree_demands.bind("<<TreeviewSelect>>", self._on_demand_selected)
        self.tree_demands.bind("<Double-1>", self._on_demand_double_click)
        self.tree_demands.bind("<Button-1>", self._on_dem_tree_click)
        self.tree_demands.bind("<Escape>", self._on_demand_escape)
        self.entry_dem_len.bind("<Escape>", self._on_demand_escape)
        self.entry_dem_qty.bind("<Escape>", self._on_demand_escape)
        
        dem_scroll = ttk.Scrollbar(dem_tree_frame, orient=tk.VERTICAL, command=self.tree_demands.yview)
        self.tree_demands.configure(yscrollcommand=dem_scroll.set)
        self.tree_demands.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        dem_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Cột phải: CẤU HÌNH CÂY MUA MỚI & PHÔI TỒN KHO
        stock_box = ttk.LabelFrame(input_paned, text=" 2. Phôi Cây Nguyên (Mua Mới & Tồn Kho) ", padding="6")
        input_paned.add(stock_box, weight=3)
        
        # Cây chuẩn mua mới
        std_row = ttk.Frame(stock_box)
        std_row.pack(fill=tk.X, pady=2)
        ttk.Label(std_row, text="Cây chuẩn mua mới (mm):", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=2)
        self.entry_std_len = ttk.Entry(std_row, width=10)
        self.entry_std_len.insert(0, "12000")
        self.entry_std_len.pack(side=tk.LEFT, padx=4)
        
        ttk.Label(std_row, text="Mạch cắt (kerf):").pack(side=tk.LEFT, padx=4)
        self.entry_kerf = ttk.Entry(std_row, width=4)
        self.entry_kerf.insert(0, "0")
        self.entry_kerf.pack(side=tk.LEFT, padx=2)
        
        ttk.Separator(stock_box, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=6)
        
        ttk.Label(stock_box, text="Cây phôi lẻ có sẵn tại xưởng (Tùy chọn):", font=("Segoe UI", 8, "italic")).pack(anchor=tk.W)
        inv_input_row = ttk.Frame(stock_box)
        inv_input_row.pack(fill=tk.X, pady=4)
        ttk.Label(inv_input_row, text="Dài (mm):").pack(side=tk.LEFT, padx=2)
        self.entry_inv_len = ttk.Entry(inv_input_row, width=8)
        self.entry_inv_len.pack(side=tk.LEFT, padx=2)
        self.entry_inv_len.bind("<Return>", lambda e: self._on_inv_len_enter())
        self.entry_inv_len.bind("<KP_Enter>", lambda e: self._on_inv_len_enter())
        
        ttk.Label(inv_input_row, text="Số lượng:").pack(side=tk.LEFT, padx=2)
        self.entry_inv_qty = ttk.Entry(inv_input_row, width=6)
        self.entry_inv_qty.pack(side=tk.LEFT, padx=2)
        self.entry_inv_qty.bind("<Return>", lambda e: self._on_inv_qty_enter())
        self.entry_inv_qty.bind("<KP_Enter>", lambda e: self._on_inv_qty_enter())
        
        ttk.Button(inv_input_row, text="➕ Thêm", command=self.add_inventory).pack(side=tk.LEFT, padx=3)
        self.btn_update_inv = ttk.Button(inv_input_row, text="💾 Cập nhật", command=self.update_inventory, state=tk.DISABLED)
        self.btn_update_inv.pack(side=tk.LEFT, padx=3)
        ttk.Button(inv_input_row, text="❌ Xóa dòng", command=self.delete_inventory, takefocus=False).pack(side=tk.LEFT, padx=3)
        
        # Treeview inventory
        inv_tree_frame = ttk.Frame(stock_box)
        inv_tree_frame.pack(fill=tk.BOTH, expand=True, pady=4)
        self.tree_inventory = ttk.Treeview(inv_tree_frame, columns=("len", "qty"), show="headings", height=5)
        self.tree_inventory.heading("len", text="Chiều Dài Phôi Tồn (mm)")
        self.tree_inventory.heading("qty", text="Số Cây Tồn")
        self.tree_inventory.column("len", anchor="center", width=140)
        self.tree_inventory.column("qty", anchor="center", width=120)
        
        self.tree_inventory.bind("<<TreeviewSelect>>", self._on_inventory_selected)
        self.tree_inventory.bind("<Double-1>", self._on_inventory_double_click)
        self.tree_inventory.bind("<Button-1>", self._on_inv_tree_click)
        self.tree_inventory.bind("<Escape>", self._on_inventory_escape)
        self.entry_inv_len.bind("<Escape>", self._on_inventory_escape)
        self.entry_inv_qty.bind("<Escape>", self._on_inventory_escape)
        
        inv_scroll = ttk.Scrollbar(inv_tree_frame, orient=tk.VERTICAL, command=self.tree_inventory.yview)
        self.tree_inventory.configure(yscrollcommand=inv_scroll.set)
        self.tree_inventory.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        inv_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # --- KHUNG KẾT QUẢ (LOWER FRAME) ---
        res_frame = ttk.LabelFrame(main_paned, text=" 3. Kết Quả Tổ Hợp Cắt Tối Ưu Toàn Cục ", padding="6")
        main_paned.add(res_frame, weight=4)
        
        # KPI Bar
        kpi_frame = ttk.Frame(res_frame)
        kpi_frame.pack(fill=tk.X, pady=4)
        
        self.lbl_kpi_total = ttk.Label(kpi_frame, text="Tổng cây phôi: --", font=("Segoe UI", 10, "bold"), foreground="#0f172a")
        self.lbl_kpi_total.pack(side=tk.LEFT, padx=12)
        
        self.lbl_kpi_buy = ttk.Label(kpi_frame, text="Cây mua mới: --", font=("Segoe UI", 10, "bold"), foreground="#b91c1c")
        self.lbl_kpi_buy.pack(side=tk.LEFT, padx=12)
        
        self.lbl_kpi_remnant = ttk.Label(kpi_frame, text="Đoạn thừa cây cuối (Decal): --", font=("Segoe UI", 10, "bold"), foreground="#15803d")
        self.lbl_kpi_remnant.pack(side=tk.LEFT, padx=12)
        
        self.lbl_kpi_waste = ttk.Label(kpi_frame, text="Phế liệu vụn: --", font=("Segoe UI", 10, "bold"), foreground="#475569")
        self.lbl_kpi_waste.pack(side=tk.LEFT, padx=12)

        # Khung thông báo các chi tiết còn thiếu cần cắt lần 2
        self.frame_pending = ttk.Frame(res_frame, padding="4")
        self.lbl_pending = ttk.Label(
            self.frame_pending,
            text="",
            font=("Segoe UI", 9, "bold"),
            foreground="#b45309"
        )
        self.lbl_pending.pack(side=tk.LEFT, padx=6)
        self.btn_load_pending = tk.Button(
            self.frame_pending,
            text="🔄 Chuyển phần còn thiếu sang Bảng 1 (để cắt lần 2)",
            font=("Segoe UI", 9, "bold"),
            bg="#f59e0b",
            fg="#ffffff",
            activebackground="#d97706",
            activeforeground="#ffffff",
            relief=tk.RAISED,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.load_remaining_to_demands
        )
        self.btn_load_pending.pack(side=tk.LEFT, padx=6)
        
        # Treeview Kết Quả
        self.res_tree_container = ttk.Frame(res_frame)
        self.res_tree_container.pack(fill=tk.BOTH, expand=True, pady=4)
        
        self.tree_res = ttk.Treeview(self.res_tree_container, show="headings", height=8)
        res_scroll_y = ttk.Scrollbar(self.res_tree_container, orient=tk.VERTICAL, command=self.tree_res.yview)
        res_scroll_x = ttk.Scrollbar(self.res_tree_container, orient=tk.HORIZONTAL, command=self.tree_res.xview)
        self.tree_res.configure(yscrollcommand=res_scroll_y.set, xscrollcommand=res_scroll_x.set)
        
        res_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        res_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_res.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._reset_res_headers()
        
        # Cấu hình màu xen kẽ (Zebra striping) và màu nổi bật (Tăng độ tương phản rõ rệt như Excel)
        for tree in (self.tree_demands, self.tree_inventory, self.tree_res):
            tree.tag_configure("even", background="#e2e8f0")
            tree.tag_configure("odd", background="#ffffff")
            tree.tag_configure("remnant", background="#bbf7d0", foreground="#14532d")
        self.tree_res.tag_configure(
            "summary",
            background="#dbeafe",
            foreground="#1e3a8a",
            font=("Segoe UI", 9, "bold")
        )

    def _apply_zebra(self, tree: ttk.Treeview):
        """Tự động phân màu xen kẽ các hàng để nhìn rõ từng dòng như Excel"""
        for idx, item in enumerate(tree.get_children()):
            current_tags = list(tree.item(item, "tags"))
            if "remnant" in current_tags:
                continue
            tag = "even" if idx % 2 == 0 else "odd"
            tree.item(item, tags=(tag,))

    # --- QUẢN LÝ LƯU TRỮ PHIÊN LÀM VIỆC (SESSION PERSISTENCE) ---
    def _save_current_session(self):
        """Tự động lưu trạng thái dữ liệu các bảng và thông số vào session_state.json"""
        demands = []
        for child in self.tree_demands.get_children():
            vals = self.tree_demands.item(child)["values"]
            raw_len = int(str(vals[0]).replace(".", "").replace(",", ""))
            qty = int(vals[1])
            demands.append({"length": raw_len, "qty": qty})

        inventory = []
        for child in self.tree_inventory.get_children():
            vals = self.tree_inventory.item(child)["values"]
            raw_len = int(str(vals[0]).replace(".", "").replace(",", ""))
            qty = int(vals[1])
            inventory.append({"length": raw_len, "qty": qty})

        state = {
            "standard_stock_length": self.entry_std_len.get().strip(),
            "kerf": self.entry_kerf.get().strip(),
            "demands": demands,
            "inventory": inventory
        }
        base_dir = get_base_dir()
        file_path = os.path.join(base_dir, "session_state.json")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_last_session(self):
        """Khôi phục dữ liệu phiên làm việc gần nhất nếu có"""
        base_dir = get_base_dir()
        file_path = os.path.join(base_dir, "session_state.json")
        if not os.path.exists(file_path):
            return
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                state = json.load(f)

            std_len = state.get("standard_stock_length", "")
            self.entry_std_len.delete(0, tk.END)
            self.entry_std_len.insert(0, std_len)

            kerf = state.get("kerf", "0")
            self.entry_kerf.delete(0, tk.END)
            self.entry_kerf.insert(0, kerf)

            for item in self.tree_demands.get_children():
                self.tree_demands.delete(item)
            for d in state.get("demands", []):
                self.tree_demands.insert("", tk.END, values=(format_number(d["length"]), d["qty"]))
            self._apply_zebra(self.tree_demands)

            for item in self.tree_inventory.get_children():
                self.tree_inventory.delete(item)
            for inv in state.get("inventory", []):
                self.tree_inventory.insert("", tk.END, values=(format_number(inv["length"]), inv["qty"]))
            self._apply_zebra(self.tree_inventory)

            if state.get("demands") or state.get("inventory"):
                self.lbl_status.config(text="Đã tự động tải lại dữ liệu phiên làm việc gần nhất.")
        except Exception:
            pass

    def on_exit(self):
        """Lưu lại phiên làm việc trước khi đóng cửa sổ"""
        try:
            self._save_current_session()
        except Exception:
            pass
        self.root.destroy()

    def load_remaining_to_demands(self):
        """Chuyển phần còn thiếu sang Bảng 1 để cắt tiếp lần 2 bằng cây chuẩn mua mới"""
        if not self.current_result:
            return
        rem = self.current_result.get("remaining_demands", {})
        missing = {k: v for k, v in rem.items() if v > 0}
        if not missing:
            messagebox.showinfo("Thông báo", "Tất cả các chi tiết đã được cắt đủ trong kho phôi, không còn chi tiết nào thiếu!")
            return

        # Nạp các chi tiết còn thiếu vào Bảng 1
        for item in self.tree_demands.get_children():
            self.tree_demands.delete(item)
        for it_len, qty in sorted(missing.items(), reverse=True):
            self.tree_demands.insert("", tk.END, values=(format_number(it_len), qty))

        # Làm rỗng Bảng 2 phôi tồn vì đã xả hết ở lần 1
        for item in self.tree_inventory.get_children():
            self.tree_inventory.delete(item)

        self._apply_zebra(self.tree_demands)
        self._apply_zebra(self.tree_inventory)

        self.entry_dem_len.delete(0, tk.END)
        self.entry_dem_qty.delete(0, tk.END)
        self.btn_update_dem.config(state=tk.DISABLED)
        self.entry_inv_len.delete(0, tk.END)
        self.entry_inv_qty.delete(0, tk.END)
        self.btn_update_inv.config(state=tk.DISABLED)

        # Ẩn khung thông báo còn thiếu
        self.frame_pending.pack_forget()

        # Đặt con trỏ vào ô nhập chiều dài cây mua mới để người dùng gõ
        self.entry_std_len.focus_set()
        self.entry_std_len.select_range(0, tk.END)

        self._save_current_session()
        self.lbl_status.config(text="Đã nạp danh sách thiếu vào Bảng 1. Nhập chiều dài cây mua mới (VD: 6000 hoặc 12000) rồi bấm [F5] để cắt lần 2.")
        messagebox.showinfo(
            "Cắt lần 2 (Mua mới)",
            "Đã chuyển các quy cách còn thiếu vào Bảng 1 và làm trống Bảng phôi tồn kho!\n\n"
            "Bây giờ bạn hãy nhập chiều dài cây chuẩn cần mua mới (ví dụ: 6000 hoặc 12000 mm)\n"
            "sau đó bấm [BẮT ĐẦU TÍNH TOÁN TỐI ƯU HÓA (F5)] để giải tiếp lần 2."
        )

    # --- CÁC HÀM XỬ LÝ PHÍM TẮT & ĐIỀU HƯỚNG NHẬP LIỆU BẢNG ---
    def _on_dem_len_enter(self):
        """Ấn Enter ở ô Dài Bảng 1 -> Tự nhảy sang ô Số Lượng Bảng 1"""
        self.entry_dem_qty.focus_set()
        self.entry_dem_qty.select_range(0, tk.END)
        return "break"

    def _on_dem_qty_enter(self):
        """Ấn Enter ở ô Số Lượng Bảng 1 -> Nếu đang chọn dòng thì cập nhật, nếu không thì thêm mới"""
        if self.tree_demands.selection():
            self.update_demand()
        else:
            self.add_demand()
        return "break"

    def _on_inv_len_enter(self):
        """Ấn Enter ở ô Dài Bảng 2 -> Tự nhảy sang ô Số Lượng Bảng 2"""
        self.entry_inv_qty.focus_set()
        self.entry_inv_qty.select_range(0, tk.END)
        return "break"

    def _on_inv_qty_enter(self):
        """Ấn Enter ở ô Số Lượng Bảng 2 -> Nếu đang chọn dòng thì cập nhật, nếu không thì thêm mới"""
        if self.tree_inventory.selection():
            self.update_inventory()
        else:
            self.add_inventory()
        return "break"

    def _on_demand_selected(self, event=None):
        """Khi bấm chọn một dòng ở Bảng 1 -> Tự nạp dữ liệu lên ô nhập để chỉnh sửa"""
        selected = self.tree_demands.selection()
        if selected:
            vals = self.tree_demands.item(selected[0])["values"]
            raw_len = str(vals[0]).replace(".", "").replace(",", "")
            qty = str(vals[1])
            self.entry_dem_len.delete(0, tk.END)
            self.entry_dem_len.insert(0, raw_len)
            self.entry_dem_qty.delete(0, tk.END)
            self.entry_dem_qty.insert(0, qty)
            self.btn_update_dem.config(state=tk.NORMAL)
            self.entry_dem_qty.focus_set()
            self.entry_dem_qty.select_range(0, tk.END)
        else:
            self.btn_update_dem.config(state=tk.DISABLED)

    def _on_demand_double_click(self, event):
        """Nhấp đúp chuột vào dòng ở Bảng 1 -> Đưa con trỏ trực tiếp vào ô tương ứng"""
        item = self.tree_demands.identify_row(event.y)
        if not item:
            return
        col = self.tree_demands.identify_column(event.x)
        self.tree_demands.selection_set(item)
        self._on_demand_selected()
        if col == "#1":
            self.entry_dem_len.focus_set()
            self.entry_dem_len.select_range(0, tk.END)
        else:
            self.entry_dem_qty.focus_set()
            self.entry_dem_qty.select_range(0, tk.END)

    def _on_dem_tree_click(self, event):
        """Bấm chuột vào vùng trống Bảng 1 -> Bỏ chọn dòng và làm sạch ô nhập"""
        item = self.tree_demands.identify_row(event.y)
        if not item:
            self.root.after_idle(self._on_demand_escape)

    def _on_demand_escape(self, event=None):
        """Bấm Escape -> Bỏ chọn dòng Bảng 1 và reset ô nhập"""
        self.tree_demands.selection_remove(self.tree_demands.selection())
        self.entry_dem_len.delete(0, tk.END)
        self.entry_dem_qty.delete(0, tk.END)
        self.btn_update_dem.config(state=tk.DISABLED)
        self.entry_dem_len.focus_set()
        return "break"

    def _on_inventory_selected(self, event=None):
        """Khi bấm chọn một dòng ở Bảng 2 -> Tự nạp dữ liệu lên ô nhập để chỉnh sửa"""
        selected = self.tree_inventory.selection()
        if selected:
            vals = self.tree_inventory.item(selected[0])["values"]
            raw_len = str(vals[0]).replace(".", "").replace(",", "")
            qty = str(vals[1])
            self.entry_inv_len.delete(0, tk.END)
            self.entry_inv_len.insert(0, raw_len)
            self.entry_inv_qty.delete(0, tk.END)
            self.entry_inv_qty.insert(0, qty)
            self.btn_update_inv.config(state=tk.NORMAL)
            self.entry_inv_qty.focus_set()
            self.entry_inv_qty.select_range(0, tk.END)
        else:
            self.btn_update_inv.config(state=tk.DISABLED)

    def _on_inventory_double_click(self, event):
        """Nhấp đúp chuột vào dòng ở Bảng 2 -> Đưa con trỏ trực tiếp vào ô tương ứng"""
        item = self.tree_inventory.identify_row(event.y)
        if not item:
            return
        col = self.tree_inventory.identify_column(event.x)
        self.tree_inventory.selection_set(item)
        self._on_inventory_selected()
        if col == "#1":
            self.entry_inv_len.focus_set()
            self.entry_inv_len.select_range(0, tk.END)
        else:
            self.entry_inv_qty.focus_set()
            self.entry_inv_qty.select_range(0, tk.END)

    def _on_inv_tree_click(self, event):
        """Bấm chuột vào vùng trống Bảng 2 -> Bỏ chọn dòng và làm sạch ô nhập"""
        item = self.tree_inventory.identify_row(event.y)
        if not item:
            self.root.after_idle(self._on_inventory_escape)

    def _on_inventory_escape(self, event=None):
        """Bấm Escape -> Bỏ chọn dòng Bảng 2 và reset ô nhập"""
        self.tree_inventory.selection_remove(self.tree_inventory.selection())
        self.entry_inv_len.delete(0, tk.END)
        self.entry_inv_qty.delete(0, tk.END)
        self.btn_update_inv.config(state=tk.DISABLED)
        self.entry_inv_len.focus_set()
        return "break"

    # --- CÁC HÀM XỬ LÝ SỰ KIỆN ---
    def add_demand(self):
        val_l = self.entry_dem_len.get().strip().replace(".", "").replace(",", "")
        val_q = self.entry_dem_qty.get().strip().replace(".", "").replace(",", "")
        if not val_l:
            self.entry_dem_len.focus_set()
            return
        if not val_q:
            self.entry_dem_qty.focus_set()
            return
        try:
            length = int(val_l)
            qty = int(val_q)
            if length <= 0 or qty <= 0:
                raise ValueError
            self.tree_demands.insert("", tk.END, values=(format_number(length), qty))
            self._apply_zebra(self.tree_demands)
            self.tree_demands.selection_remove(self.tree_demands.selection())
            self.btn_update_dem.config(state=tk.DISABLED)
            self.entry_dem_len.delete(0, tk.END)
            self.entry_dem_qty.delete(0, tk.END)
            self.entry_dem_len.focus_set()
            self._save_current_session()
            self.lbl_status.config(text=f"Đã thêm vào Bảng 1: {format_number(length)} mm (SL: {qty})")
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng là số nguyên dương!")
            self.entry_dem_len.focus_set()

    def update_demand(self):
        selected = self.tree_demands.selection()
        if not selected:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một dòng trong Bảng 1 cần chỉnh sửa!")
            return
        val_l = self.entry_dem_len.get().strip().replace(".", "").replace(",", "")
        val_q = self.entry_dem_qty.get().strip().replace(".", "").replace(",", "")
        if not val_l:
            self.entry_dem_len.focus_set()
            return
        if not val_q:
            self.entry_dem_qty.focus_set()
            return
        try:
            length = int(val_l)
            qty = int(val_q)
            if length <= 0 or qty <= 0:
                raise ValueError
            self.tree_demands.item(selected[0], values=(format_number(length), qty))
            self._apply_zebra(self.tree_demands)
            self._save_current_session()
            self.lbl_status.config(text=f"Đã cập nhật Bảng 1: {format_number(length)} mm (SL: {qty})")
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng là số nguyên dương!")
            self.entry_dem_len.focus_set()

    def delete_demand(self):
        selected = self.tree_demands.selection()
        for item in selected:
            self.tree_demands.delete(item)
        self._apply_zebra(self.tree_demands)
        self.entry_dem_len.delete(0, tk.END)
        self.entry_dem_qty.delete(0, tk.END)
        self.btn_update_dem.config(state=tk.DISABLED)
        self._save_current_session()

    def add_inventory(self):
        val_l = self.entry_inv_len.get().strip().replace(".", "").replace(",", "")
        val_q = self.entry_inv_qty.get().strip().replace(".", "").replace(",", "")
        if not val_l:
            self.entry_inv_len.focus_set()
            return
        if not val_q:
            self.entry_inv_qty.focus_set()
            return
        try:
            length = int(val_l)
            qty = int(val_q)
            if length <= 0 or qty <= 0:
                raise ValueError
            self.tree_inventory.insert("", tk.END, values=(format_number(length), qty))
            self._apply_zebra(self.tree_inventory)
            self.tree_inventory.selection_remove(self.tree_inventory.selection())
            self.btn_update_inv.config(state=tk.DISABLED)
            self.entry_inv_len.delete(0, tk.END)
            self.entry_inv_qty.delete(0, tk.END)
            self.entry_inv_len.focus_set()
            self._save_current_session()
            self.lbl_status.config(text=f"Đã thêm vào Bảng 2: {format_number(length)} mm (SL: {qty})")
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng phôi tồn là số nguyên dương!")
            self.entry_inv_len.focus_set()

    def update_inventory(self):
        selected = self.tree_inventory.selection()
        if not selected:
            messagebox.showinfo("Thông báo", "Vui lòng chọn một dòng trong Bảng 2 cần chỉnh sửa!")
            return
        val_l = self.entry_inv_len.get().strip().replace(".", "").replace(",", "")
        val_q = self.entry_inv_qty.get().strip().replace(".", "").replace(",", "")
        if not val_l:
            self.entry_inv_len.focus_set()
            return
        if not val_q:
            self.entry_inv_qty.focus_set()
            return
        try:
            length = int(val_l)
            qty = int(val_q)
            if length <= 0 or qty <= 0:
                raise ValueError
            self.tree_inventory.item(selected[0], values=(format_number(length), qty))
            self._apply_zebra(self.tree_inventory)
            self._save_current_session()
            self.lbl_status.config(text=f"Đã cập nhật Bảng 2: {format_number(length)} mm (SL: {qty})")
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng phôi tồn là số nguyên dương!")
            self.entry_inv_len.focus_set()

    def delete_inventory(self):
        selected = self.tree_inventory.selection()
        for item in selected:
            self.tree_inventory.delete(item)
        self._apply_zebra(self.tree_inventory)
        self.entry_inv_len.delete(0, tk.END)
        self.entry_inv_qty.delete(0, tk.END)
        self.btn_update_inv.config(state=tk.DISABLED)
        self._save_current_session()

    def _reset_res_headers(self):
        """Đặt lại tiêu đề mặc định cho Bảng 3 Kết quả"""
        cols = ["stock", "qty", "item_cut", "total_cut", "waste", "note"]
        self.tree_res.config(columns=cols)
        self.tree_res.heading("stock", text="Cây Nguyên (mm)")
        self.tree_res.heading("qty", text="SL Cây")
        self.tree_res.heading("item_cut", text="Đoạn Cần Cắt (mm)")
        self.tree_res.heading("total_cut", text="Tổng Dài Cắt (mm)")
        self.tree_res.heading("waste", text="Thừa (mm)")
        self.tree_res.heading("note", text="Phân Loại")
        self.tree_res.column("stock", anchor="center", width=120)
        self.tree_res.column("qty", anchor="center", width=80)
        self.tree_res.column("item_cut", anchor="center", width=150)
        self.tree_res.column("total_cut", anchor="center", width=130)
        self.tree_res.column("waste", anchor="center", width=100)
        self.tree_res.column("note", anchor="w", width=190)

    def clear_all(self, confirm: bool = True):
        """Xóa trắng bảng dữ liệu kèm hộp thoại xác nhận an toàn để chống bấm nhầm"""
        if confirm and (self.tree_demands.get_children() or self.tree_inventory.get_children()):
            ans = messagebox.askyesno(
                "Xác nhận xóa trắng",
                "Bạn có chắc chắn muốn xóa toàn bộ dữ liệu đang nhập trong các bảng không?\n\n"
                "(Thao tác này sẽ làm trống bảng dữ liệu hiện tại)"
            )
            if not ans:
                return

        for item in self.tree_demands.get_children():
            self.tree_demands.delete(item)
        for item in self.tree_inventory.get_children():
            self.tree_inventory.delete(item)
        for item in self.tree_res.get_children():
            self.tree_res.delete(item)
        self.entry_dem_len.delete(0, tk.END)
        self.entry_dem_qty.delete(0, tk.END)
        self.btn_update_dem.config(state=tk.DISABLED)
        self.entry_inv_len.delete(0, tk.END)
        self.entry_inv_qty.delete(0, tk.END)
        self.btn_update_inv.config(state=tk.DISABLED)
        self.frame_pending.pack_forget()
        self._reset_res_headers()
        self.lbl_kpi_total.config(text="Tổng cây phôi: --")
        self.lbl_kpi_buy.config(text="Cây mua mới: --")
        self.lbl_kpi_remnant.config(text="Đoạn thừa cây cuối (Decal): --")
        self.lbl_kpi_waste.config(text="Phế liệu vụn: --")
        self.btn_html.config(state=tk.DISABLED)
        self.btn_excel.config(state=tk.DISABLED)
        self.current_result = None
        self.lbl_status.config(text="Đã xóa trắng bảng dữ liệu.")
        self._save_current_session()

    def import_file(self):
        filepath = filedialog.askopenfilename(
            title="Chọn file Excel (.xlsx) hoặc file CSV dữ liệu",
            filetypes=[
                ("File Excel & CSV (*.xlsx, *.csv)", "*.xlsx;*.xls;*.csv"),
                ("File Microsoft Excel (*.xlsx)", "*.xlsx"),
                ("File CSV (*.csv)", "*.csv"),
                ("Tất cả", "*.*")
            ]
        )
        if not filepath:
            return
        try:
            std_L, inv, dem = read_file_data(filepath)
            self.clear_all(confirm=False)
            if std_L is not None and std_L > 0:
                self.entry_std_len.delete(0, tk.END)
                self.entry_std_len.insert(0, str(std_L))
            
            for it_len, qty in dem.items():
                self.tree_demands.insert("", tk.END, values=(format_number(it_len), qty))
                
            for item in inv:
                self.tree_inventory.insert("", tk.END, values=(format_number(item["length"]), item["qty"]))
                
            self._apply_zebra(self.tree_demands)
            self._apply_zebra(self.tree_inventory)
            self.frame_pending.pack_forget()
            self.lbl_status.config(text=f"Đã nạp dữ liệu từ: {os.path.basename(filepath)}")
            self._save_current_session()
            messagebox.showinfo(
                "Thành công",
                f"Đã nạp thành công từ file {os.path.basename(filepath)}:\n"
                f"- {len(dem)} loại chi tiết cần cắt ({sum(dem.values())} đoạn)\n"
                f"- {len(inv)} loại phôi tồn ({sum(i['qty'] for i in inv)} cây)!"
            )
        except Exception as e:
            messagebox.showerror("Lỗi đọc file", f"Không thể đọc file:\n{e}")

    def export_csv(self):
        filepath = filedialog.asksaveasfilename(
            title="Lưu file CSV",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("Tất cả", "*.*")]
        )
        if not filepath:
            return
        try:
            std_L = self.entry_std_len.get().strip() or ""
            lines = [
                "# BANG DU LIEU CAT THEP 1D",
                "LOAI,CHIEU_DAI,SO_LUONG",
                f"CAY_CHUAN,{std_L},"
            ]
            for child in self.tree_demands.get_children():
                vals = self.tree_demands.item(child)["values"]
                raw_len = str(vals[0]).replace(".", "").replace(",", "")
                lines.append(f"CAN_CAT,{raw_len},{vals[1]}")
                
            for child in self.tree_inventory.get_children():
                vals = self.tree_inventory.item(child)["values"]
                raw_len = str(vals[0]).replace(".", "").replace(",", "")
                lines.append(f"PHOI_TON,{raw_len},{vals[1]}")
                
            with open(filepath, "w", encoding="utf-8-sig") as f:
                f.write("\n".join(lines))
            messagebox.showinfo("Thành công", f"Đã lưu dữ liệu ra file:\n{filepath}")
        except Exception as e:
            messagebox.showerror("Lỗi lưu file", f"Không thể lưu file CSV:\n{e}")

    def solve_optimization(self):
        # Thu thập dữ liệu
        demands = {}
        for child in self.tree_demands.get_children():
            vals = self.tree_demands.item(child)["values"]
            raw_len = int(str(vals[0]).replace(".", "").replace(",", ""))
            qty = int(vals[1])
            demands[raw_len] = demands.get(raw_len, 0) + qty
            
        if not demands:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập ít nhất 1 quy cách cần cắt!")
            return
            
        inventory = []
        for child in self.tree_inventory.get_children():
            vals = self.tree_inventory.item(child)["values"]
            raw_len = int(str(vals[0]).replace(".", "").replace(",", ""))
            qty = int(vals[1])
            inventory.append({"length": raw_len, "qty": qty})

        raw_std = self.entry_std_len.get().strip().replace(".", "").replace(",", "")
        if not raw_std or raw_std == "0":
            std_L = 0
        else:
            try:
                std_L = int(raw_std)
                if std_L < 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Lỗi", "Chiều dài cây chuẩn mua mới phải là số nguyên dương hoặc để trống (nếu chỉ xả tồn kho)!")
                return
            
        if std_L == 0 and not inventory:
            messagebox.showwarning(
                "Cảnh báo",
                "Bạn đang để trống chiều dài cây mua mới, nhưng bảng Phôi tồn kho cũng không có cây nào!\n\n"
                "Vui lòng nhập chiều dài cây chuẩn mua mới (ví dụ 6000 hoặc 12000) HOẶC thêm phôi tồn kho."
            )
            return

        try:
            kerf = int(self.entry_kerf.get().strip() or "0")
        except ValueError:
            kerf = 0

        self._save_current_session()

        # Cập nhật ngay lập tức tiêu đề cột Bảng 3 theo đúng các quy cách hiện có trong Bảng 1
        current_items = sorted(demands.keys(), reverse=True)
        cols = ["stock", "qty"] + [f"it_{it}" for it in current_items] + ["total_cut", "waste", "note"]
        self.tree_res.config(columns=cols)
        self.tree_res.heading("stock", text="Cây Nguyên (mm)")
        self.tree_res.heading("qty", text="SL Cây")
        self.tree_res.column("stock", anchor="center", width=120)
        self.tree_res.column("qty", anchor="center", width=80)
        for it in current_items:
            col_id = f"it_{it}"
            self.tree_res.heading(col_id, text=f"Cắt {format_number(it)}")
            self.tree_res.column(col_id, anchor="center", width=95)
        self.tree_res.heading("total_cut", text="Tổng Dài Cắt (mm)")
        self.tree_res.heading("waste", text="Thừa (mm)")
        self.tree_res.heading("note", text="Phân Loại")
        self.tree_res.column("total_cut", anchor="center", width=130)
        self.tree_res.column("waste", anchor="center", width=100)
        self.tree_res.column("note", anchor="w", width=190)

        # Xóa các dòng kết quả cũ
        for item in self.tree_res.get_children():
            self.tree_res.delete(item)
        self.frame_pending.pack_forget()

        self.btn_solve.config(state=tk.DISABLED, text="⏳ ĐANG TÍNH TOÁN...")
        if std_L == 0:
            self.lbl_status.config(text="Đang tối ưu ghép triệt để phôi tồn kho (Giai đoạn 1)...")
        else:
            self.lbl_status.config(text="Google OR-Tools CP-SAT đang giải bài toán tối ưu toàn cục...")
        
        def run_thread():
            try:
                opt = CuttingStockOptimizer(
                    demands=demands,
                    standard_stock_length=std_L,
                    inventory_stocks=inventory,
                    kerf=kerf
                )
                res = opt.solve()
                self.root.after(0, lambda: self._on_solve_complete(res))
            except Exception as e:
                self.root.after(0, lambda: self._on_solve_error(str(e)))
                
        threading.Thread(target=run_thread, daemon=True).start()

    def _on_solve_complete(self, result: dict):
        self.btn_solve.config(state=tk.NORMAL, text="⚡ BẮT ĐẦU TÍNH TOÁN TỐI ƯU HÓA (F5)")
        if not result.get("success", False):
            messagebox.showerror("Không tìm thấy nghiệm", result.get("message", "Lỗi giải toán!"))
            return
            
        self.current_result = result
        self.btn_html.config(state=tk.NORMAL)
        self.btn_excel.config(state=tk.NORMAL)

        is_inv_only = result.get("is_inventory_only", False)
        if is_inv_only:
            self.lbl_status.config(text="Đã hoàn thành tối ưu ghép hết phôi tồn kho (Giai đoạn 1)!")
            self.lbl_kpi_total.config(text=f"Phôi tồn đã dùng: {result['total_bars_used']} cây")
            self.lbl_kpi_buy.config(text="Cây mua mới: 0 cây (Chỉ xả kho)")
            self.lbl_kpi_remnant.config(text=f"Đoạn thừa tận dụng: {format_number(result['max_remnant_length'])} mm")
            scrap_w = result.get('total_scrap_waste', result['total_waste'])
            self.lbl_kpi_waste.config(text=f"Phế liệu vụn: {format_number(scrap_w)} mm")

            # Xử lý phần còn thiếu
            rem = result.get("remaining_demands", {})
            missing = {k: v for k, v in rem.items() if v > 0}
            if missing:
                missing_str = ", ".join(f"{format_number(k)}mm: {v} đoạn" for k, v in sorted(missing.items(), reverse=True))
                self.lbl_pending.config(
                    text=f"⚠️ Còn thiếu (để cắt lần 2): {missing_str} | Tiến độ hoàn thành: {result.get('completion_rate', 0):.1f}%"
                )
                self.frame_pending.pack(fill=tk.X, pady=4, before=self.res_tree_container)
            else:
                self.frame_pending.pack_forget()
                self.lbl_status.config(text="Tuyệt vời! Kho phôi lẻ đã cắt đủ 100% số lượng cần cắt, không cần mua mới!")
        else:
            self.frame_pending.pack_forget()
            self.lbl_status.config(text="Đã tìm thấy phương án tối ưu toàn cục (Global Optimum)!")
            self.lbl_kpi_total.config(text=f"Tổng cây phôi: {result['total_bars_used']} cây")
            self.lbl_kpi_buy.config(text=f"Cây mua mới: {result['standard_bars_needed']} cây")
            self.lbl_kpi_remnant.config(text=f"Đoạn thừa cây cuối (Decal): {format_number(result['max_remnant_length'])} mm")
            scrap_w = result.get('total_scrap_waste', result['total_waste'])
            self.lbl_kpi_waste.config(text=f"Phế liệu vụn: {format_number(scrap_w)} mm")
        
        # Cập nhật Treeview Kết quả
        items = result["items"]
        cols = ["stock", "qty"] + [f"it_{it}" for it in items] + ["total_cut", "waste", "note"]
        self.tree_res.config(columns=cols)
        
        self.tree_res.heading("stock", text="Cây Nguyên (mm)")
        self.tree_res.heading("qty", text="SL Cây")
        self.tree_res.column("stock", anchor="center", width=120)
        self.tree_res.column("qty", anchor="center", width=80)
        
        for it in items:
            col_id = f"it_{it}"
            self.tree_res.heading(col_id, text=f"Cắt {format_number(it)}")
            self.tree_res.column(col_id, anchor="center", width=95)
            
        self.tree_res.heading("total_cut", text="Tổng Dài Cắt (mm)")
        self.tree_res.heading("waste", text="Thừa (mm)")
        self.tree_res.heading("note", text="Phân Loại")
        self.tree_res.column("total_cut", anchor="center", width=130)
        self.tree_res.column("waste", anchor="center", width=100)
        self.tree_res.column("note", anchor="w", width=190)
        
        for item in self.tree_res.get_children():
            self.tree_res.delete(item)
            
        total_qty = 0
        total_cut_each = {it: 0 for it in items}
        total_cut_len = 0
        total_waste = 0

        for idx, p in enumerate(result["patterns"]):
            total_qty += p.qty
            total_cut_len += p.total_cut_length * p.qty
            total_waste += p.waste * p.qty

            vals = [format_number(p.stock_length), p.qty]
            for it in items:
                c = p.item_counts.get(it, 0)
                total_cut_each[it] += c * p.qty
                vals.append(c if c > 0 else "")
            vals.append(format_number(p.total_cut_length))
            vals.append(format_number(p.waste))
            
            tag = "even" if idx % 2 == 0 else "odd"
            if p.is_remnant_bar:
                note = f"★ CÂY CUỐI (Decal {format_number(p.waste)}mm)"
                tag = "remnant"
            elif p.waste == 0 and len(p.item_counts) == 1 and list(p.item_counts.keys())[0] == p.stock_length:
                note = "Phôi tồn (Khớp 1-1 nguyên cây)"
            elif p.is_purchased:
                note = "Mua mới"
            else:
                note = "Phôi tồn"
            vals.append(note)
            
            self.tree_res.insert("", tk.END, values=vals, tags=(tag,))

        # Hàng TỔNG CỘNG các cây đã cắt được ở cuối Bảng Kết Quả
        if result["patterns"]:
            summary_vals = ["TỔNG CỘNG", format_number(total_qty)]
            for it in items:
                summary_vals.append(format_number(total_cut_each[it]))
            summary_vals.append(format_number(total_cut_len))
            summary_vals.append(format_number(total_waste))
            comp_rate = result.get("completion_rate", 100.0)
            summary_note = "Đủ 100% nhu cầu" if comp_rate >= 99.99 else f"Đã cắt {comp_rate:.1f}% nhu cầu"
            summary_vals.append(summary_note)
            self.tree_res.insert("", tk.END, values=summary_vals, tags=("summary",))
            
        # Tự động xuất file HTML báo cáo
        base_dir = get_base_dir()
        report_file = os.path.join(base_dir, "report_gui_result.html")
        generate_html_report(result, "Kết Quả Tính Toán Từ Giao Diện Windows", report_file)
        self.current_report_file = report_file

    def _on_solve_error(self, err_msg: str):
        self.btn_solve.config(state=tk.NORMAL, text="⚡ BẮT ĐẦU TÍNH TOÁN TỐI ƯU HÓA (F5)")
        self.lbl_status.config(text="Lỗi trong quá trình giải toán!")
        messagebox.showerror("Lỗi", f"Có lỗi xảy ra khi tính toán:\n{err_msg}")

    def open_html_report(self):
        if hasattr(self, "current_report_file") and os.path.exists(self.current_report_file):
            webbrowser.open(self.current_report_file)
        else:
            messagebox.showinfo("Thông báo", "Vui lòng bấm 'Tính toán tối ưu hóa' trước khi xem báo cáo!")

    def export_excel(self):
        if not self.current_result:
            messagebox.showinfo("Thông báo", "Vui lòng bấm 'Tính toán tối ưu hóa' trước khi xuất Excel!")
            return

        filepath = filedialog.asksaveasfilename(
            title="Lưu Bảng Cắt Ra File Excel",
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx"), ("Tất cả", "*.*")],
            initialfile="So_Do_Cat_Thep.xlsx"
        )
        if not filepath:
            return

        try:
            export_to_excel(self.current_result, filepath)
            ans = messagebox.askyesno(
                "Xuất Excel Thành Công",
                f"Đã lưu thành công file Excel gồm 2 Sheet:\n"
                f"• Sheet 1: Bảng Tổ Hợp Cắt (Bảng số liệu chuẩn xưởng)\n"
                f"• Sheet 2: Sơ Đồ Cắt Trực Quan (Visual Cut Diagram)\n\n"
                f"File lưu tại:\n{filepath}\n\n"
                f"Bạn có muốn mở file Excel ngay bây giờ không?"
            )
            if ans:
                os.startfile(filepath)
        except Exception as e:
            messagebox.showerror("Lỗi xuất Excel", f"Không thể lưu file Excel:\n{e}")

    def show_help(self):
        msg = (
            "HƯỚNG DẪN SỬ DỤNG:\n\n"
            "1. Nhập danh sách các đoạn cần cắt tại Bảng 1 (Chiều dài & Số lượng).\n"
            "2. Nhập chiều dài cây chuẩn mua mới (mặc định 12.000 mm hoặc 6.000 mm).\n"
            "   • Nếu muốn ưu tiên xả sạch phôi tồn kho trước: Bạn có thể ĐỂ TRỐNG ô cây chuẩn mua mới!\n"
            "3. Nếu xưởng có các cây phôi lẻ cần tận dụng, nhập vào Bảng 2 (Phôi tồn kho).\n"
            "4. Bấm 'BẮT ĐẦU TÍNH TOÁN TỐI ƯU HÓA' (hoặc nhấn phím F5).\n"
            "5. Kết quả bảng cắt sẽ hiển thị trên lưới Bảng 3:\n"
            "   • Nếu chỉ ghép tồn kho, phần còn thiếu sẽ hiển thị rõ cùng nút 1-click chuyển sang Bảng 1 để cắt tiếp đợt 2 bằng cây mua mới.\n"
            "6. Ứng dụng tự động lưu lại toàn bộ dữ liệu đang làm dở và khôi phục nguyên vẹn khi bạn mở lại!"
        )
        messagebox.showinfo("Hướng dẫn", msg)

    def show_about(self):
        messagebox.showinfo(
            "Giới thiệu",
            "Phần mềm Tối Ưu Hóa Cắt Thép 1D (Windows)\n"
            "Engine: Google OR-Tools CP-SAT Solver\n"
            "Tối ưu đa mục tiêu: Min cây mua mới -> Max đoạn thừa cây cuối -> Ưu tiên phế liệu gần 0."
        )


def ensure_single_instance():
    """Đảm bảo chỉ có duy nhất 1 phiên bản ứng dụng chạy trên Windows (Single Instance).
    Nếu người dùng bấm mở lần 2, tự động đưa cửa sổ đang chạy lên trước màn hình.
    """
    if os.name != "nt":
        return None

    import ctypes
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32

    mutex_name = "SteelCuttingOptimizer_SingleInstance_Mutex_v1"
    mutex = kernel32.CreateMutexW(None, False, mutex_name)
    last_error = kernel32.GetLastError()

    ERROR_ALREADY_EXISTS = 183
    if last_error == ERROR_ALREADY_EXISTS:
        # Tìm cửa sổ đã chạy trước đó
        window_title = "Tối Ưu Hóa Cắt Thép 1D - Steel Cutting Optimizer"
        hwnd = user32.FindWindowW(None, window_title)
        if hwnd:
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
        else:
            # Nếu chưa render kịp HWND, hiển thị popup nhắc nhở
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo(
                "Thông Báo",
                "Phần mềm 'Tối Ưu Hóa Cắt Thép 1D' đã đang chạy!\n\nVui lòng kiểm tra trên thanh Taskbar phía dưới màn hình."
            )
            root.destroy()
        sys.exit(0)
    return mutex


def main():
    _app_mutex = ensure_single_instance()
    root = tk.Tk()
    app = SteelCuttingGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
