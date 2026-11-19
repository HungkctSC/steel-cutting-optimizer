"""
Giao diện đồ họa Windows (Desktop GUI) cho Phần mềm Tối ưu hóa Cắt Thép 1D.
Sử dụng Tkinter / TTK bản địa, không phụ thuộc thư viện đồ họa nặng.
Hỗ trợ:
- Nhập liệu bảng Đoạn cần cắt & Bảng phôi tồn kho trực tiếp trên lưới.
- Nạp sẵn Bài 1 (12m), Bài 2 (Phôi tồn), đọc/ghi file CSV/Excel.
- Hiển thị KPI Cards và Bảng tổ hợp cắt chuẩn xưởng.
- Nút bấm xem Báo cáo đồ họa trực quan (SVG/HTML) trên trình duyệt.
"""

import os
import sys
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
        self.root.geometry("1100x760")
        self.root.minsize(950, 650)
        
        # Thiết lập style Clam để hiển thị đường kẻ bảng (grid lines & borders) chuẩn xác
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
        self._create_menu()
        self._create_widgets()
        # Mặc định để trắng toàn bộ bảng để người dùng tự nhập mới, không gây nhầm lẫn
        self.lbl_status.config(text="Sẵn sàng. Nhập quy cách cần cắt hoặc bấm 'Nạp dữ liệu mẫu' để thử nghiệm.")
        
    def _create_menu(self):
        menubar = tk.Menu(self.root)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Mở nạp file Excel (.xlsx) / CSV...", command=self.import_file)
        file_menu.add_command(label="Lưu dữ liệu ra file CSV...", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Xuất kết quả ra file Excel (.xlsx)...", command=self.export_excel)
        file_menu.add_separator()
        file_menu.add_command(label="Thoát", command=self.root.quit)
        menubar.add_cascade(label="Tệp tin", menu=file_menu) if hasattr(menubar, "add_cascade") else None
        
        preset_menu = tk.Menu(menubar, tearoff=0)
        preset_menu.add_command(label="Nạp bài toán Cây 12m (36 cây - 4 quy cách)", command=self._load_preset_case_12m_4spec)
        preset_menu.add_command(label="Nạp bảng dữ liệu mẫu xưởng (Cây 6m + Phôi tồn)", command=self._load_preset_sample)
        preset_menu.add_command(label="Nạp mẫu cây 12m bài toán gốc (6 quy cách)", command=self._load_preset_case1)
        menubar.add_cascade(label="Dữ liệu mẫu", menu=preset_menu)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Hướng dẫn sử dụng", command=self.show_help)
        help_menu.add_command(label="Giới thiệu", command=self.show_about)
        menubar.add_cascade(label="Trợ giúp", menu=help_menu)
        
        self.root.config(menu=menubar)

    def _create_widgets(self):
        # Top toolbar
        toolbar = ttk.Frame(self.root, padding="6")
        toolbar.pack(fill=tk.X)
        
        ttk.Button(toolbar, text="📋 Mẫu Cây 12m (36 cây)", command=self._load_preset_case_12m_4spec).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="📋 Mẫu Phôi tồn xưởng (6m)", command=self._load_preset_sample).pack(side=tk.LEFT, padx=4)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        ttk.Button(toolbar, text="📂 Mở file Excel / CSV", command=self.import_file).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="💾 Lưu file CSV", command=self.export_csv).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="🗑️ Xóa trắng bảng", command=self.clear_all).pack(side=tk.LEFT, padx=4)
        
        # Main split container
        main_paned = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        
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
        
        ttk.Button(dem_input_row, text="➕ Thêm", command=self.add_demand).pack(side=tk.LEFT, padx=4)
        ttk.Button(dem_input_row, text="❌ Xóa dòng", command=self.delete_demand, takefocus=False).pack(side=tk.LEFT, padx=2)
        
        # Treeview demands
        dem_tree_frame = ttk.Frame(demands_box)
        dem_tree_frame.pack(fill=tk.BOTH, expand=True, pady=4)
        self.tree_demands = ttk.Treeview(dem_tree_frame, columns=("len", "qty"), show="headings", height=6)
        self.tree_demands.heading("len", text="Chiều Dài (mm)")
        self.tree_demands.heading("qty", text="Số Lượng (đoạn)")
        self.tree_demands.column("len", anchor="center", width=140)
        self.tree_demands.column("qty", anchor="center", width=120)
        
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
        
        ttk.Button(inv_input_row, text="➕ Thêm", command=self.add_inventory).pack(side=tk.LEFT, padx=4)
        ttk.Button(inv_input_row, text="❌ Xóa dòng", command=self.delete_inventory, takefocus=False).pack(side=tk.LEFT, padx=2)
        
        # Treeview inventory
        inv_tree_frame = ttk.Frame(stock_box)
        inv_tree_frame.pack(fill=tk.BOTH, expand=True, pady=4)
        self.tree_inventory = ttk.Treeview(inv_tree_frame, columns=("len", "qty"), show="headings", height=5)
        self.tree_inventory.heading("len", text="Chiều Dài Phôi Tồn (mm)")
        self.tree_inventory.heading("qty", text="Số Cây Tồn")
        self.tree_inventory.column("len", anchor="center", width=140)
        self.tree_inventory.column("qty", anchor="center", width=120)
        
        inv_scroll = ttk.Scrollbar(inv_tree_frame, orient=tk.VERTICAL, command=self.tree_inventory.yview)
        self.tree_inventory.configure(yscrollcommand=inv_scroll.set)
        self.tree_inventory.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        inv_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # NÚT BẤM TÍNH TOÁN
        action_bar = ttk.Frame(self.root, padding="4")
        action_bar.pack(fill=tk.X, padx=8)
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
        
        # Treeview Kết Quả
        res_tree_container = ttk.Frame(res_frame)
        res_tree_container.pack(fill=tk.BOTH, expand=True, pady=4)
        
        self.tree_res = ttk.Treeview(res_tree_container, show="headings", height=8)
        res_scroll_y = ttk.Scrollbar(res_tree_container, orient=tk.VERTICAL, command=self.tree_res.yview)
        res_scroll_x = ttk.Scrollbar(res_tree_container, orient=tk.HORIZONTAL, command=self.tree_res.xview)
        self.tree_res.configure(yscrollcommand=res_scroll_y.set, xscrollcommand=res_scroll_x.set)
        
        self.tree_res.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        res_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        res_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)

        self._reset_res_headers()
        
        # Cấu hình màu xen kẽ (Zebra striping) và màu nổi bật (Tăng độ tương phản rõ rệt như Excel)
        for tree in (self.tree_demands, self.tree_inventory, self.tree_res):
            tree.tag_configure("even", background="#e2e8f0")
            tree.tag_configure("odd", background="#ffffff")
            tree.tag_configure("remnant", background="#bbf7d0", foreground="#14532d")

    def _apply_zebra(self, tree: ttk.Treeview):
        """Tự động phân màu xen kẽ các hàng để nhìn rõ từng dòng như Excel"""
        for idx, item in enumerate(tree.get_children()):
            current_tags = list(tree.item(item, "tags"))
            if "remnant" in current_tags:
                continue
            tag = "even" if idx % 2 == 0 else "odd"
            tree.item(item, tags=(tag,))

    # --- CÁC HÀM XỬ LÝ PHÍM TẮT & ĐIỀU HƯỚNG NHẬP LIỆU BẢNG ---
    def _on_dem_len_enter(self):
        """Ấn Enter ở ô Dài Bảng 1 -> Tự nhảy sang ô Số Lượng Bảng 1"""
        self.entry_dem_qty.focus_set()
        self.entry_dem_qty.select_range(0, tk.END)
        return "break"

    def _on_dem_qty_enter(self):
        """Ấn Enter ở ô Số Lượng Bảng 1 -> Tự thêm dòng và nhảy về ô Dài Bảng 1"""
        self.add_demand()
        return "break"

    def _on_inv_len_enter(self):
        """Ấn Enter ở ô Dài Bảng 2 -> Tự nhảy sang ô Số Lượng Bảng 2"""
        self.entry_inv_qty.focus_set()
        self.entry_inv_qty.select_range(0, tk.END)
        return "break"

    def _on_inv_qty_enter(self):
        """Ấn Enter ở ô Số Lượng Bảng 2 -> Tự thêm dòng và nhảy về ô Dài Bảng 2"""
        self.add_inventory()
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
            self.entry_dem_len.delete(0, tk.END)
            self.entry_dem_qty.delete(0, tk.END)
            self.entry_dem_len.focus_set()
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng là số nguyên dương!")
            self.entry_dem_len.focus_set()

    def delete_demand(self):
        selected = self.tree_demands.selection()
        for item in selected:
            self.tree_demands.delete(item)
        self._apply_zebra(self.tree_demands)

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
            self.entry_inv_len.delete(0, tk.END)
            self.entry_inv_qty.delete(0, tk.END)
            self.entry_inv_len.focus_set()
        except ValueError:
            messagebox.showwarning("Lỗi nhập", "Vui lòng nhập chiều dài và số lượng phôi tồn là số nguyên dương!")
            self.entry_inv_len.focus_set()

    def delete_inventory(self):
        selected = self.tree_inventory.selection()
        for item in selected:
            self.tree_inventory.delete(item)
        self._apply_zebra(self.tree_inventory)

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

    def clear_all(self):
        for item in self.tree_demands.get_children():
            self.tree_demands.delete(item)
        for item in self.tree_inventory.get_children():
            self.tree_inventory.delete(item)
        for item in self.tree_res.get_children():
            self.tree_res.delete(item)
        self._reset_res_headers()
        self.lbl_kpi_total.config(text="Tổng cây phôi: --")
        self.lbl_kpi_buy.config(text="Cây mua mới: --")
        self.lbl_kpi_remnant.config(text="Đoạn thừa cây cuối (Decal): --")
        self.lbl_kpi_waste.config(text="Phế liệu vụn: --")
        self.btn_html.config(state=tk.DISABLED)
        self.btn_excel.config(state=tk.DISABLED)
        self.current_result = None
        self.lbl_status.config(text="Đã xóa trắng bảng dữ liệu.")

    def _load_preset_case1(self):
        """Nạp Bài toán 1 (Cây 12m từ ảnh 1)"""
        self.clear_all()
        self.entry_std_len.delete(0, tk.END)
        self.entry_std_len.insert(0, "12000")
        self.entry_kerf.delete(0, tk.END)
        self.entry_kerf.insert(0, "0")
        
        data = [
            (5880, 14),
            (5910, 7),
            (5696, 4),
            (5548, 2),
            (280, 12),
            (501, 6)
        ]
        for l, q in data:
            self.tree_demands.insert("", tk.END, values=(format_number(l), q))
        self._apply_zebra(self.tree_demands)
        self.lbl_status.config(text="Đã nạp Bài toán 1: Cắt từ cây 12.000 mm (Ảnh 1).")

    def _load_preset_case_12m_4spec(self):
        """Nạp Bài toán Cây 12m (36 cây - 4 quy cách 2460, 2352, 492, 422)"""
        self.clear_all()
        self.entry_std_len.delete(0, tk.END)
        self.entry_std_len.insert(0, "12000")
        self.entry_kerf.delete(0, tk.END)
        self.entry_kerf.insert(0, "0")
        
        demands = [
            (2460, 30),
            (2352, 90),
            (492, 180),
            (422, 120)
        ]
        for l, q in demands:
            self.tree_demands.insert("", tk.END, values=(format_number(l), q))
            
        self._apply_zebra(self.tree_demands)
        self.lbl_status.config(text="Đã nạp Bài toán Cây 12m (36 cây - 4 quy cách).")

    def _load_preset_sample(self):
        """Nạp dữ liệu bảng cắt xưởng mẫu (Ảnh 2)"""
        self._load_preset_case2()
        self.lbl_status.config(text="Đã nạp bảng dữ liệu mẫu từ xưởng cơ khí.")

    def _load_preset_case2(self):
        """Nạp Bài toán 2 (Phôi tồn xưởng + mua cây 6m từ ảnh 2)"""
        self.clear_all()
        self.entry_std_len.delete(0, tk.END)
        self.entry_std_len.insert(0, "6000")
        self.entry_kerf.delete(0, tk.END)
        self.entry_kerf.insert(0, "0")
        
        demands = [
            (2460, 30),
            (2352, 90),
            (492, 180),
            (422, 120)
        ]
        for l, q in demands:
            self.tree_demands.insert("", tk.END, values=(format_number(l), q))
            
        inventory = [
            (6250, 10),
            (4940, 15),
            (5810, 11),
            (7090, 15),
            (2360, 1),
            (1520, 1)
        ]
        for l, q in inventory:
            self.tree_inventory.insert("", tk.END, values=(format_number(l), q))
            
        self._apply_zebra(self.tree_demands)
        self._apply_zebra(self.tree_inventory)
        self.lbl_status.config(text="Đã nạp Bài toán 2: Phôi tồn xưởng + Mua cây 6.000 mm (Ảnh 2).")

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
            self.clear_all()
            self.entry_std_len.delete(0, tk.END)
            self.entry_std_len.insert(0, str(std_L))
            
            for it_len, qty in dem.items():
                self.tree_demands.insert("", tk.END, values=(format_number(it_len), qty))
                
            for item in inv:
                self.tree_inventory.insert("", tk.END, values=(format_number(item["length"]), item["qty"]))
                
            self._apply_zebra(self.tree_demands)
            self._apply_zebra(self.tree_inventory)
            self.lbl_status.config(text=f"Đã nạp dữ liệu từ: {os.path.basename(filepath)}")
            messagebox.showinfo("Thành công", f"Đã nạp thành công từ file {os.path.basename(filepath)}:\n- {len(dem)} loại chi tiết cần cắt ({sum(dem.values())} đoạn)\n- {len(inv)} loại phôi tồn ({sum(i['qty'] for i in inv)} cây)!")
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
            std_L = self.entry_std_len.get().strip() or "12000"
            lines = [
                "# BANG DU LIEU CAT THEP 1D",
                "LOAI,CHIEU_DAI,SO_LUONG",
                f"CAY_CHUAN,{std_L},"
            ]
            for child in self.tree_demands.get_children():
                vals = self.tree_demands.item(child)["values"]
                raw_len = str(vals[0]).replace(".", "")
                lines.append(f"CAN_CAT,{raw_len},{vals[1]}")
                
            for child in self.tree_inventory.get_children():
                vals = self.tree_inventory.item(child)["values"]
                raw_len = str(vals[0]).replace(".", "")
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
            raw_len = int(str(vals[0]).replace(".", ""))
            qty = int(vals[1])
            demands[raw_len] = demands.get(raw_len, 0) + qty
            
        if not demands:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập ít nhất 1 quy cách cần cắt!")
            return
            
        try:
            std_L = int(self.entry_std_len.get().strip())
        except ValueError:
            messagebox.showwarning("Lỗi", "Chiều dài cây chuẩn phải là số nguyên dương!")
            return
            
        try:
            kerf = int(self.entry_kerf.get().strip() or "0")
        except ValueError:
            kerf = 0
            
        inventory = []
        for child in self.tree_inventory.get_children():
            vals = self.tree_inventory.item(child)["values"]
            raw_len = int(str(vals[0]).replace(".", ""))
            qty = int(vals[1])
            inventory.append({"length": raw_len, "qty": qty})
            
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

        self.btn_solve.config(state=tk.DISABLED, text="⏳ ĐANG TÍNH TOÁN...")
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
        self.lbl_status.config(text="Đã tìm thấy phương án tối ưu toàn cục (Global Optimum)!")
        
        # Cập nhật KPI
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
            
        for idx, p in enumerate(result["patterns"]):
            vals = [format_number(p.stock_length), p.qty]
            for it in items:
                c = p.item_counts.get(it, 0)
                vals.append(c if c > 0 else "")
            vals.append(format_number(p.total_cut_length))
            vals.append(format_number(p.waste))
            
            note = "Phôi tồn"
            tag = "even" if idx % 2 == 0 else "odd"
            if p.is_remnant_bar:
                note = f"★ CÂY CUỐI (Decal {format_number(p.waste)}mm)"
                tag = "remnant"
            elif p.is_purchased:
                note = "Mua mới"
            vals.append(note)
            
            self.tree_res.insert("", tk.END, values=vals, tags=(tag,))
            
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
            "1. Nhập danh sách các đoạn cần cắt (Chiều dài & Số lượng).\n"
            "2. Nhập chiều dài cây chuẩn mua mới (mặc định 12.000 mm hoặc 6.000 mm).\n"
            "3. Nếu xưởng có các cây phôi lẻ cần tận dụng, nhập vào bảng phôi tồn kho.\n"
            "4. Bấm 'Bắt đầu tính toán tối ưu hóa' (hoặc nhấn phím F5).\n"
            "5. Kết quả bảng cắt sẽ hiển thị trên lưới và có thể mở báo cáo đồ họa SVG."
        )
        messagebox.showinfo("Hướng dẫn", msg)

    def show_about(self):
        messagebox.showinfo(
            "Giới thiệu",
            "Phần mềm Tối Ưu Hóa Cắt Thép 1D (Windows)\n"
            "Engine: Google OR-Tools CP-SAT Solver\n"
            "Tối ưu đa mục tiêu: Min cây mua mới -> Max đoạn thừa cây cuối."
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
