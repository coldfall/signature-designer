#!/usr/bin/env python3
"""
本地直连渲染签名：读取轨迹坐标，直接连点渲染（不做任何数学插值）
用法: python3 render_hq.py --input strokes.json --output hd.png [--preview] [--video]
"""

import json, sys, os, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def load_strokes(path):
    """加载轨迹坐标 JSON"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def render_image(strokes_data, output_path, size=(1536, 1024), line_width=3,
                 bg='white', fg='black', scale_to_fit=True):
    """
    直接连点渲染签名图片（不做任何插值）
    
    Args:
        strokes_data: 轨迹数据
        output_path: 输出路径
        size: 图片尺寸 (w, h)
        line_width: 线宽
        bg: 背景色
        fg: 前景色
        scale_to_fit: 自动缩放到适合画布
    """
    img = Image.new('RGB', size, bg)
    draw = ImageDraw.Draw(img)
    
    strokes = strokes_data.get('strokes', [])
    
    for stroke in strokes:
        points = stroke['points']
        if len(points) < 2:
            continue
        
        # 归一化坐标 → 像素坐标
        if scale_to_fit:
            # 留 10% 边距
            margin = 0.10
            pixel_points = [(int((p[0] * (1 - 2*margin) + margin) * size[0]),
                            int((p[1] * (1 - 2*margin) + margin) * size[1]))
                           for p in points]
        else:
            pixel_points = [(int(p[0] * size[0]), int(p[1] * size[1])) for p in points]
        
        # 直接连点（关键：不做任何插值！）
        draw.line(pixel_points, fill=fg, width=line_width, joint='curve')
    
    img.save(output_path)
    pts = sum(len(s['points']) for s in strokes)
    print(f'✅ 签名图已保存: {output_path} ({pts} 个坐标点, {len(strokes)} 笔画, 线宽={line_width}px)')
    return output_path


def create_preview(hd_path, preview_path, watermark='【方案一】', scale=0.5):
    """从高清图创建预览图（缩小+加水印）"""
    img = Image.open(hd_path)
    w, h = img.size
    img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('/System/Library/Fonts/PingFang.ttc', 36)
    except:
        font = ImageFont.load_default()
    
    draw.text((20, 20), watermark, fill='red', font=font)
    img.save(preview_path)
    print(f'✅ 预览图已保存: {preview_path}')
    return preview_path


def render_video(strokes_data, output_path, size=(1920, 1080), line_width=4, fps=30):
    """
    逐点渲染书写动画视频
    """
    import cv2
    
    strokes = strokes_data.get('strokes', [])
    margin = 0.10
    
    # 预转换所有像素坐标
    all_pixel_strokes = []
    for stroke in strokes:
        pts = stroke['points']
        if len(pts) < 2:
            continue
        pixel_points = [(int((p[0] * (1 - 2*margin) + margin) * size[0]),
                        int((p[1] * (1 - 2*margin) + margin) * size[1]))
                       for p in pts]
        all_pixel_strokes.append(pixel_points)
    
    total_points = sum(len(s) for s in all_pixel_strokes)
    # 每个点 1 帧，最后停留 2 秒
    total_frames = total_points + fps * 2
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, size)
    
    drawn = 0
    for frame_idx in range(total_frames):
        frame = np.full((size[1], size[0], 3), (255, 255, 255), dtype=np.uint8)
        
        # 确定本帧应该画到哪个点
        target = min(frame_idx, total_points - 1) if frame_idx < total_points else total_points - 1
        
        drawn_so_far = 0
        for stroke_pts in all_pixel_strokes:
            if drawn_so_far >= target:
                break
            end = min(len(stroke_pts), target - drawn_so_far + 1)
            if end >= 2:
                for i in range(end - 1):
                    cv2.line(frame, stroke_pts[i], stroke_pts[i+1], (0, 0, 0), line_width)
                    # 加小圆点增强笔触
                    cv2.circle(frame, stroke_pts[i], line_width//2, (0, 0, 0), -1)
            drawn_so_far += len(stroke_pts)
        
        out.write(frame)
    
    out.release()
    print(f'✅ 视频已保存: {output_path} ({total_frames} 帧, {fps}fps, {total_points} 个坐标点)')
    return output_path


def render_practice_grid(strokes_data, output_path, size=(2480, 3508), rows=4, line_width=3):
    """
    渲染 A4 米字格练习图
    基于轨迹坐标，在米字格中用浅灰色渲染阴影签名
    """
    img = Image.new('RGB', size, 'white')
    draw = ImageDraw.Draw(img)
    
    w, h = size
    strokes = strokes_data.get('strokes', [])
    
    # 每行高度
    row_h = h // rows
    # 米字格尺寸（正方形，取行高的 80%）
    cell_size = int(row_h * 0.75)
    
    for row in range(rows):
        # 米字格中心
        cx = w // 2
        cy = row * row_h + row_h // 2
        
        # 画外框
        left, top = cx - cell_size // 2, cy - cell_size // 2
        right, bottom = cx + cell_size // 2, cy + cell_size // 2
        
        # 米字格线（浅灰）
        gray = (200, 200, 200)
        draw.rectangle([left, top, right, bottom], outline=gray, width=2)
        draw.line([(left, cy), (right, cy)], fill=gray, width=1)    # 横中线
        draw.line([(cx, top), (cx, bottom)], fill=gray, width=1)    # 竖中线
        draw.line([(left, top), (right, bottom)], fill=(220,220,220), width=1)  # 对角
        draw.line([(right, top), (left, bottom)], fill=(220,220,220), width=1)
        
        # 在米字格内渲染签名阴影
        shadow_margin = 0.20
        shadow_left = int(left + cell_size * shadow_margin)
        shadow_top = int(top + cell_size * shadow_margin)
        shadow_w = int(cell_size * (1 - 2 * shadow_margin))
        shadow_h = int(cell_size * (1 - 2 * shadow_margin))
        
        for stroke in strokes:
            pts = stroke['points']
            if len(pts) < 2:
                continue
            # 映射到米字格内部区域
            pixel_points = [(int(shadow_left + p[0] * shadow_w),
                            int(shadow_top + p[1] * shadow_h))
                           for p in pts]
            # 浅灰色阴影
            draw.line(pixel_points, fill=(200, 200, 200), width=line_width, joint='curve')
    
    img.save(output_path)
    print(f'✅ 米字格练习图已保存: {output_path} ({rows}行)')
    return output_path


def main():
    parser = argparse.ArgumentParser(description='本地直连渲染签名')
    parser.add_argument('--input', required=True, help='轨迹坐标 JSON 文件')
    parser.add_argument('--output', required=True, help='输出文件路径')
    parser.add_argument('--mode', choices=['image','preview','video','grid','all'], 
                       default='image', help='渲染模式')
    parser.add_argument('--watermark', default='【方案一】', help='水印文字（preview模式）')
    parser.add_argument('--line-width', type=int, default=3, help='线宽（钢笔=3, 毛笔=6）')
    parser.add_argument('--size', default='1536x1024', help='输出尺寸 WxH')
    
    args = parser.parse_args()
    strokes = load_strokes(args.input)
    w, h = map(int, args.size.split('x'))
    size = (w, h)
    
    if args.mode == 'image':
        render_image(strokes, args.output, size=size, line_width=args.line_width)
    elif args.mode == 'preview':
        # 先生成高清图，再缩小加水印
        hd_path = args.output.replace('.png', '_hd.png')
        render_image(strokes, hd_path, size=size, line_width=args.line_width)
        create_preview(hd_path, args.output, args.watermark)
        os.remove(hd_path)  # 清理临时高清图
    elif args.mode == 'video':
        render_video(strokes, args.output, size=size, line_width=args.line_width)
    elif args.mode == 'grid':
        render_practice_grid(strokes, args.output, size=size, line_width=args.line_width)
    elif args.mode == 'all':
        base = os.path.splitext(args.output)[0]
        render_image(strokes, f'{base}_hd.png', size=(1536,1024), line_width=args.line_width)
        create_preview(f'{base}_hd.png', f'{base}_preview.png', args.watermark)
        render_video(strokes, f'{base}.mp4', size=(1920,1080), line_width=args.line_width)
        render_practice_grid(strokes, f'{base}_grid.png', size=(2480,3508), line_width=args.line_width)


if __name__ == '__main__':
    main()
