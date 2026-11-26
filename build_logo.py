"""
Script thiết kế Logo Mẫu 1 (Phiên bản Nền Trong Suốt Tươi Sáng - Transparent Floating Icon)
Tương thích hoàn hảo với thanh Taskbar sáng/tối của Windows 10 & 11 như Office, AutoCAD.
Xuất ra:
- app_icon.png (256x256, 512x512)
- app_icon.ico (Windows multi-resolution icon)
- app_logo_preview.png (cho Artifact & README)
"""

import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def create_app_logo(output_dir: str):
    size = 512
    # 1. Canvas trong suốt tuyệt đối (100% Transparent Alpha)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # Tọa độ dầm thép chữ I phóng to chiếm trọn không gian nhận diện
    x_left = 52
    x_right = 460
    flange_h = 76       # Độ dày cánh dầm
    web_w = 98          # Độ dày bụng dầm
    web_x_left = (size - web_w) // 2
    web_x_right = web_x_left + web_w

    y_top_start = 52
    y_top_end = y_top_start + flange_h
    y_bot_end = size - 52
    y_bot_start = y_bot_end - flange_h

    # Điểm cắt phân đoạn cánh trên
    x_cut = x_left + 264
    gap = 16

    # 2. VẼ LỚP ĐỔ BÓNG 3D (DROP SHADOW LAYER) GIÚP LOGO NỔI RÕ TRÊN MỌI MÀU TASKBAR
    shadow_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_img)
    s_offset_x = 6
    s_offset_y = 12
    s_color = (15, 23, 42, 90)  # Bóng mờ màu xám xanh đậm

    # Bụng dầm shadow
    s_draw.rectangle(
        [web_x_left + s_offset_x, y_top_end - 4 + s_offset_y, web_x_right + s_offset_x, y_bot_start + 4 + s_offset_y],
        fill=s_color
    )
    # Cánh dưới shadow
    s_draw.rounded_rectangle(
        [x_left + s_offset_x, y_bot_start + s_offset_y, x_right + s_offset_x, y_bot_end + s_offset_y],
        radius=16,
        fill=s_color
    )
    # Cánh trên shadow (đoạn 1 & đoạn 2)
    s_draw.rounded_rectangle(
        [x_left + s_offset_x, y_top_start + s_offset_y, x_cut - gap // 2 + s_offset_x, y_top_end + s_offset_y],
        radius=16,
        fill=s_color
    )
    s_draw.rounded_rectangle(
        [x_cut + gap // 2 + s_offset_x, y_top_start + s_offset_y, x_right + s_offset_x, y_top_end + s_offset_y],
        radius=16,
        fill=s_color
    )
    # Làm mờ viền bóng đổ
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(8))
    img.alpha_composite(shadow_img)

    draw = ImageDraw.Draw(img)

    # 3. VẼ BỤNG DẦM THÉP (WEB) - Khối thép xanh dương kim loại sáng
    draw.rectangle(
        [web_x_left, y_top_end - 4, web_x_right, y_bot_start + 4],
        fill="#1d4ed8",
        outline="#172554",
        width=3
    )
    # Highlight phản quang mặt bên trái bụng dầm
    draw.rectangle(
        [web_x_left + 4, y_top_end, web_x_left + 22, y_bot_start],
        fill="#3b82f6"
    )

    # 4. VẼ CÁNH DƯỚI (BOTTOM FLANGE) - Màu xanh Royal Blue tươi sáng & vững chãi
    draw.rounded_rectangle(
        [x_left, y_bot_start, x_right, y_bot_end],
        radius=16,
        fill="#1e40af",
        outline="#172554",
        width=3
    )
    # Vạch phản quang ánh sáng mép trên cánh dưới
    draw.line(
        [(x_left + 10, y_bot_start + 5), (x_right - 10, y_bot_start + 5)],
        fill="#93c5fd",
        width=4
    )

    # 5. VẼ CÁNH TRÊN (TOP FLANGE) - MÔ PHỎNG TỔ HỢP CẮT THÀNH PHẨM VÀ THU HỒI DECAL
    # Đoạn 1 (Chi tiết đã cắt - Xanh Cobalt / Azure sáng rực rỡ)
    draw.rounded_rectangle(
        [x_left, y_top_start, x_cut - gap // 2, y_top_end],
        radius=16,
        fill="#2563eb",
        outline="#1e3a8a",
        width=3
    )
    # Vạch bóng sáng mép trên đoạn 1
    draw.line(
        [(x_left + 10, y_top_start + 5), (x_cut - gap // 2 - 6, y_top_start + 5)],
        fill="#bfdbfe",
        width=4
    )

    # Đoạn 2 (Đoạn thừa Decal thu hồi - Xanh lục bảo Emerald tươi sáng, tương phản cao)
    draw.rounded_rectangle(
        [x_cut + gap // 2, y_top_start, x_right, y_top_end],
        radius=16,
        fill="#10b981",
        outline="#065f46",
        width=3
    )
    # Vạch bóng sáng mép trên đoạn 2
    draw.line(
        [(x_cut + gap // 2 + 6, y_top_start + 5), (x_right - 10, y_top_start + 5)],
        fill="#a7f3d0",
        width=4
    )

    # 6. MẠCH CẮT NĂNG LƯỢNG (PRECISION GOLDEN KERF)
    laser_color = "#f59e0b"   # Vàng hổ phách sáng
    laser_glow = "#fde047"    # Vàng chanh phát sáng
    draw.line(
        [(x_cut + 2, y_top_start - 8), (x_cut - 20, y_top_end + 8)],
        fill=laser_color,
        width=8
    )
    # Điểm lóe sáng tại trọng tâm mạch cắt
    draw.ellipse(
        [x_cut - 16, y_top_end - 6, x_cut - 2, y_top_end + 8],
        fill="#ffffff",
        outline=laser_glow,
        width=2
    )

    # 7. VẠCH THƯỚC ĐO MILIMET CHUẨN XÁC TRÊN CHÂN DẦM
    tick_y = y_bot_end - 18
    for i in range(12):
        tx = x_left + 32 + i * 32
        t_len = 10 if i % 5 == 0 else 6
        draw.line([(tx, tick_y), (tx, tick_y + t_len)], fill="#e2e8f0", width=3)

    # 8. KÝ HIỆU CHỮ "1D" BOLD TRẮNG SẮC NÉT TRÊN PHẦN DECAL
    try:
        font_1d = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 34)
    except Exception:
        font_1d = ImageFont.load_default()

    draw.text((x_cut + gap // 2 + 32, y_top_start + 18), "1D", fill="#ffffff", font=font_1d)

    # Lưu file Preview kích thước lớn 512x512
    preview_path = os.path.join(output_dir, "app_logo_preview.png")
    img.save(preview_path, format="PNG")

    # Lưu file Icon 256x256
    icon_png_path = os.path.join(output_dir, "app_icon.png")
    img_256 = img.resize((256, 256), Image.Resampling.LANCZOS)
    img_256.save(icon_png_path, format="PNG")

    # Lưu file Icon đa tầng Windows .ico (16, 24, 32, 48, 64, 128, 256 px)
    icon_ico_path = os.path.join(output_dir, "app_icon.ico")
    icon_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(icon_ico_path, format="ICO", sizes=icon_sizes)

    print(f"Generated transparent bright logo successfully:")
    print(f" - Preview: {preview_path}")
    print(f" - PNG 256: {icon_png_path}")
    print(f" - Windows ICO: {icon_ico_path}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    create_app_logo(base_dir)
