#!/usr/bin/env python3
"""
签名笔画采样脚本
保留骨架追踪的笔画结构，输出 strokes 数组用于演示。

用法:
  python3 sample_strokes.py <signature.png> --name "周长兴"
"""
import argparse
import json
import sys
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, '/Users/apple/Desktop/Products/codebuddy/handsigncreator/signature-designer/scripts')
from skeleton_trace import (
    zhang_suen_thin, prune_skeleton, trace_skeleton, 
    merge_short_strokes, douglas_peucker, catmull_rom_smooth
)


def sample_strokes(png_path: str, name: str, target_width: int = 750):
    """从签名 PNG 提取笔画轨迹，保留笔画结构"""
    
    img = Image.open(png_path).convert('L')
    orig_w, orig_h = img.size
    
    # 缩放
    if orig_w > target_width:
        ratio = target_width / orig_w
        new_w = target_width
        new_h = int(orig_h * ratio)
        img = img.resize((new_w, new_h), Image.LANCZOS)
        w, h = new_w, new_h
    else:
        w, h = orig_w, orig_h
    
    arr = np.array(img)
    
    # 自动检测底色并反色
    if np.mean(arr) < 128:
        img = ImageOps.invert(img)
        arr = np.array(img)
    
    # 强制白底
    arr[arr >= 200] = 255
    
    # 二值化：黑字=1
    binary = (arr < 128).astype(np.uint8)
    
    # 骨架提取
    skeleton = zhang_suen_thin(binary)
    skeleton = prune_skeleton(skeleton, min_branch_length=12)
    
    # 追踪笔画
    strokes_raw = trace_skeleton(skeleton)
    strokes_raw = merge_short_strokes(strokes_raw, threshold=25)
    
    # 简化和采样
    strokes_result = []
    for stroke_pts in strokes_raw:
        if len(stroke_pts) < 3:
            continue
        
        # 提取 xy
        xy = [(p[0], p[1]) for p in stroke_pts]
        
        # Douglas-Peucker 简化
        simplified = douglas_peucker(xy, epsilon=3.0)
        if len(simplified) < 2:
            continue
        
        # Catmull-Rom 平滑
        smoothed = catmull_rom_smooth(simplified)
        
        # 归一化到 0-1
        points = []
        for sx, sy, _ in smoothed:
            nx = round(sx / w, 4)
            ny = round(sy / h, 4)
            points.append([nx, ny])
        
        if len(points) >= 2:
            strokes_result.append(points)
    
    print(f'✅ 采样: {len(strokes_result)} 个笔画, 共 {sum(len(s) for s in strokes_result)} 点')
    
    return {
        "name": name,
        "strokes": strokes_result,
        "image_width": w,
        "image_height": h,
        "total_points": sum(len(s) for s in strokes_result)
    }


def main():
    parser = argparse.ArgumentParser(description='签名笔画采样')
    parser.add_argument('input', help='签名图片路径')
    parser.add_argument('-o', '--output', default=None, help='输出 JSON 路径')
    parser.add_argument('--name', default='签名练习', help='签名名称')
    args = parser.parse_args()
    
    result = sample_strokes(args.input, args.name)
    
    output_path = args.output or args.input.replace('.png', '_strokes.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f'💾 已保存: {output_path}')


if __name__ == '__main__':
    main()
