#!/usr/bin/env python3
"""
三层 Canvas 画板提交脚本
骨架笔画采样 → base64 编码 → 发送到服务端，生成刮刮卡练习画板。

用法:
  python3 submit_scratchpad.py <signature.png> --name "陈剑" --server https://signcreator.wedigitals.cn
"""
import argparse
import base64
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageOps

# 复用采样模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sample_strokes import sample_strokes as do_sample


def submit(
    image_path: str,
    server_url: str = "https://signcreator.wedigitals.cn",
    name: str = "签名练习",
    num_chars: int = 3,
    brush_radius: float = 0.025,
):
    """采样 + 提交到服务端"""

    # 1. 骨架笔画采样
    print("📐 采样中...")
    sample = do_sample(image_path, name=name)
    if not sample:
        print("❌ 采样失败")
        return None

    strokes = sample["strokes"]
    # 计算总点数
    total_pts = sum(len(s) for s in strokes)
    print(f"✅ 采样: {len(strokes)} 笔画, {total_pts} 点")

    # 2. 图片处理：反色 + 强制白底 + 缩放
    print("📦 编码图片...")
    img = Image.open(image_path).convert('L')
    arr = np.array(img)
    if np.mean(arr) < 128:
        img = ImageOps.invert(img)
        arr = np.array(img)
    arr[arr >= 200] = 255
    img = Image.fromarray(arr, mode='L')

    orig_w, orig_h = img.size
    if orig_w > 750:
        ratio = 750 / orig_w
        img = img.resize((750, int(orig_h * ratio)), Image.LANCZOS)
        orig_w, orig_h = img.size

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    b64 = base64.b64encode(buf.getvalue()).decode()

    # 3. 计算宽高比
    aspect = f"{orig_w} / {orig_h}"

    # 4. 提交
    url = f"{server_url.rstrip('/')}/api/generate"
    payload = {
        "signature_image": b64,
        "signature_name": name,
        "sample_strokes": strokes,
        "brush_radius": brush_radius,
        "aspect_ratio": aspect,
        "image_width": orig_w,
        "image_height": orig_h,
    }

    print(f"🔄 正在生成画板...")
    print(f"   服务器: {url}")
    print(f"   签名: {name} ({orig_w}x{orig_h})")
    print(f"   笔画: {len(strokes)} 个, 点数: {total_pts}")
    print(f"   图片: {len(b64)} 字符")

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
        print(f"✅ 画板生成成功！")
        print(f"📋 在线地址: {result['url']}")
        return result
    except ImportError:
        print("⚠️ requests 未安装，请安装: pip3 install requests")
        return None
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description='三层 Canvas 画板提交')
    parser.add_argument('image', help='签名图片路径 (PNG)')
    parser.add_argument('--name', default='签名练习', help='签名名称')
    parser.add_argument('--chars', type=int, default=3, help='汉字个数')
    parser.add_argument('--brush', type=float, default=0.018, help='笔触半径（占画布比例）')
    parser.add_argument('-s', '--server', default='https://signcreator.wedigitals.cn',
                        help='服务器地址')
    args = parser.parse_args()
    submit(args.image, args.server, args.name, args.chars, args.brush)


if __name__ == '__main__':
    main()
