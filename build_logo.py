"""
Script thiết kế Logo Mẫu 1: Dầm thép chữ I & Mạch cắt công nghệ (The Optimized I-Beam)
Xuất ra app_icon.png (256x256, 512x512) và app_icon.ico (Windows multi-resolution icon)
"""

import os
from PIL import Image, ImageDraw, ImageFont


def create_app_logo(output_dir: str):
    size = 512
    # Canvas với kênh Alpha
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Nền bo góc công nghệ (Dark Industrial Squircle)
    margin = 24
    corner_radius = 80
    bg_box = [margin, margin, size - margin, size - margin]

    # Vẽ nền bo góc màu xám titan đậm (Deep Slate Blue)
    draw.rounded_rectangle(
        bg_box,
        radius=corner_radius,
        fill="#0f172a",
        outline="#334155",
        width=4
    )

    # Thêm ánh sáng phản xạ tinh tế ở nửa trên
    highlight_box = [margin + 8, margin + 8, size - margin - 8, size // 2]
    # Dải viền sáng nhẹ
    draw.rounded_rectangle(
        [margin + 4, margin + 4, size - margin - 4, margin + 12],
        radius=corner_radius // 4,
        fill="#1e293b"
    )

    # 2. TỌA ĐỘ VÀ KÍCH THƯỚC DẦM CHỮ I
    # Dầm thép chữ I: Rộng cánh 320px, Cao 320px
    x_left = 96
    x_right = 416
    flange_h = 56       # Độ dày cánh dầm
    web_w = 76          # Độ dày bụng dầm
    web_x_left = (size - web_w) // 2
    web_x_right = web_x_left + web_w

    y_top_start = 96
    y_top_end = y_top_start + flange_h
    y_bot_end = size - 96
    y_bot_start = y_bot_end - flange_h

    # 3. VẼ BỤNG DẦM (WEB)
    # Nền bụng dầm: Màu xanh thép công nghiệp đậm
    draw.rectangle(
        [web_x_left, y_top_end - 2, web_x_right, y_bot_start + 2],
        fill="#1d4ed8"
    )
    # Highlight bên trái bụng dầm để tạo khối kim loại 3D
    draw.rectangle(
        [web_x_left, y_top_end, web_x_left + 16, y_bot_start],
        fill="#3b82f6"
    )

    # 4. VẼ CÁNH DƯỚI (BOTTOM FLANGE) - Tượng trưng cho bệ phôi thép nguyên khối
    draw.rounded_rectangle(
        [x_left, y_bot_start, x_right, y_bot_end],
        radius=12,
        fill="#1e40af",
        outline="#172554",
        width=2
    )
    # Đường phản quang mép trên cánh dưới
    draw.line(
        [(x_left + 6, y_bot_start + 3), (x_right - 6, y_bot_start + 3)],
        fill="#60a5fa",
        width=3
    )

    # 5. VẼ CÁNH TRÊN (TOP FLANGE) - TƯỢNG TRƯNG CHO MẠCH CẮT PHÂN ĐOẠN TỐI ƯU
    # Cánh trên chia làm 2 khúc với 1 khe cắt tinh xảo:
    # Đoạn 1 (Chi tiết đã cắt - Xanh Cobalt công nghệ): từ x_left đến x_left + 196
    x_cut = x_left + 204
    gap = 14

    draw.rounded_rectangle(
        [x_left, y_top_start, x_cut - gap // 2, y_top_end],
        radius=12,
        fill="#2563eb",
        outline="#1d4ed8",
        width=2
    )
    # Phản quang đoạn 1
    draw.line(
        [(x_left + 6, y_top_start + 3), (x_cut - gap // 2 - 4, y_top_start + 3)],
        fill="#93c5fd",
        width=3
    )

    # Đoạn 2 (Chi tiết Decal thu hồi - Xanh lục bảo Emerald): từ x_cut + gap//2 đến x_right
    draw.rounded_rectangle(
        [x_cut + gap // 2, y_top_start, x_right, y_top_end],
        radius=12,
        fill="#10b981",
        outline="#047857",
        width=2
    )
    # Phản quang đoạn 2
    draw.line(
        [(x_cut + gap // 2 + 4, y_top_start + 3), (x_right - 6, y_top_start + 3)],
        fill="#a7f3d0",
        width=3
    )

    # 6. MẠCH CẮT LASER VÁT CHÉO NĂNG LƯỢNG (PRECISION CUTTING KERF)
    # Tia laser cắt vát chéo xuyên qua từ mép trên xuống qua bụng dầm
    laser_color = "#f59e0b"  # Vàng hổ phách ánh kim
    laser_glow = "#fbbf24"
    draw.line(
        [(x_cut, y_top_start - 8), (x_cut - 18, y_top_end + 8)],
        fill=laser_color,
        width=6
    )
    # Điểm sáng lóe tại điểm cắt (Cutting spark point)
    draw.ellipse(
        [x_cut - 14, y_top_end - 4, x_cut - 4, y_top_end + 6],
        fill="#ffffff",
        outline=laser_glow,
        width=2
    )

    # 7. VẠCH THƯỚC ĐO KỸ THUẬT TIÊU CHUẨN (PRECISION MEASUREMENT TICKS)
    # Vẽ các vạch chia milimet tinh tế dọc cánh dưới
    tick_y = y_bot_end - 14
    for i in range(11):
        tx = x_left + 24 + i * 27
        t_len = 8 if i % 5 == 0 else 5
        draw.line([(tx, tick_y), (tx, tick_y + t_len)], fill="#93c5fd", width=2)

    # 8. KÝ HIỆU NHẬN DIỆN THƯƠNG HIỆU: CHỮ "SCO" hoặc "1D" TINH TẾ
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 36)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 22)
    except Exception:
        font = ImageFont.load_default()
        font_sm = font

    # Chữ "1D" nhỏ gọn trên cánh trên phần Decal
    draw.text((x_cut + gap // 2 + 30, y_top_start + 12), "1D", fill="#ffffff", font=font_sm)

    # Lưu file Preview kích thước lớn 512x512
    preview_path = os.path.join(output_dir, "app_logo_preview.png")
    img.save(preview_path, format="PNG")

    # Lưu file Icon 256x256
    icon_png_path = os.path.join(output_dir, "app_icon.png")
    img_256 = img.resize((256, 256), Image.Resampling.LANCZOS)
    img_256.save(icon_png_path, format="PNG")

    # Lưu file Icon đa tầng Windows .ico (16, 24, 32, 48, 64, 128, 256)
    icon_ico_path = os.path.join(output_dir, "app_icon.ico")
    icon_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(icon_ico_path, format="ICO", sizes=icon_sizes)

    print(f"Generated logo successfully:")
    print(f" - Preview: {preview_path}")
    print(f" - PNG 256: {icon_png_path}")
    print(f" - Windows ICO: {icon_ico_path}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    create_app_logo(base_dir)
