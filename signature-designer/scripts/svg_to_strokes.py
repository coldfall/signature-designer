#!/usr/bin/env python3
"""
SVG 路径 → 点阵坐标 转换脚本
解析 potrace 生成的 SVG，提取 path 路径，采样为 (x, y, t) 点阵数据。

用法:
  python3 svg_to_strokes.py <input.svg> --output <strokes.json>
"""
import argparse
import json
import math
import re
import sys
from xml.etree import ElementTree as ET


# ========== SVG Path Parser ==========

def parse_svg_path(d_str: str):
    """解析 SVG path d 属性，返回命令列表 [(cmd, params), ...]"""
    commands = []
    # 匹配命令字母和数字参数
    pattern = re.compile(r'([MmLlHhVvCcSsQqTtAaZz])\s*([^MmLlHhVvCcSsQqTtAaZz]*)')
    for match in pattern.finditer(d_str):
        cmd = match.group(1)
        params_str = match.group(2).strip()
        if params_str:
            params = [float(x) for x in re.split(r'[\s,]+', params_str) if x]
        else:
            params = []
        commands.append((cmd, params))
    return commands


def sample_bezier(p0, p1, p2, p3, num_samples=20):
    """采样三次贝塞尔曲线"""
    points = []
    for i in range(num_samples):
        t = i / (num_samples - 1) if num_samples > 1 else 0
        mt = 1 - t
        x = mt**3 * p0[0] + 3*mt**2*t * p1[0] + 3*mt*t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3*mt**2*t * p1[1] + 3*mt*t**2 * p2[1] + t**3 * p3[1]
        points.append((x, y))
    return points


def path_to_points(d_str: str, sample_interval=2.0) -> list:
    """
    将 SVG path d 字符串转换为采样点列表。
    sample_interval: 采样间隔（像素单位）
    """
    commands = parse_svg_path(d_str)
    points = []
    current = (0.0, 0.0)
    subpath_start = (0.0, 0.0)

    for cmd, params in commands:
        if cmd == 'M':
            current = (params[0], params[1])
            subpath_start = current
            points.append(current)
        elif cmd == 'm':
            dx, dy = params[0], params[1]
            current = (current[0] + dx, current[1] + dy)
            subpath_start = current
            points.append(current)
        elif cmd == 'L':
            for i in range(0, len(params), 2):
                end = (params[i], params[i+1])
                sub = linear_interpolate(current, end, sample_interval)
                points.extend(sub)
                current = end
        elif cmd == 'l':
            for i in range(0, len(params), 2):
                end = (current[0] + params[i], current[1] + params[i+1])
                sub = linear_interpolate(current, end, sample_interval)
                points.extend(sub)
                current = end
        elif cmd == 'C':
            for i in range(0, len(params), 6):
                p1 = (params[i], params[i+1])
                p2 = (params[i+2], params[i+3])
                p3 = (params[i+4], params[i+5])
                bez = sample_bezier(current, p1, p2, p3, 
                                    max(2, int(bezier_length(current, p1, p2, p3) / sample_interval)))
                points.extend(bez)
                current = p3
        elif cmd == 'c':
            for i in range(0, len(params), 6):
                p1 = (current[0] + params[i], current[1] + params[i+1])
                p2 = (current[0] + params[i+2], current[1] + params[i+3])
                p3 = (current[0] + params[i+4], current[1] + params[i+5])
                bez = sample_bezier(current, p1, p2, p3,
                                    max(2, int(bezier_length(current, p1, p2, p3) / sample_interval)))
                points.extend(bez)
                current = p3
        elif cmd == 'Z' or cmd == 'z':
            if current != subpath_start:
                sub = linear_interpolate(current, subpath_start, sample_interval)
                points.extend(sub)
            current = subpath_start

    return points


def linear_interpolate(start, end, interval=2.0):
    """两点间线性插值采样"""
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    dist = math.sqrt(dx*dx + dy*dy)
    if dist <= interval:
        return [end]
    steps = int(dist / interval)
    result = []
    for i in range(1, steps + 1):
        t = i / steps
        result.append((start[0] + t * dx, start[1] + t * dy))
    return result


def bezier_length(p0, p1, p2, p3):
    """估算贝塞尔曲线长度（弦长近似）"""
    d1 = math.hypot(p1[0]-p0[0], p1[1]-p0[1])
    d2 = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
    d3 = math.hypot(p3[0]-p2[0], p3[1]-p2[1])
    return d1 + d2 + d3


# ========== Main ==========

def svg_to_strokes(svg_path: str, name: str, style: str, brush: str) -> dict:
    """解析 SVG 文件，转换为 STROKE_DATA 格式"""
    
    # 解析 SVG XML
    try:
        tree = ET.parse(svg_path)
        root = tree.getroot()
    except ET.ParseError:
        # 尝试用正则直接提取 path
        with open(svg_path, 'r', encoding='utf-8') as f:
            content = f.read()
        # 提取所有 path d= 属性
        path_pattern = re.compile(r'<path[^>]*\sd="([^"]*)"')
        d_strings = path_pattern.findall(content)
    else:
        # 命名空间处理
        ns = {'svg': 'http://www.w3.org/2000/svg'}
        paths = root.findall('.//svg:path', ns)
        if not paths:
            paths = root.findall('.//{http://www.w3.org/2000/svg}path')
        if not paths:
            paths = root.findall('.//path')
        d_strings = [p.get('d', '') for p in paths if p.get('d')]

    if not d_strings:
        print("❌ 未找到 SVG path 元素")
        return None

    print(f"📐 找到 {len(d_strings)} 个 path 元素")

    # 获取 SVG viewBox 或 width/height
    w, h = 900, 350  # default
    vb_match = re.search(r'viewBox=["\']([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)', 
                         open(svg_path).read() if 'content' not in dir() else content)
    if vb_match:
        w = float(vb_match.group(3))
        h = float(vb_match.group(4))
    print(f"📏 viewBox: {w} x {h}")

    # 将每个 path 转为采样点，然后合并并分组
    all_points = []
    for i, d in enumerate(d_strings):
        pts = path_to_points(d, sample_interval=5.0)
        if len(pts) < 2:
            continue
        all_points.append(pts)

    if not all_points:
        print("❌ 没有有效的 path 点数据")
        return None

    # 按 x 坐标排序 path 组（近似书写顺序左→右）
    def path_center_x(pts):
        xs = [p[0] for p in pts]
        return sum(xs) / len(xs)

    all_points.sort(key=path_center_x)

    # 处理 Potrace 的 Y 轴翻转: scale(1, -1) 需要反转 Y 坐标
    # 检测到 path 中有大量点 y > h/2（底部）时，需要翻转
    # 简单处理：取所有点的平均 Y，如果大于 h/2 则判定需要翻转
    avg_y = sum(p[1] for pts in all_points for p in pts) / sum(len(pts) for pts in all_points)
    flip_y = avg_y > h * 0.6  # 如果平均 Y 在下半部分，说明是倒置的
    
    if flip_y:
        print(f"🔄 检测到 Y 轴翻转，正在校正...")
        for i, pts in enumerate(all_points):
            all_points[i] = [(px, h - py) for px, py in pts]

    # 过滤标注文字路径（角落小尺寸路径，如「方案一」标签）
    before_count = len(all_points)
    total_area = w * h
    filtered = []
    for pts in all_points:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox_w = max(xs) - min(xs)
        bbox_h = max(ys) - min(ys)
        bbox_area = bbox_w * bbox_h
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        
        # 过滤规则：路径在角落且尺寸过小（< 总面积的 0.5%，宽/高 < 15% 画布）
        is_corner = (cx < w * 0.12 and cy < h * 0.15) or (cx > w * 0.88 and cy < h * 0.15)
        is_tiny = bbox_area < total_area * 0.005 and bbox_w < w * 0.15 and bbox_h < h * 0.15
        
        if is_corner and is_tiny:
            continue
        filtered.append(pts)
    
    if len(filtered) < before_count:
        print(f"🧹 过滤掉 {before_count - len(filtered)} 个标注路径（角落小尺寸）")
    
    all_points = filtered

    # 归一化坐标
    all_x = [p[0] for pts in all_points for p in pts]
    all_y = [p[1] for pts in all_points for p in pts]
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)
    range_x = max_x - min_x or 1
    range_y = max_y - min_y or 1

    # 构建 stroke 数据
    strokes = []
    cumulative_t = 0
    for i, pts in enumerate(all_points):
        if len(pts) < 2:
            continue
        
        stroke_points = []
        for pi, (px, py) in enumerate(pts):
            nx = 0.05 + 0.90 * (px - min_x) / range_x
            ny = 0.05 + 0.90 * (py - min_y) / range_y
            t = pi * 8  # 8ms per sample
            stroke_points.append({"x": round(nx, 4), "y": round(ny, 4), "t": t})
        
        strokes.append({
            "id": i,
            "character": "",
            "points": stroke_points
        })

    result = {
        "version": "1.0",
        "name": name,
        "style": style,
        "brush": brush,
        "strokes": strokes
    }

    print(f"✅ 生成 {len(strokes)} 个笔画，共 {sum(len(s['points']) for s in strokes)} 个采样点")
    return result


def main():
    parser = argparse.ArgumentParser(description='SVG 路径 → 点阵坐标 转换')
    parser.add_argument('input', help='输入 SVG 文件路径')
    parser.add_argument('-o', '--output', default=None, help='输出 JSON 路径')
    parser.add_argument('--name', default='未命名', help='签名名称')
    parser.add_argument('--style', default='飘逸', help='签名风格')
    parser.add_argument('--brush', default='钢笔', help='笔触类型')

    args = parser.parse_args()

    result = svg_to_strokes(args.input, args.name, args.style, args.brush)
    if not result:
        sys.exit(1)

    output_path = args.output or args.input.replace('.svg', '_strokes.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"💾 已保存: {output_path}")


if __name__ == '__main__':
    main()
