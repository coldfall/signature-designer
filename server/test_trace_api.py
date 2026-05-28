#!/usr/bin/env python3
"""
测试 /api/trace 接口
前置：服务器已启动（node dist/index.js 或 pm2 启动）
用法：
  python3 test_trace_api.py                    # 测试本地服务
  python3 test_trace_api.py --url https://signcreator.wedigitals.cn/api/trace --file test.png
"""

import argparse
import base64
import json
import os
import sys

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False
    import urllib.request
    import urllib.error

def test_trace(server_url: str, image_path: str):
    """测试 /api/trace 接口"""
    
    if not os.path.exists(image_path):
        print(f"❌ 测试图片不存在: {image_path}")
        print(f"   请准备一张黑白签名 PNG 图片，或生成一张测试图")
        # 尝试生成一张简单测试图
        try:
            from PIL import Image, ImageDraw
            img = Image.new('RGB', (600, 200), 'white')
            draw = ImageDraw.Draw(img)
            draw.text((50, 50), 'Test', fill='black')
            image_path = '/tmp/test_signature.png'
            img.save(image_path)
            print(f"✅ 已生成测试图片: {image_path}")
        except:
            sys.exit(1)
    
    url = server_url.rstrip('/') + '/api/trace'
    
    print(f"\n{'='*50}")
    print(f"测试 /api/trace")
    print(f"  服务器: {url}")
    print(f"  图片: {image_path}")
    print(f"{'='*50}\n")
    
    # 方式一：form-data 上传
    print("【方式一】form-data 上传文件...")
    try:
        if HAS_REQUESTS:
            with open(image_path, 'rb') as f:
                files = {'image': (os.path.basename(image_path), f, 'image/png')}
                data = {'viewBox': '0 0 900 350', 'save': 'true'}
                resp = requests.post(url, files=files, data=data, timeout=30)
            print(f"   状态码: {resp.status_code}")
            print(f"   返回: {json.dumps(resp.json(), ensure_ascii=False, indent=2)[:500]}")
        else:
            # urllib 方式（较复杂，省略）
            print("   请安装 requests 库: pip3 install requests")
    except Exception as e:
        print(f"   ❌ 失败: {e}")
    
    print()
    
    # 方式二：JSON base64
    print("【方式二】JSON base64 上传...")
    try:
        with open(image_path, 'rb') as f:
            img_b64 = base64.b64encode(f.read()).decode('utf-8')
        
        payload = {
            'image': f'data:image/png;base64,{img_b64}',
            'viewBox': '0 0 900 350',
            'save': False
        }
        
        if HAS_REQUESTS:
            resp = requests.post(url, json=payload, timeout=30)
            print(f"   状态码: {resp.status_code}")
            result = resp.json()
            print(f"   status: {result.get('status')}")
            if result.get('status') == 'success':
                svg = result.get('svg', '')
                print(f"   SVG 长度: {len(svg)} 字符")
                print(f"   SVG 前 200 字符: {svg[:200]}")
            else:
                print(f"   错误: {result.get('message')}")
        else:
            print("   请安装 requests 库: pip3 install requests")
    except Exception as e:
        print(f"   ❌ 失败: {e}")
    
    print(f"\n{'='*50}")
    print("测试完成")
    print(f"{'='*50}")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='测试 /api/trace 接口')
    parser.add_argument('--url', default='http://localhost:3000/api/trace',
                        help='服务器 URL (默认 http://localhost:3000/api/trace)')
    parser.add_argument('--file', default='/tmp/test_signature.png',
                        help='测试图片路径 (默认 /tmp/test_signature.png)')
    args = parser.parse_args()
    
    test_trace(args.url, args.file)
