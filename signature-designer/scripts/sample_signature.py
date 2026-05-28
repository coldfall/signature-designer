#!/usr/bin/env python3
"""
签名图片采样脚本
将签名图缩放到手机尺寸 → 黑白二值化 → 均匀采样 → 输出采样点序列

用法:
  python3 sample_signature.py <signature.png> --name "周长兴" --chars 3
"""
import argparse
import json
import os
import sys
import numpy as np
from PIL import Image


def png_to_sampled_points(png_path: str, num_chars: int = 3, points_per_char: int = 100,
                          target_width: int = 750) -> dict:
    """
    从签名 PNG 提取采样点序列。
    
    Args:
        png_path: 输入 PNG 路径
        num_chars: 汉字个数
        points_per_char: 每字采样点数
        target_width: 目标宽度（手机屏幕适配）
    
    Returns:
        {"points": [(x, y), ...]} 归一化坐标
    """
    img = Image.open(png_path).convert('L')
    w, h = img.size

    # 缩放到目标宽度
    if w > target_width:
        ratio = target_width / w
        new_w = target_width
        new_h = int(h * ratio)
        img = img.resize((new_w, new_h), Image.LANCZOS)
        w, h = new_w, new_h
        print(f"📐 缩放: {w}x{h}")

    # 二值化
    arr = np.array(img)
    binary = arr < 128  # True = 黑色前景
    print(f"⬛ 前景像素: {np.sum(binary)}")

    # 提取所有前景像素坐标
    ys, xs = np.where(binary)
    if len(xs) == 0:
        print("❌ 无前景像素")
        return None

    # 按从上到下、从左到右排序（接近书写顺序）
    indices = np.lexsort((xs, ys))
    xs_sorted = xs[indices]
    ys_sorted = ys[indices]

    # 计算每个字符的 X 分界（均匀分3段）
    total_points = num_chars * points_per_char
    step = max(1, len(xs_sorted) // total_points)

    # 均匀采样
    sampled_x = xs_sorted[::step][:total_points]
    sampled_y = ys_sorted[::step][:total_points]

    # 归一化
    min_x, max_x = np.min(sampled_x), np.max(sampled_x) or 1
    min_y, max_y = np.min(sampled_y), np.max(sampled_y) or 1
    range_x = max_x - min_x or 1
    range_y = max_y - min_y or 1

    points = []
    for i in range(len(sampled_x)):
        nx = 0.05 + 0.90 * (sampled_x[i] - min_x) / range_x
        ny = 0.05 + 0.90 * (sampled_y[i] - min_y) / range_y
        points.append({"x": round(float(nx), 4), "y": round(float(ny), 4), "t": i * 16})

    print(f"✅ 采样: {len(points)} 点 ({num_chars}字 × ~{points_per_char}点/字)")

    return {
        "points": points,
        "width": w,
        "height": h,
        "total": len(points)
    }


def png_to_base64_data_url(png_path: str, target_width: int = 750) -> str:
    """将 PNG 缩放到手机尺寸并转为纯黑白，返回 base64 data URL"""
    import io
    import base64

    img = Image.open(png_path).convert('L')
    w, h = img.size

    if w > target_width:
        ratio = target_width / w
        new_w = target_width
        new_h = int(h * ratio)
        img = img.resize((new_w, new_h), Image.LANCZOS)

    # 二值化（纯黑白）
    arr = np.array(img)
    binary = ((arr < 128) * 255).astype(np.uint8)
    img = Image.fromarray(binary, mode='L')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

    return f"data:image/png;base64,{b64}"


def main():
    parser = argparse.ArgumentParser(description='签名图片采样')
    parser.add_argument('input', help='签名图片路径')
    parser.add_argument('-o', '--output', default=None, help='采样点输出 JSON')
    parser.add_argument('--name', default='签名练习', help='签名名称')
    parser.add_argument('--chars', type=int, default=3, help='汉字个数')
    parser.add_argument('--points-per-char', type=int, default=100, help='每字采样点数')
    parser.add_argument('--image-output', default=None, help='输出处理后的黑白图片路径')
    args = parser.parse_args()

    # 采样
    result = png_to_sampled_points(
        args.input,
        num_chars=args.chars,
        points_per_char=args.points_per_char,
    )
    if not result:
        sys.exit(1)

    # 生成 base64 图片
    img_b64 = png_to_base64_data_url(args.input)

    # 保存采样点
    output_path = args.output or args.input.replace('.png', '_sample.json')
    sample_data = {
        "name": args.name,
        "points": result["points"],
        "image_width": result["width"],
        "image_height": result["height"],
        "total_points": result["total"]
    }
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(sample_data, f, ensure_ascii=False, indent=2)
    print(f"💾 采样点: {output_path}")

    # 保存处理后的图片
    if args.image_output:
        import re
        b64_data = re.sub(r'^data:image/png;base64,', '', img_b64)
        raw = __import__('base64').b64decode(b64_data)
        with open(args.image_output, 'wb') as f:
            f.write(raw)
        print(f"🖼️  图片: {args.image_output}")

    # 输出 base64 长度供参考
    print(f"📦 图片 base64: {len(img_b64)} 字符")


if __name__ == '__main__':
    main()
