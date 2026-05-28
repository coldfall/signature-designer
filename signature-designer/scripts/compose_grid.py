#!/usr/bin/env python3
"""
A4 米字格练习纸合成脚本
用选中的签名图 + PIL 精确合成米字格，保证阴影与签名一致

用法:
  python3 compose_grid.py <signature.png> --name "周子渲" --chars 3 --tips "写字要领..."
"""
import argparse
import textwrap
from PIL import Image, ImageDraw, ImageFont
import numpy as np


def text_size(draw, text, font):
    """获取文字尺寸"""
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def compose_grid(
    signature_path: str,
    output_path: str,
    name: str = "",
    num_chars: int = 3,
    rows: int = 4,
    writing_tips: str = "",
):
    """
    合成 A4 米字格练习纸。
    尺寸 2480x3508 (A4 @ 300dpi)。
    """
    W, H = 2480, 3508  # A4 @ 300dpi
    MARGIN_TOP = 400     # 顶部留空给标题
    MARGIN_BOTTOM = 1000 # 底部 1/5 区域放写字要领
    MARGIN_SIDE = 300
    GRID_GAP = 20        # 行间距

    grid_area_h = H - MARGIN_TOP - MARGIN_BOTTOM
    cell_h = (grid_area_h - GRID_GAP * (rows - 1)) / rows
    cell_w = cell_h  # 正方形米字格

    total_w = cell_w * num_chars
    start_x = (W - total_w) / 2 if total_w < W - 2 * MARGIN_SIDE else MARGIN_SIDE

    # 加载签名图并裁剪白边
    sig_img = Image.open(signature_path).convert('RGBA')
    # 自动裁剪：去掉四周白色/透明区域
    sig_arr = np.array(sig_img)
    non_white = np.any(sig_arr[:, :, :3] < 200, axis=2)  # 非白色区域
    rows_non_empty = np.any(non_white, axis=1)
    cols_non_empty = np.any(non_white, axis=0)
    if np.any(rows_non_empty) and np.any(cols_non_empty):
        y_min, y_max = np.where(rows_non_empty)[0][[0, -1]]
        x_min, x_max = np.where(cols_non_empty)[0][[0, -1]]
        sig_img = sig_img.crop((x_min, y_min, x_max + 1, y_max + 1))
        print(f'   裁剪白边: ({x_min},{y_min}) → ({x_max},{y_max}), 新尺寸: {sig_img.size}')

    # 创建 A4 画布
    canvas = Image.new('RGB', (W, H), 'white')
    draw = ImageDraw.Draw(canvas)

    # 加载中文字体
    font_paths = [
        '/System/Library/Fonts/PingFang.ttc',
        '/System/Library/Fonts/STHeiti Light.ttc',
    ]
    title_font = None
    tips_font = None
    for fp in font_paths:
        try:
            title_font = ImageFont.truetype(fp, 72)
            tips_font = ImageFont.truetype(fp, 36)
            break
        except:
            continue
    if title_font is None:
        title_font = ImageFont.load_default()
        tips_font = ImageFont.load_default()

    # ========== 顶部标题 ==========
    title_text = f'签名练习 — {name}'
    tw, th = text_size(draw, title_text, title_font)
    title_x = (W - tw) / 2
    draw.text((title_x, 80), title_text, fill='black', font=title_font)

    # ========== 画米字格（同行内无竖线隔开） ==========
    shadow_opacity = 0.30

    for row in range(rows):
        cy = MARGIN_TOP + row * (cell_h + GRID_GAP)
        row_end_x = start_x + cell_w * num_chars

        # 整行外框（上下+左右边框，内部无竖线）
        draw.rectangle([start_x, cy, row_end_x, cy + cell_h], outline='black', width=3)

        # 每个格子的十字线 + X 线
        for col in range(num_chars):
            cx = start_x + col * cell_w
            center_x = cx + cell_w / 2
            center_y = cy + cell_h / 2
            draw.line([(cx, center_y), (cx + cell_w, center_y)], fill='black', width=1)
            draw.line([(center_x, cy), (center_x, cy + cell_h)], fill='black', width=1)
            draw.line([(cx, cy), (cx + cell_w, cy + cell_h)], fill='black', width=1)
            draw.line([(cx + cell_w, cy), (cx, cy + cell_h)], fill='black', width=1)

    # ========== 签名阴影：整行跨格绘制 ==========
    if sig_img:
        row_width = cell_w * num_chars
        # 签名完全撑满格子高度（留2%边距防贴边），宽度自适应
        target_h = int(cell_h * 0.98)
        target_w = int(sig_img.width * (target_h / sig_img.height))
        print(f'   cell_h={cell_h:.0f} target_h={target_h} target_w={target_w} row_width={row_width:.0f}')

        sig_resized = sig_img.resize((target_w, target_h), Image.LANCZOS)
        sig_arr = np.array(sig_resized).astype(float)

        # 暗色像素 → 浅灰阴影；其余透明
        mask = np.max(sig_arr[:, :, :3], axis=2) < 100
        if np.any(mask):
            sig_arr[mask, :3] = [180, 180, 180]
            sig_arr[mask, 3] = shadow_opacity * 255
            sig_arr[~mask, 3] = 0

        sig_overlay = Image.fromarray(sig_arr.astype(np.uint8), 'RGBA')

        row_center_x = start_x + row_width / 2
        paste_x = int(row_center_x - target_w / 2)

        for row in range(rows):
            cy = MARGIN_TOP + row * (cell_h + GRID_GAP)
            paste_y = int(cy + (cell_h - target_h) / 2)
            canvas.paste(sig_overlay, (paste_x, paste_y), sig_overlay)

    # ========== 底部写字要领（居中） ==========
    if writing_tips:
        tip_y = H - MARGIN_BOTTOM + 60
        tips_title_font = tips_font
        tips_body_font = tips_font
        try:
            tips_title_font = ImageFont.truetype(font_paths[0], 46)
            tips_body_font = ImageFont.truetype(font_paths[0], 38)
        except:
            pass

        # 标题居中
        label = '✍️ 写字要领'
        lw, lh = text_size(draw, label, tips_title_font)
        draw.text(((W - lw) / 2, tip_y), label, fill='black', font=tips_title_font)

        # 正文居中
        lines = writing_tips.replace('；', '；\n').replace('。', '。\n').split('\n')
        tip_y += 60
        for line in lines:
            line = line.strip()
            if not line:
                continue
            tw2, _ = text_size(draw, line, tips_body_font)
            draw.text(((W - tw2) / 2, tip_y), line, fill=(60, 60, 60), font=tips_body_font)
            tip_y += 52

    canvas.save(output_path, 'PNG')
    print(f'✅ 米字格: {output_path}')
    print(f'   尺寸: {W}x{H}, {rows}行×{num_chars}列, 阴影来自: {signature_path}')


def main():
    parser = argparse.ArgumentParser(description='A4米字格合成')
    parser.add_argument('signature', help='签名图片路径')
    parser.add_argument('-o', '--output', default=None, help='输出路径')
    parser.add_argument('--name', default='', help='签名名称')
    parser.add_argument('--chars', type=int, default=3, help='汉字个数')
    parser.add_argument('--rows', type=int, default=4, help='行数')
    parser.add_argument('--tips', default='', help='写字要领文字')
    args = parser.parse_args()

    output = args.output or args.signature.replace('.png', '_grid.png')
    compose_grid(args.signature, output, args.name, args.chars, args.rows, args.tips)


if __name__ == '__main__':
    main()
