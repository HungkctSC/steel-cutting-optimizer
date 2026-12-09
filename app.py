"""
Application CLI & Visual Report Generator for 1D Steel Cutting Optimization.
Matches industrial fabrication standards and user's typical shop-floor pattern tables.
Supports dynamic data input via CSV (Excel), interactive console wizard, or presets.
"""

import os
import sys
import io
import csv

# Đảm bảo mã hóa UTF-8 an toàn trên mọi phiên bản Windows Console / Codepage
if sys.stdout and hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "buffer"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from tabulate import tabulate
from optimizer import CuttingStockOptimizer, CutPattern


def get_base_dir() -> str:
    """Trả về thư mục chứa file app.py hoặc file .exe (thay vì thư mục Temp của PyInstaller)"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def format_number(val: int) -> str:
    """Format 12000 -> 12.000 (định dạng số kiểu Việt Nam như trong bảng mẫu)"""
    return f"{val:,}".replace(",", ".")


def print_ascii_table(result: dict, title: str):
    """In bảng tổng hợp tổ hợp cắt ra Terminal chuẩn y hệt mẫu ảnh 2"""
    print("\n" + "=" * 95)
    print(f"   {title.upper()}")
    print("=" * 95)
    
    items = result["items"]
    headers = ["Cây nguyên\nDài", "SL"] + [f"Đoạn cần cắt\n{format_number(it)}" for it in items] + ["Tổng dài\ncắt", "Thừa (mm)", "Ghi chú"]
    
    table_rows = []
    total_qty = 0
    total_cut_each = {it: 0 for it in items}
    total_cut_len = 0
    total_waste = 0
    
    for p in result["patterns"]:
        stock_str = format_number(p.stock_length)
        qty_str = str(p.qty)
        total_qty += p.qty
        
        row = [stock_str, qty_str]
        for it in items:
            c = p.item_counts.get(it, 0)
            row.append(str(c) if c > 0 else "")
            total_cut_each[it] += c * p.qty
            
        row.append(format_number(p.total_cut_length))
        row.append(format_number(p.waste))
        
        note = ""
        if p.is_remnant_bar:
            note = f"★ CÂY CUỐI (Decal {format_number(p.waste)}mm)"
        elif p.is_purchased:
            note = "Mua mới"
        else:
            note = "Phôi tồn"
        row.append(note)
        
        total_cut_len += p.total_cut_length * p.qty
        total_waste += p.waste * p.qty
        table_rows.append(row)
        
    # Hàng tổng kết dưới cùng y hệt ảnh 2
    summary_row = ["Tổng SL", str(total_qty)] + [str(total_cut_each[it]) for it in items] + [format_number(total_cut_len), format_number(total_waste), ""]
    table_rows.append(summary_row)
    
    print(tabulate(table_rows, headers=headers, tablefmt="fancy_grid", stralign="center", numalign="center", disable_numparse=True))
    
    print(f"\n[KẾT QUẢ TỐI ƯU TOÀN CỤC]:")
    print(f" - Tổng số cây phôi sử dụng: {result['total_bars_used']} cây")
    print(f" - Số cây chuẩn mua mới:     {result['standard_bars_needed']} cây")
    print(f" - Đoạn thừa lớn nhất (Decal thu hồi): {format_number(result['max_remnant_length'])} mm")
    scrap_val = result.get('total_scrap_waste', result['total_waste'])
    print(f" - Phế liệu vụn thực tế:              {format_number(scrap_val)} mm")
    print(f" - Tổng thép dư (Vụn + Decal cây cuối): {format_number(result['total_waste'])} mm")
    print("-" * 95)


def generate_html_report(result: dict, title: str, filename: str):
    """Xuất file báo cáo HTML trực quan có biểu đồ thanh thép cắt chi tiết (SVG)"""
    items = result["items"]
    
    logo_base64 = ""
    icon_path = os.path.join(get_base_dir(), "app_icon.png")
    if os.path.exists(icon_path):
        try:
            import base64
            with open(icon_path, "rb") as f:
                logo_base64 = base64.b64encode(f.read()).decode("utf-8")
        except Exception:
            pass
    
    colors = [
        "#2563eb", "#059669", "#d97706", "#7c3aed",
        "#db2777", "#0891b2", "#ea580c", "#4f46e5"
    ]
    color_map = {it: colors[i % len(colors)] for i, it in enumerate(items)}
    
    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: #f1f5f9;
            color: #1e293b;
            margin: 0;
            padding: 24px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: #ffffff;
            border-radius: 12px;
            box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1);
            padding: 32px;
        }}
        h1 {{
            color: #0f172a;
            margin-top: 0;
            font-size: 24px;
            border-bottom: 2px solid #e2e8f0;
            padding-bottom: 12px;
        }}
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 16px;
            margin: 24px 0;
        }}
        .kpi-card {{
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 16px;
            text-align: center;
        }}
        .kpi-card.highlight {{
            background: #ecfdf5;
            border-color: #a7f3d0;
        }}
        .kpi-val {{
            font-size: 28px;
            font-weight: 700;
            color: #1e40af;
            margin-top: 4px;
        }}
        .kpi-card.highlight .kpi-val {{
            color: #047857;
        }}
        .kpi-label {{
            font-size: 13px;
            color: #64748b;
            font-weight: 500;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 24px 0;
            font-size: 14px;
        }}
        th, td {{
            border: 1px solid #cbd5e1;
            padding: 10px 12px;
            text-align: center;
        }}
        th {{
            background-color: #e2e8f0;
            color: #1e293b;
            font-weight: 600;
        }}
        tr:nth-child(even) {{
            background-color: #e2e8f0;
        }}
        tr.summary-row {{
            background-color: #e2e8f0;
            font-weight: bold;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }}
        .badge-buy {{ background: #fee2e2; color: #991b1b; }}
        .badge-inv {{ background: #e0e7ff; color: #3730a3; }}
        .badge-decal {{ background: #dcfce7; color: #166534; }}
        
        .bars-container {{
            margin-top: 36px;
        }}
        .bar-row {{
            margin-bottom: 20px;
            background: #f8fafc;
            padding: 12px 16px;
            border-radius: 8px;
            border: 1px solid #e2e8f0;
        }}
        .bar-title {{
            font-weight: 600;
            font-size: 14px;
            margin-bottom: 8px;
            display: flex;
            justify-content: space-between;
        }}
        .bar-svg {{
            width: 100%;
            height: 36px;
            border-radius: 4px;
            overflow: hidden;
            display: flex;
            background: #e2e8f0;
        }}
        .bar-segment {{
            height: 100%;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #ffffff;
            font-size: 12px;
            font-weight: 600;
            border-right: 1px solid #ffffff;
            box-sizing: border-box;
            overflow: hidden;
            white-space: nowrap;
        }}
        .bar-waste {{
            background: #cbd5e1;
            color: #475569;
        }}
        .bar-remnant {{
            background: #86efac;
            color: #166534;
            font-weight: bold;
        }}
        .legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            margin: 16px 0;
            padding: 12px;
            background: #f8fafc;
            border-radius: 6px;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 13px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 3px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div style="display: flex; align-items: center; gap: 16px; margin-bottom: 24px;">
            {f'<img src="data:image/png;base64,{logo_base64}" style="width: 52px; height: 52px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);" />' if logo_base64 else ''}
            <h1 style="margin-bottom: 0;">BÁO CÁO TỐI ƯU CẮT THÉP 1D - {title.upper()}</h1>
        </div>
        
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">TỔNG SỐ CÂY PHÔI DÙNG</div>
                <div class="kpi-val">{result['total_bars_used']} <span style="font-size:16px;">cây</span></div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">CÂY CHUẨN CẦN MUA MỚI</div>
                <div class="kpi-val" style="color: #b91c1c;">{result['standard_bars_needed']} <span style="font-size:16px;">cây</span></div>
            </div>
            <div class="kpi-card highlight">
                <div class="kpi-label">ĐOẠN THỪA LỚN NHẤT (DECAL THU HỒI)</div>
                <div class="kpi-val">{format_number(result['max_remnant_length'])} <span style="font-size:16px;">mm</span></div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">TỔNG PHẾ LIỆU TOÀN BỘ</div>
                <div class="kpi-val" style="color: #475569;">{format_number(result['total_waste'])} <span style="font-size:16px;">mm</span></div>
            </div>
        </div>

        <div class="legend">
            <span style="font-weight:600; font-size:13px; margin-right:8px;">Quy cách chi tiết:</span>
    """
    for it in items:
        html += f"""
            <div class="legend-item">
                <div class="legend-color" style="background:{color_map[it]};"></div>
                <span>Dài {format_number(it)} mm (SL: {result['demands'][it]})</span>
            </div>
        """
    html += """
            <div class="legend-item">
                <div class="legend-color" style="background:#86efac; border: 1px solid #166534;"></div>
                <span>Đoạn thừa lớn (Decal tái sử dụng)</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background:#cbd5e1;"></div>
                <span>Phế liệu vụn</span>
            </div>
        </div>

        <h2>1. Bảng Tổ Hợp Cắt (Chuẩn Thi Công Tại Xưởng)</h2>
        <table>
            <thead>
                <tr>
                    <th colspan="2">Cây nguyên</th>
                    <th colspan="{}" style="background:#f1f5f9;">Đoạn cần cắt (mm)</th>
                    <th rowspan="2">Tổng dài cắt</th>
                    <th rowspan="2">Thừa</th>
                    <th rowspan="2">Phân loại</th>
                </tr>
                <tr>
                    <th>Dài (mm)</th>
                    <th>SL cây</th>
    """.format(len(items))

    for it in items:
        html += f"<th>{format_number(it)}</th>"

    html += """
                </tr>
            </thead>
            <tbody>
    """

    total_qty = 0
    total_cut_each = {it: 0 for it in items}
    total_cut_len = 0
    total_waste = 0

    for p in result["patterns"]:
        total_qty += p.qty
        total_cut_len += p.total_cut_length * p.qty
        total_waste += p.waste * p.qty

        badge_class = "badge-inv"
        badge_text = "Phôi tồn"
        if p.is_remnant_bar:
            badge_class = "badge-decal"
            badge_text = f"★ CÂY CUỐI (Decal {format_number(p.waste)}mm)"
        elif p.is_purchased:
            badge_class = "badge-buy"
            badge_text = "Mua mới"

        html += f"""
                <tr>
                    <td><strong>{format_number(p.stock_length)}</strong></td>
                    <td><strong>{p.qty}</strong></td>
        """
        for it in items:
            c = p.item_counts.get(it, 0)
            total_cut_each[it] += c * p.qty
            html += f"<td>{c if c > 0 else '-'}</td>"

        html += f"""
                    <td>{format_number(p.total_cut_length)}</td>
                    <td style="font-weight:600; color:{'#15803d' if p.is_remnant_bar else '#475569'};">{format_number(p.waste)}</td>
                    <td><span class="badge {badge_class}">{badge_text}</span></td>
                </tr>
        """

    html += f"""
                <tr class="summary-row">
                    <td>Tổng SL</td>
                    <td>{total_qty}</td>
    """
    for it in items:
        html += f"<td>{total_cut_each[it]}</td>"

    html += f"""
                    <td>{format_number(total_cut_len)}</td>
                    <td>{format_number(total_waste)}</td>
                    <td></td>
                </tr>
            </tbody>
        </table>

        <div class="bars-container">
            <h2>2. Sơ Đồ Cắt Chi Tiết Từng Mẫu (Visual Cut Diagram)</h2>
    """

    for idx, p in enumerate(result["patterns"], 1):
        stock_L = p.stock_length
        html += f"""
            <div class="bar-row">
                <div class="bar-title">
                    <span>Mẫu #{idx}: Cắt trên <strong>{p.qty}</strong> cây dài <strong>{format_number(stock_L)} mm</strong> ({'Mua mới' if p.is_purchased else 'Phôi tồn'})</span>
                    <span>Tổng cắt: {format_number(p.total_cut_length)} mm | Thừa: <strong style="color:{'#15803d' if p.is_remnant_bar else '#b91c1c'};">{format_number(p.waste)} mm</strong></span>
                </div>
                <div class="bar-svg">
        """
        for it in items:
            cnt = p.item_counts.get(it, 0)
            for _ in range(cnt):
                pct = (it / stock_L) * 100
                html += f'<div class="bar-segment" style="width: {pct:.2f}%; background: {color_map[it]};" title="{it}mm">{it}</div>'

        if p.waste > 0:
            pct_waste = (p.waste / stock_L) * 100
            cls = "bar-remnant" if p.is_remnant_bar else "bar-waste"
            title_text = f"Decal thu hồi: {p.waste}mm" if p.is_remnant_bar else f"Phế liệu: {p.waste}mm"
            html += f'<div class="bar-segment {cls}" style="width: {pct_waste:.2f}%;" title="{title_text}">+{p.waste}mm</div>'

        html += """
                </div>
            </div>
        """

    html += """
        </div>
    </div>
</body>
</html>
    """

    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n[XUẤT BÁO CÁO THÀNH CÔNG]: {filename}")


def create_pattern_bar_image(p, items, color_map, width=920, height=36):
    """Vẽ thanh cắt trực quan tỉ lệ milimet chuẩn xác thành hình ảnh PNG cho từng mẫu cắt"""
    import io
    from PIL import Image as PILImage, ImageDraw, ImageFont

    def hex_to_rgb(hex_str):
        hex_str = hex_str.lstrip('#')
        return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))

    stock_L = p.stock_length
    img = PILImage.new('RGB', (width, height), (241, 245, 249))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 13)
        font_sm = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 11)
    except Exception:
        font = ImageFont.load_default()
        font_sm = font

    cur_mm = 0
    # 1. Các đoạn chi tiết cần cắt
    for it in items:
        cnt = p.item_counts.get(it, 0)
        for _ in range(cnt):
            x0 = int(round((cur_mm / stock_L) * width))
            cur_mm += it
            x1 = int(round((cur_mm / stock_L) * width))
            if x1 > x0:
                rgb = hex_to_rgb(color_map.get(it, '#2563eb'))
                draw.rectangle([x0, 0, x1 - 1, height - 1], fill=rgb, outline=(255, 255, 255), width=1)
                seg_w = x1 - x0
                lbl = str(it)
                bbox = font.getbbox(lbl)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                if seg_w >= tw + 6:
                    draw.text((x0 + (seg_w - tw) // 2, (height - th) // 2 - 1), lbl, fill=(255, 255, 255), font=font)
                elif seg_w >= font_sm.getbbox(lbl)[2] + 2:
                    sm_tw = font_sm.getbbox(lbl)[2]
                    draw.text((x0 + (seg_w - sm_tw) // 2, (height - th) // 2), lbl, fill=(255, 255, 255), font=font_sm)

    # 2. Đoạn thừa (Decal thu hồi hoặc phế liệu vụn)
    if p.waste > 0:
        x0 = int(round((cur_mm / stock_L) * width))
        x1 = width
        if x1 > x0:
            seg_w = x1 - x0
            if p.is_remnant_bar:
                rgb = (134, 239, 172)  # #86efac
                text_col = (22, 101, 52)
                lbl = f"Decal {format_number(p.waste)}mm"
            else:
                rgb = (203, 213, 225)  # #cbd5e1
                text_col = (71, 85, 105)
                lbl = f"+{format_number(p.waste)}"
            draw.rectangle([x0, 0, x1 - 1, height - 1], fill=rgb, outline=(255, 255, 255), width=1)
            bbox = font_sm.getbbox(lbl)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            if seg_w >= tw + 4:
                draw.text((x0 + (seg_w - tw) // 2, (height - th) // 2), lbl, fill=text_col, font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf


def export_to_excel(result: dict, filepath: str):
    """Xuất file Excel (.xlsx) chuyên nghiệp gồm 2 Sheet:
    - Sheet 1: Bảng tổ hợp cắt (Table)
    - Sheet 2: Sơ đồ cắt chi tiết từng mẫu (Visual Cut Diagram)
    """
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.drawing.image import Image

    wb = openpyxl.Workbook()

    # ==============================================================
    # SHEET 1: BẢNG TỔ HỢP CẮT (DẠNG BẢNG SỐ LIỆU THI CÔNG)
    # ==============================================================
    ws_table = wb.active
    ws_table.title = "1. Bang_To_Hop_Cat"
    ws_table.views.sheetView[0].showGridLines = True

    items = result["items"]
    n_items = len(items)

    colors = [
        "#2563eb", "#059669", "#d97706", "#7c3aed",
        "#db2777", "#0891b2", "#ea580c", "#4f46e5"
    ]
    color_map = {it: colors[i % len(colors)] for i, it in enumerate(items)}

    # Styles
    font_title = Font(name="Segoe UI", size=14, bold=True, color="1E3A8A")
    font_kpi_val = Font(name="Segoe UI", size=10, bold=True, color="0F172A")
    font_header = Font(name="Segoe UI", size=10, bold=True, color="0F172A")
    font_data = Font(name="Segoe UI", size=10)
    font_bold = Font(name="Segoe UI", size=10, bold=True)
    font_remnant = Font(name="Segoe UI", size=10, bold=True, color="166534")

    fill_header = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    fill_header_items = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    fill_summary = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    fill_even = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    fill_remnant = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")

    thin_side = Side(border_style="thin", color="CBD5E1")
    double_side = Side(border_style="double", color="64748B")
    border_cell = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    border_summary = Border(left=thin_side, right=thin_side, top=thin_side, bottom=double_side)

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")

    total_cols = n_items + 5

    # 1. Dòng tiêu đề lớn
    ws_table.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_cols)
    cell_title = ws_table.cell(row=1, column=1, value="BẢNG TỔ HỢP CẮT THÉP TỐI ƯU (1D CUTTING STOCK)")
    cell_title.font = font_title
    cell_title.alignment = align_center

    # 2. Dòng tóm tắt KPI
    ws_table.merge_cells(start_row=2, start_column=1, end_row=2, end_column=total_cols)
    kpi_text = (
        f"Tổng phôi dùng: {result['total_bars_used']} cây  |  "
        f"Cây mua mới: {result['standard_bars_needed']} cây  |  "
        f"Đoạn thừa cây cuối (Decal): {format_number(result['max_remnant_length'])} mm  |  "
        f"Tổng phế liệu: {format_number(result['total_waste'])} mm"
    )
    cell_kpi = ws_table.cell(row=2, column=1, value=kpi_text)
    cell_kpi.font = font_kpi_val
    cell_kpi.alignment = align_center

    # 3. Tiêu đề bảng (Headers - Row 4 & 5)
    ws_table.merge_cells(start_row=4, start_column=1, end_row=4, end_column=2)
    c_orig = ws_table.cell(row=4, column=1, value="Cây nguyên")
    c_orig.font = font_header; c_orig.fill = fill_header; c_orig.alignment = align_center

    c_len = ws_table.cell(row=5, column=1, value="Dài (mm)")
    c_len.font = font_header; c_len.fill = fill_header; c_len.alignment = align_center
    c_qty = ws_table.cell(row=5, column=2, value="SL cây")
    c_qty.font = font_header; c_qty.fill = fill_header; c_qty.alignment = align_center

    ws_table.merge_cells(start_row=4, start_column=3, end_row=4, end_column=2 + n_items)
    c_cut = ws_table.cell(row=4, column=3, value="Đoạn cần cắt (mm)")
    c_cut.font = font_header; c_cut.fill = fill_header_items; c_cut.alignment = align_center

    for j, it in enumerate(items):
        col_idx = 3 + j
        cell_it = ws_table.cell(row=5, column=col_idx, value=int(it))
        cell_it.number_format = '#,##0'
        cell_it.font = font_header; cell_it.fill = fill_header_items; cell_it.alignment = align_center

    col_tot_cut = 3 + n_items
    col_waste = 4 + n_items
    col_note = 5 + n_items

    ws_table.merge_cells(start_row=4, start_column=col_tot_cut, end_row=5, end_column=col_tot_cut)
    c_tc = ws_table.cell(row=4, column=col_tot_cut, value="Tổng dài cắt (mm)")
    c_tc.font = font_header; c_tc.fill = fill_header; c_tc.alignment = align_center

    ws_table.merge_cells(start_row=4, start_column=col_waste, end_row=5, end_column=col_waste)
    c_w = ws_table.cell(row=4, column=col_waste, value="Thừa (mm)")
    c_w.font = font_header; c_w.fill = fill_header; c_w.alignment = align_center

    ws_table.merge_cells(start_row=4, start_column=col_note, end_row=5, end_column=col_note)
    c_n = ws_table.cell(row=4, column=col_note, value="Phân loại / Ghi chú")
    c_n.font = font_header; c_n.fill = fill_header; c_n.alignment = align_center

    for r in range(4, 6):
        for col in range(1, total_cols + 1):
            ws_table.cell(row=r, column=col).border = border_cell

    # 4. Các hàng dữ liệu (Data Rows)
    start_data_row = 6
    current_row = 6
    total_qty = 0
    total_cut_each = {it: 0 for it in items}
    total_cut_len = 0
    total_waste = 0

    for idx, p in enumerate(result["patterns"]):
        total_qty += p.qty
        total_cut_len += p.total_cut_length * p.qty
        total_waste += p.waste * p.qty

        row_fill = fill_remnant if p.is_remnant_bar else (fill_even if idx % 2 == 0 else fill_odd)
        row_font = font_remnant if p.is_remnant_bar else font_data

        c1 = ws_table.cell(row=current_row, column=1, value=int(p.stock_length))
        c1.number_format = '#,##0'
        c2 = ws_table.cell(row=current_row, column=2, value=int(p.qty))
        c2.number_format = '#,##0'
        c1.alignment = align_center; c1.font = font_bold; c1.fill = row_fill; c1.border = border_cell
        c2.alignment = align_center; c2.font = font_bold; c2.fill = row_fill; c2.border = border_cell

        for j, it in enumerate(items):
            col_idx = 3 + j
            cnt = p.item_counts.get(it, 0)
            total_cut_each[it] += cnt * p.qty
            cell_c = ws_table.cell(row=current_row, column=col_idx)
            if cnt > 0:
                cell_c.value = int(cnt)
                cell_c.number_format = '#,##0'
            else:
                cell_c.value = None
            cell_c.alignment = align_center; cell_c.font = row_font; cell_c.fill = row_fill; cell_c.border = border_cell

        c_len_val = ws_table.cell(row=current_row, column=col_tot_cut, value=int(p.total_cut_length))
        c_len_val.number_format = '#,##0'
        c_wst_val = ws_table.cell(row=current_row, column=col_waste, value=int(p.waste))
        c_wst_val.number_format = '#,##0'
        c_len_val.alignment = align_center; c_len_val.font = row_font; c_len_val.fill = row_fill; c_len_val.border = border_cell
        c_wst_val.alignment = align_center; c_wst_val.font = font_bold; c_wst_val.fill = row_fill; c_wst_val.border = border_cell

        note = "Phôi tồn"
        if p.is_remnant_bar:
            note = f"★ CÂY CUỐI (Decal {format_number(p.waste)}mm)"
        elif p.is_purchased:
            note = "Mua mới"

        c_nt = ws_table.cell(row=current_row, column=col_note, value=note)
        c_nt.alignment = align_left; c_nt.font = row_font; c_nt.fill = row_fill; c_nt.border = border_cell

        current_row += 1

    end_data_row = current_row - 1

    # 5. Hàng tổng kết (Summary Row)
    c_sum_lbl = ws_table.cell(row=current_row, column=1, value="Tổng SL")
    c_sum_lbl.font = font_bold; c_sum_lbl.fill = fill_summary; c_sum_lbl.alignment = align_center; c_sum_lbl.border = border_summary

    c_sum_qty = ws_table.cell(row=current_row, column=2)
    if end_data_row >= start_data_row:
        c_sum_qty.value = f"=SUM(B{start_data_row}:B{end_data_row})"
    else:
        c_sum_qty.value = 0
    c_sum_qty.number_format = '#,##0'
    c_sum_qty.font = font_bold; c_sum_qty.fill = fill_summary; c_sum_qty.alignment = align_center; c_sum_qty.border = border_summary

    for j, it in enumerate(items):
        col_idx = 3 + j
        col_letter = get_column_letter(col_idx)
        cell_sum = ws_table.cell(row=current_row, column=col_idx)
        if end_data_row >= start_data_row:
            cell_sum.value = f"=SUMPRODUCT($B${start_data_row}:$B${end_data_row}, {col_letter}{start_data_row}:{col_letter}{end_data_row})"
        else:
            cell_sum.value = 0
        cell_sum.number_format = '#,##0'
        cell_sum.font = font_bold; cell_sum.fill = fill_summary; cell_sum.alignment = align_center; cell_sum.border = border_summary

    col_tot_cut_letter = get_column_letter(col_tot_cut)
    col_waste_letter = get_column_letter(col_waste)

    c_sum_len = ws_table.cell(row=current_row, column=col_tot_cut)
    if end_data_row >= start_data_row:
        c_sum_len.value = f"=SUMPRODUCT($B${start_data_row}:$B${end_data_row}, {col_tot_cut_letter}{start_data_row}:{col_tot_cut_letter}{end_data_row})"
    else:
        c_sum_len.value = 0
    c_sum_len.number_format = '#,##0'

    c_sum_wst = ws_table.cell(row=current_row, column=col_waste)
    if end_data_row >= start_data_row:
        c_sum_wst.value = f"=SUMPRODUCT($B${start_data_row}:$B${end_data_row}, {col_waste_letter}{start_data_row}:{col_waste_letter}{end_data_row})"
    else:
        c_sum_wst.value = 0
    c_sum_wst.number_format = '#,##0'

    c_sum_nt = ws_table.cell(row=current_row, column=col_note, value="")

    for c_item in (c_sum_len, c_sum_wst, c_sum_nt):
        c_item.font = font_bold; c_item.fill = fill_summary; c_item.alignment = align_center; c_item.border = border_summary

    # Tự động căn chỉnh độ rộng cột Sheet 1
    for col in ws_table.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row in (1, 2):
                continue
            val = cell.value
            if val is not None:
                val_str = str(val)
                if val_str.startswith("="):
                    val_str = "123,456"
                elif isinstance(val, (int, float)):
                    val_str = f"{int(val):,}"
                max_len = max(max_len, len(val_str))
        ws_table.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # ==============================================================
    # SHEET 2: SƠ ĐỒ CẮT CHI TIẾT TỪNG MẪU (VISUAL CUT DIAGRAM)
    # ==============================================================
    ws_diag = wb.create_sheet(title="2. So_Do_Cat_Truc_Quan")
    ws_diag.views.sheetView[0].showGridLines = True

    # Tiêu đề Sheet 2
    ws_diag.merge_cells(start_row=1, start_column=1, end_row=1, end_column=10)
    c_diag_title = ws_diag.cell(row=1, column=1, value="2. SƠ ĐỒ CẮT CHI TIẾT TỪNG MẪU (VISUAL CUT DIAGRAM)")
    c_diag_title.font = Font(name="Segoe UI", size=14, bold=True, color="1E3A8A")
    c_diag_title.alignment = Alignment(horizontal="left", vertical="center")

    ws_diag.merge_cells(start_row=2, start_column=1, end_row=2, end_column=10)
    c_diag_kpi = ws_diag.cell(row=2, column=1, value=kpi_text)
    c_diag_kpi.font = Font(name="Segoe UI", size=10, bold=True, color="475569")
    c_diag_kpi.alignment = Alignment(horizontal="left", vertical="center")

    # Dòng chú giải quy cách chi tiết (Legend)
    ws_diag.cell(row=3, column=1, value="Chú thích quy cách:").font = Font(name="Segoe UI", size=10, bold=True)
    leg_col = 2
    for it in items:
        cell_leg = ws_diag.cell(row=3, column=leg_col, value=f"{format_number(it)} mm")
        cell_leg.font = Font(name="Segoe UI", size=9, bold=True, color="FFFFFF")
        hex_c = color_map.get(it, "#2563eb").lstrip("#").upper()
        cell_leg.fill = PatternFill(start_color=hex_c, end_color=hex_c, fill_type="solid")
        cell_leg.alignment = align_center
        ws_diag.column_dimensions[get_column_letter(leg_col)].width = 14
        leg_col += 1

    cell_decal = ws_diag.cell(row=3, column=leg_col, value="Decal cây cuối")
    cell_decal.font = Font(name="Segoe UI", size=9, bold=True, color="166534")
    cell_decal.fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    cell_decal.alignment = align_center
    ws_diag.column_dimensions[get_column_letter(leg_col)].width = 16
    leg_col += 1

    cell_waste = ws_diag.cell(row=3, column=leg_col, value="Phế liệu vụn")
    cell_waste.font = Font(name="Segoe UI", size=9, bold=True, color="475569")
    cell_waste.fill = PatternFill(start_color="CBD5E1", end_color="CBD5E1", fill_type="solid")
    cell_waste.alignment = align_center
    ws_diag.column_dimensions[get_column_letter(leg_col)].width = 14

    # Vẽ từng mẫu cắt
    cur_drow = 5
    img_refs = []  # Lưu tham chiếu để tránh Python dọn bộ nhớ

    for idx, p in enumerate(result["patterns"], 1):
        stock_L = p.stock_length
        origin_text = "Mua mới" if p.is_purchased else "Phôi tồn"
        
        # Tiêu đề Mẫu
        ws_diag.merge_cells(start_row=cur_drow, start_column=1, end_row=cur_drow, end_column=5)
        c_m_left = ws_diag.cell(
            row=cur_drow, column=1,
            value=f"Mẫu #{idx}: Cắt trên {p.qty} cây dài {format_number(stock_L)} mm ({origin_text})"
        )
        c_m_left.font = Font(name="Segoe UI", size=11, bold=True, color="0F172A")
        c_m_left.alignment = Alignment(horizontal="left", vertical="center")

        ws_diag.merge_cells(start_row=cur_drow, start_column=6, end_row=cur_drow, end_column=10)
        waste_color = "15803D" if p.is_remnant_bar else "B91C1C"
        thua_label = f"Decal: {format_number(p.waste)} mm" if p.is_remnant_bar else f"Thừa: {format_number(p.waste)} mm"
        c_m_right = ws_diag.cell(
            row=cur_drow, column=6,
            value=f"Tổng cắt: {format_number(p.total_cut_length)} mm  |  {thua_label}"
        )
        c_m_right.font = Font(name="Segoe UI", size=11, bold=True, color=waste_color)
        c_m_right.alignment = Alignment(horizontal="right", vertical="center")

        # Chèn hình ảnh sơ đồ thanh cắt
        img_buf = create_pattern_bar_image(p, items, color_map)
        xl_img = Image(img_buf)
        img_refs.append(xl_img)
        ws_diag.add_image(xl_img, f"A{cur_drow + 1}")
        
        ws_diag.row_dimensions[cur_drow + 1].height = 30
        ws_diag.row_dimensions[cur_drow + 2].height = 14
        cur_drow += 3

    # Giữ độ rộng cột A-E của Sheet 2 cân đối
    ws_diag.column_dimensions["A"].width = 16

    wb.save(filepath)
    print(f"\n[XUẤT FILE EXCEL THÀNH CÔNG (2 SHEETS + DIAGRAMS)]: {filepath}")


def _normalize_text(val) -> str:
    """Chuẩn hóa chuỗi: bỏ dấu tiếng Việt, viết thường, gọn khoảng trắng để dò tiêu đề cột."""
    import unicodedata
    if val is None:
        return ""
    s = str(val).strip().lower()
    s = s.replace("đ", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.split())


def _parse_int_cell(val) -> int | None:
    """Chuyển giá trị ô (số hoặc chuỗi có dấu phân cách) thành số nguyên dương; bỏ qua công thức Excel."""
    if val is None:
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        num = int(round(val))
        return num if num > 0 else None
    s = str(val).strip()
    if not s or s.startswith("="):
        return None
    cleaned = s.replace(",", "").replace(".", "").replace(" ", "")
    if not cleaned.isdigit():
        return None
    num = int(cleaned)
    return num if num > 0 else None


def _is_summary_row(row) -> bool:
    """Kiểm tra dòng tổng cộng (TONG CONG, TOTAL, ...) hoặc dòng chứa công thức tổng."""
    for cell in row:
        norm = _normalize_text(cell)
        if norm in ("tong cong", "tong", "total", "grand total", "cong"):
            return True
    return False


def _parse_tabular_rows(rows):
    """
    Phân tích dữ liệu dạng bảng từ Excel hoặc CSV.
    Hỗ trợ tự động cả 2 chuẩn:
    1) Chuẩn Tag nội bộ: CAY_CHUAN, CAN_CAT, PHOI_TON ở cột A.
    2) Chuẩn Bảng thống kê thực tế (nhận diện tự động cột Chiều Dài & Số Lượng, VD cột C-D).
    Trả về: (standard_bar_length | None, inventory_stocks, demands)
    """
    standard_bar_length = None
    inventory_stocks = []
    demands = {}

    header_len_idx = None
    header_qty_idx = None

    for row in rows:
        if not row or not any(str(c).strip() for c in row if c is not None):
            continue
        if _is_summary_row(row):
            continue

        col0 = str(row[0]).strip().upper() if row[0] is not None else ""
        col1 = row[1] if len(row) > 1 else None
        col2 = row[2] if len(row) > 2 else None

        # 1. Kiểm tra chuẩn Tag nội bộ (CAY_CHUAN, CAN_CAT, PHOI_TON)
        if "CAY_CHUAN" in col0 or "CHUAN" in col0:
            parsed = _parse_int_cell(col1)
            if parsed is not None:
                standard_bar_length = parsed
            continue
        if "CAN_CAT" in col0 or col0 == "CAT":
            length = _parse_int_cell(col1)
            qty = _parse_int_cell(col2)
            if length is not None:
                demands[length] = demands.get(length, 0) + (qty if qty is not None else 1)
            continue
        if "PHOI_TON" in col0 or "PHOI" in col0 or col0 == "TON":
            length = _parse_int_cell(col1)
            qty = _parse_int_cell(col2)
            if length is not None:
                inventory_stocks.append({"length": length, "qty": qty if qty is not None else 1})
            continue

        # Bỏ qua dòng tiêu đề chuẩn Tag cũ (LOAI, CHIEU_DAI, SO_LUONG)
        if col0 in ("LOAI", "LOẠI", "TAG", "TYPE"):
            continue

        # 2. Dò dòng tiêu đề của bảng thống kê thực tế (VD: STT | Be Rong | Chieu Dai 1 Thanh (mm) | So Luong (Thanh) | Tong...)
        if header_len_idx is None or header_qty_idx is None:
            found_len = None
            found_qty = None
            for idx, cell in enumerate(row):
                h = _normalize_text(cell)
                if not h:
                    continue
                if found_len is None and ("chieu dai" in h or h in ("dai", "dai (mm)", "length", "l (mm)", "l(mm)")) and "tong" not in h:
                    found_len = idx
                elif found_qty is None and ("so luong" in h or "so thanh" in h or h in ("sl", "qty", "quantity")):
                    found_qty = idx
            if found_len is not None and found_qty is not None:
                header_len_idx = found_len
                header_qty_idx = found_qty
                continue

        # 3. Đọc dữ liệu theo cặp cột tiêu đề đã nhận diện (VD: Cột C = index 2, Cột D = index 3)
        if header_len_idx is not None and header_qty_idx is not None:
            if len(row) > max(header_len_idx, header_qty_idx):
                length = _parse_int_cell(row[header_len_idx])
                qty = _parse_int_cell(row[header_qty_idx])
                if length is not None and qty is not None:
                    demands[length] = demands.get(length, 0) + qty
            continue

        # 4. Dự phòng: bảng 2 cột đơn giản [Dài, Số lượng] ở cột A-B (không có tiêu đề)
        if len(row) == 2 or (len(row) >= 2 and all(c is None or not str(c).strip() for c in row[2:])):
            length = _parse_int_cell(row[0])
            qty = _parse_int_cell(row[1]) if len(row) > 1 else None
            if length is not None:
                demands[length] = demands.get(length, 0) + (qty if qty is not None else 1)

    return standard_bar_length, inventory_stocks, demands


def read_excel_data(filepath: str):
    """
    Đọc dữ liệu trực tiếp từ file Microsoft Excel (.xlsx, .xlsm).
    Hỗ trợ cả chuẩn 3 cột (LOAI, Dài, Số lượng) lẫn bảng thống kê có cột Chiều Dài & Số Lượng (VD cột C-D).
    """
    import openpyxl
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Không tìm thấy file: {filepath}")

    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb.active
    rows = [list(row) for row in ws.iter_rows(values_only=True)]

    standard_bar_length, inventory_stocks, demands = _parse_tabular_rows(rows)
    if not demands:
        raise ValueError("Không tìm thấy dữ liệu đoạn cần cắt trong file Excel!")

    return standard_bar_length, inventory_stocks, demands


def read_file_data(filepath: str):
    """Tự động phân biệt file Excel (.xlsx) hay file CSV (.csv) để nạp số liệu"""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".xlsx", ".xlsm", ".xltx"):
        return read_excel_data(filepath)
    return read_csv_data(filepath)


def read_csv_data(filepath: str):
    """
    Đọc dữ liệu từ file CSV (hỗ trợ cả 'sep=,' của Excel, dấu phẩy ',', chấm phẩy ';').
    Hỗ trợ cả chuẩn Tag (CAY_CHUAN/CAN_CAT/PHOI_TON) và bảng thống kê thực tế (cột Chiều Dài - Số Lượng, VD cột C-D).
    Trả về: (standard_bar_length | None, inventory_stocks, demands)
    """
    import csv
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Không tìm thấy file: {filepath}")

    # Đọc thử với các encoding thông dụng của Excel trên Windows
    content = ""
    for enc in ("utf-8-sig", "utf-8", "cp1258", "latin-1"):
        try:
            with open(filepath, "r", encoding=enc) as f:
                content = f.read()
            break
        except UnicodeDecodeError:
            continue

    raw_lines = content.splitlines()
    forced_delimiter = None
    filtered_lines = []
    for idx, line in enumerate(raw_lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Bỏ qua dòng chỉ thị sep=, hoặc sep=; của Excel ở đầu file
        if idx == 0 and stripped.lower().startswith("sep=") and len(stripped) >= 5:
            forced_delimiter = stripped[4]
            continue
        filtered_lines.append(line)

    if not filtered_lines:
        raise ValueError("File CSV không có dữ liệu!")

    delimiter = forced_delimiter
    if delimiter is None:
        sample = "\n".join(filtered_lines[:10])
        delimiter = ";" if sample.count(";") > sample.count(",") else ","

    rows = list(csv.reader(filtered_lines, delimiter=delimiter))
    standard_bar_length, inventory_stocks, demands = _parse_tabular_rows(rows)

    if not demands:
        raise ValueError("File CSV không có dữ liệu các đoạn cần cắt (CAN_CAT hoặc cột Chiều Dài / Số Lượng)!")

    return standard_bar_length, inventory_stocks, demands


def run_from_csv(csv_path: str = None):
    """Chạy bài toán đọc từ file CSV"""
    base_dir = get_base_dir()
    if not csv_path:
        csv_path = os.path.join(base_dir, "input_data.csv")
    
    print(f"\n[*] Đang nạp dữ liệu từ file: {csv_path}")
    std_L, inv, dem = read_csv_data(csv_path)
    if std_L is None:
        std_L = 12000
    
    print(f" - Cây chuẩn mua mới: {std_L} mm")
    print(f" - Phôi tồn xưởng:    {len(inv)} loại ({sum(s['qty'] for s in inv)} cây)")
    print(f" - Nhu cầu cần cắt:   {len(dem)} loại ({sum(dem.values())} đoạn)")
    
    title = f"Bài toán cắt từ file: {os.path.basename(csv_path)}"
    opt = CuttingStockOptimizer(
        demands=dem,
        standard_stock_length=std_L,
        inventory_stocks=inv,
        kerf=0
    )
    result = opt.solve()
    print_ascii_table(result, title)
    
    report_file = os.path.join(base_dir, "report_from_csv.html")
    generate_html_report(result, title, report_file)
    return result


def run_case_1():
    """Chạy bài toán 1: Cắt từ cây 12.000 mm (từ ảnh 1)"""
    title = "Bài toán 1: Cắt từ cây chuẩn 12.000 mm (Ảnh 1)"
    demands = {
        5880: 14,
        5910: 7,
        5696: 4,
        5548: 2,
        280: 12,
        501: 6
    }
    opt = CuttingStockOptimizer(
        demands=demands,
        standard_stock_length=12000,
        inventory_stocks=[],
        kerf=0
    )
    result = opt.solve()
    print_ascii_table(result, title)
    report_file = os.path.join(get_base_dir(), "report_case1_12000mm.html")
    generate_html_report(result, title, report_file)
    return result


def run_case_2():
    """Chạy bài toán 2: Phôi tồn kho + Cây 6.000 mm mua thêm (từ ảnh 2)"""
    title = "Bài toán 2: Phôi tồn xưởng + Mua cây 6.000 mm (Ảnh 2 điển hình)"
    inventory_stocks = [
        {"length": 6250, "qty": 10},
        {"length": 4940, "qty": 15},
        {"length": 5810, "qty": 11},
        {"length": 7090, "qty": 15},
        {"length": 2360, "qty": 1},
        {"length": 1520, "qty": 1}
    ]
    demands = {
        2460: 30,
        2352: 90,
        492: 180,
        422: 120
    }
    opt = CuttingStockOptimizer(
        demands=demands,
        standard_stock_length=6000,
        inventory_stocks=inventory_stocks,
        kerf=0
    )
    result = opt.solve()
    print_ascii_table(result, title)
    report_file = os.path.join(get_base_dir(), "report_case2_inventory_6000mm.html")
    generate_html_report(result, title, report_file)
    return result


def run_interactive_wizard():
    """Cho phép người dùng gõ trực tiếp số liệu từ bàn phím"""
    print("\n--- NHẬP SỐ LIỆU TRỰC TIẾP TỪ BÀN PHÍM ---")
    try:
        std_str = input("1. Chiều dài cây chuẩn mua mới (mặc định 12000 mm): ").strip()
        std_L = int(std_str) if std_str else 12000

        print("\n2. Nhập các đoạn CẦN CẮT (Định dạng: <Dài> <Số lượng>, ví dụ: 5880 14)")
        print("   (Gõ Enter dòng trống khi đã nhập xong danh sách):")
        demands = {}
        idx = 1
        while True:
            raw = input(f"   Chi tiết #{idx}: ").strip()
            if not raw:
                break
            parts = raw.replace(",", " ").split()
            if len(parts) >= 2:
                demands[int(parts[0])] = int(parts[1])
                idx += 1
            else:
                print("   [!] Vui lòng nhập đủ 2 số cách nhau bằng dấu cách: <Dài> <Số lượng>")

        if not demands:
            print("Chưa nhập chi tiết nào cần cắt!")
            return

        inv_stocks = []
        has_inv = input("\n3. Xưởng có phôi lẻ tồn kho không? (c/k, mặc định k): ").strip().lower()
        if has_inv in ("c", "co", "y", "yes", "1"):
            print("   Nhập phôi tồn kho (Định dạng: <Dài> <Số lượng>, ví dụ: 6250 10; Enter trống để kết thúc):")
            idx = 1
            while True:
                raw = input(f"   Phôi tồn #{idx}: ").strip()
                if not raw:
                    break
                parts = raw.replace(",", " ").split()
                if len(parts) >= 2:
                    inv_stocks.append({"length": int(parts[0]), "qty": int(parts[1])})
                    idx += 1

        title = "Bài toán nhập từ bàn phím"
        opt = CuttingStockOptimizer(
            demands=demands,
            standard_stock_length=std_L,
            inventory_stocks=inv_stocks,
            kerf=0
        )
        result = opt.solve()
        print_ascii_table(result, title)
        report_file = os.path.join(get_base_dir(), "report_custom_interactive.html")
        generate_html_report(result, title, report_file)
    except Exception as e:
        print(f"[LỖI NHẬP LIỆU]: {e}")


if __name__ == "__main__":
    print("\n" + "=" * 65)
    print("      CHƯƠNG TRÌNH TỐI ƯU HÓA CẮT THÉP 1D (WINDOWS)")
    print("=" * 65)
    print("1. Đọc số liệu từ file 'input_data.csv' (mở & sửa bằng Excel)")
    print("2. Chạy bài mẫu 1 (Cây chuẩn 12.000 mm - Theo ảnh 1)")
    print("3. Chạy bài mẫu 2 (Phôi tồn xưởng + Mua cây 6.000 mm - Theo ảnh 2)")
    print("4. Nhập số liệu trực tiếp từ bàn phím (Interactive Wizard)")
    print("5. Tự động chạy kiểm thử toàn bộ (Cả bài 1 & bài 2)")
    print("-" * 65)
    
    choice = "1"
    try:
        user_choice = input("Vui lòng chọn chế độ [1/2/3/4/5] (Nhấn Enter chọn 1): ").strip()
        if user_choice:
            choice = user_choice
    except Exception:
        choice = "1"

    if choice == "1":
        csv_file = os.path.join(get_base_dir(), "input_data.csv")
        if os.path.exists(csv_file):
            run_from_csv(csv_file)
        else:
            print(f"[!] Không tìm thấy file {csv_file}, đang chạy Bài mẫu 1...")
            run_case_1()
    elif choice == "2":
        run_case_1()
    elif choice == "3":
        run_case_2()
    elif choice == "4":
        run_interactive_wizard()
    elif choice == "5":
        run_case_1()
        run_case_2()
    else:
        print("[!] Lựa chọn không hợp lệ, mặc định chạy từ file CSV...")
        run_from_csv()

    print("\n" + "=" * 65)
    print("HOÀN THÀNH TÍNH TOÁN! BÁO CÁO HTML ĐÃ ĐƯỢC TẠO XONG.")
    print("=" * 65)
    try:
        input("\nNhấn phím Enter để thoát...")
    except Exception:
        pass
