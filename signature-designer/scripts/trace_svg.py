#!/usr/bin/env python3
"""
签名位图 → SVG 矢量图 转换脚本
调用服务器 /api/trace 接口，使用 potrace 将黑白位图转换为 SVG

用法:
  python3 trace_svg.py <input.png> --server https://signcreator.wedigitals.cn
  python3 trace_svg.py <input.png> --server http://localhost:3000 --output out.svg
"""

import argparse
import base64
import os
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET


def parse_svg_path_data(d_str: str):
    """Extract all coordinates from an SVG path d string."""
    coords = []
    parts = re.split(r'[\s,]+', d_str)
    for p in parts:
        if not p or p[0].isalpha():
            continue
        try:
            coords.append(float(p))
        except ValueError:
            continue
    return coords


def apply_transform(x, y, has_transform, tx, ty, sx, sy):
    """Apply SVG transform to a point."""
    if has_transform:
        new_x = sx * x + tx
        new_y = sy * y + ty
        return new_x, new_y
    return x, y


def tight_viewbox(svg_content: str, padding_percent: float = 0.05) -> str:
    """
    Recalculate SVG viewBox to tightly fit the actual path content.
    Prevents content from being cut off or misaligned.
    """
    try:
        root = ET.fromstring(svg_content)
        ns = root.tag[1:].split('}')[0] if '}' in root.tag else ''
        ns_dict = {'svg': ns} if ns else {}

        # Find viewBox
        vb_str = root.get('viewBox', '0 0 100 100')
        vb_parts = [float(x) for x in vb_str.split()]
        orig_w, orig_h = vb_parts[2], vb_parts[3] if len(vb_parts) >= 4 else (100, 100)

        # Extract transform from <g>
        transform = None
        tx, ty, sx, sy = 0, 0, 1, 1
        g_elem = root.find('.//{http://www.w3.org/2000/svg}g') or root.find('.//g')
        if g_elem is not None:
            tr_str = g_elem.get('transform', '')
            tr = re.search(r'translate\(([^)]+)\)', tr_str)
            sc = re.search(r'scale\(([^)]+)\)', tr_str)
            if sc:
                sx, sy = (float(x) for x in sc.group(1).split(','))
            if tr:
                tx, ty = (float(x) for x in tr.group(1).split(','))
            has_tf = bool(tr or sc)
        else:
            has_tf = False

        # Find all paths, compute bounding box
        paths = root.findall('.//{http://www.w3.org/2000/svg}path') or root.findall('.//path')
        all_x, all_y = [], []

        for path in paths[:50]:  # limit to first 50 paths for performance
            d = path.get('d', '')
            coords = parse_svg_path_data(d)
            for i in range(0, len(coords) - len(coords) % 2, 2):
                if i + 1 < len(coords):
                    cx, cy = apply_transform(coords[i], coords[i + 1], has_tf, tx, ty, sx, sy)
                    all_x.append(cx)
                    all_y.append(cy)

        if not all_x:
            return svg_content

        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)
        content_w = max_x - min_x
        content_h = max_y - min_y

        pad_x = content_w * padding_percent
        pad_y = content_h * padding_percent

        new_vb = f"{max(0, min_x - pad_x):.1f} {max(0, min_y - pad_y):.1f} {content_w + 2 * pad_x:.1f} {content_h + 2 * pad_y:.1f}"

        svg_content = re.sub(r'viewBox="[^"]*"', f'viewBox="{new_vb}"', svg_content)
        print(f"📐 自动裁剪 viewBox: {new_vb}")
        return svg_content

    except Exception as e:
        print(f"⚠️ viewBox 裁剪失败，保留原始: {e}")
        return svg_content


def trace_to_svg(
    image_path: str,
    server_url: str = "https://signcreator.wedigitals.cn",
    output_path: str = None,
    viewbox: str = "",
    save_on_server: bool = False,
    tight: bool = True,
) -> str | None:
    """
    调用 /api/trace 接口将位图转为 SVG
    
    Args:
        image_path: 输入图片路径 (PNG/JPG)
        server_url: 服务器地址 (含协议)
        output_path: 输出 SVG 路径（默认同目录下 .svg）
        viewbox: SVG viewBox 参数
        save_on_server: 是否在服务器上保存 SVG 文件
    
    Returns:
        SVG 字符串内容（成功时），None（失败时）
    """
    
    # 验证输入文件
    if not os.path.exists(image_path):
        print(f"❌ 文件不存在: {image_path}")
        return None
    
    # 默认输出路径
    if output_path is None:
        p = Path(image_path)
        output_path = str(p.with_suffix('.svg'))
    
    # 读取图片并 base64 编码
    with open(image_path, 'rb') as f:
        img_data = f.read()
    
    b64_data = base64.b64encode(img_data).decode('utf-8')
    
    # 构造请求 URL
    url = f"{server_url.rstrip('/')}/api/trace"
    
    # 构造请求体
    payload = {
        "image": f"data:image/png;base64,{b64_data}",
        "viewBox": viewbox,
        "save": "true" if save_on_server else "false",
    }
    
    print(f"🔄 正在调用 /api/trace...")
    print(f"   服务器: {url}")
    print(f"   图片: {image_path} ({len(img_data)//1024}KB)")
    
    try:
        import requests
        
        resp = requests.post(url, json=payload, timeout=30)
        
        if resp.status_code != 200:
            print(f"❌ HTTP {resp.status_code}: {resp.text}")
            return None
        
        result = resp.json()
        
        if result.get('status') != 'success':
            print(f"❌ 服务端错误: {result.get('message', '未知错误')}")
            return None
        
        svg_content = result.get('svg')
        if not svg_content or len(svg_content) < 50:
            print("⚠️ SVG 内容为空或过短")
            return None

        # 自动裁剪 viewBox 到实际内容区域
        if tight:
            svg_content = tight_viewbox(svg_content)

        # 保存到本地
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(svg_content)
        
        print(f"✅ SVG 已生成: {output_path} ({len(svg_content)} 字符)")
        
        if result.get('saved_url'):
            print(f"   服务器地址: {result['saved_url']}")
        
        return svg_content
        
    except ImportError:
        print("⚠️ requests 库未安装，尝试使用 urllib...")
        import urllib.request
        import urllib.error
        import json as _json
        
        data = _json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
        
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                result = _json.loads(r.read().decode('utf-8'))
            
            if result.get('status') != 'success':
                print(f"❌ 服务端错误: {result.get('message', '未知错误')}")
                return None
            
            svg_content = result['svg']

            # 自动裁剪 viewBox
            if tight:
                svg_content = tight_viewbox(svg_content)

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(svg_content)
            
            print(f"✅ SVG 已生成: {output_path} ({len(svg_content)} 字符)")
            return svg_content
            
        except urllib.error.URLError as e:
            print(f"❌ 连接失败: {e.reason}")
            return None
            
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(
        description='签名位图 → SVG 矢量图 转换脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python3 trace_svg.py signature_方案一.png
  python3 trace_svg.py signature_方案一.png --server http://localhost:3000
  python3 trace_svg.py signature.png -o output.svg --viewbox "0 0 800 300" --save
        '''
    )
    
    parser.add_argument('input', help='输入位图文件路径 (PNG/JPG)')
    parser.add_argument('-o', '--output', default=None, help='输出 SVG 路径（默认同目录下 .svg）')
    parser.add_argument('-s', '--server', default='https://signcreator.wedigitals.cn',
                        help='服务器地址 (默认: https://signcreator.wedigitals.cn)')
    parser.add_argument('--viewbox', default='',
                        help='SVG viewBox (默认: 不强制覆盖，保留 potrace 原始尺寸)')
    parser.add_argument('--tight', action='store_true', default=True,
                        help='自动裁剪 viewBox 到内容区域 (默认开启)')
    parser.add_argument('--no-tight', dest='tight', action='store_false',
                        help='不裁剪 viewBox，保留 potrace 原始尺寸')
    parser.add_argument('--save', action='store_true',
                        help='同时将 SVG 保存到服务器 signpad 目录')
    
    args = parser.parse_args()
    
    result = trace_to_svg(
        image_path=args.input,
        server_url=args.server,
        output_path=args.output,
        viewbox=args.viewbox,
        save_on_server=args.save,
        tight=args.tight,
    )
    
    if result is None:
        sys.exit(1)


if __name__ == '__main__':
    main()
