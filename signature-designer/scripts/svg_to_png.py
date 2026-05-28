#!/usr/bin/env python3
"""
SVG 转 PNG 转换脚本
使用 Playwright 无头浏览器渲染 SVG 为高清 PNG
用法: python3 svg_to_png.py <input.svg> <output.png> [--width 2400] [--height 900]
"""

import argparse
import os
import sys
import subprocess

def ensure_playwright():
    """确保 playwright 已安装"""
    try:
        import playwright
        return True
    except ImportError:
        print("⚠️ playwright 未安装，正在安装...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'playwright', '-q'])
        subprocess.check_call([sys.executable, '-m', 'playwright', 'install', 'chromium'])
        print("✅ playwright 安装完成")
        return True

def svg_to_png(svg_path: str, png_path: str, width: int = 2400, height: int = 900):
    """将 SVG 文件渲染为 PNG"""
    ensure_playwright()
    
    from playwright.sync_api import sync_playwright
    
    # 读取 SVG 内容
    with open(svg_path, 'r', encoding='utf-8') as f:
        svg_content = f.read()
    
    # 替换 viewBox 和尺寸以适应输出
    import re
    # 移除原有 width/height，设置为渲染尺寸
    svg_content = re.sub(r'width="[^"]*"', f'width="{width}"', svg_content)
    svg_content = re.sub(r'height="[^"]*"', f'height="{height}"', svg_content)
    
    # 构建 HTML
    html = f'''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    * {{ margin: 0; padding: 0; }}
    body {{ background: white; display: flex; justify-content: center; align-items: center; }}
    svg {{ background: white; }}
  </style>
</head>
<body>
{svg_content}
</body>
</html>'''
    
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': width, 'height': height})
        page.set_content(html)
        page.wait_for_timeout(300)
        
        # 截取 SVG 元素
        svg_elem = page.locator('svg')
        svg_elem.screenshot(path=png_path)
        browser.close()
    
    print(f"✅ SVG → PNG 转换完成: {png_path} ({width}x{height})")
    return png_path

def main():
    parser = argparse.ArgumentParser(description='SVG 转 PNG 转换脚本')
    parser.add_argument('input', help='输入 SVG 文件路径')
    parser.add_argument('output', help='输出 PNG 文件路径')
    parser.add_argument('--width', type=int, default=2400, help='输出宽度 (默认 2400)')
    parser.add_argument('--height', type=int, default=900, help='输出高度 (默认 900)')
    parser.add_argument('--preview', action='store_true', help='生成预览图 (缩小到 1024x384 + 水印)')
    parser.add_argument('--watermark', type=str, default='', help='预览图水印文字')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"❌ 文件不存在: {args.input}")
        sys.exit(1)
    
    # 确保输出目录存在
    os.makedirs(os.path.dirname(args.output) or '.', exist_ok=True)
    
    if args.preview:
        # 先生成高清图，再缩小+加水印
        tmp_hd = args.output.replace('.png', '_hd_tmp.png')
        svg_to_png(args.input, tmp_hd, args.width, args.height)
        
        # 缩小 + 水印
        from PIL import Image, ImageDraw, ImageFont
        img = Image.open(tmp_hd)
        preview_size = (1024, int(1024 * args.height / args.width))
        img_small = img.resize(preview_size, Image.LANCZOS)
        
        if args.watermark:
            draw = ImageDraw.Draw(img_small)
            try:
                font = ImageFont.truetype('/System/Library/Fonts/PingFang.ttc', 36)
            except:
                font = ImageFont.load_default()
            # 红色水印，左上角
            draw.text((20, 20), args.watermark, fill='red', font=font)
        
        img_small.save(args.output)
        print(f"✅ 预览图已生成: {args.output} ({preview_size[0]}x{preview_size[1]})")
        
        # 清理临时文件
        if os.path.exists(tmp_hd):
            os.remove(tmp_hd)
    else:
        svg_to_png(args.input, args.output, args.width, args.height)

if __name__ == '__main__':
    main()
