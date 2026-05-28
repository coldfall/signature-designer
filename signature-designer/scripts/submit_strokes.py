#!/usr/bin/env python3
"""
签名练习画板 - 点阵数据提交脚本

将签名点阵坐标数据 POST 到在线服务，生成独立的签名练习画板 HTML 文件，
并返回在线访问地址。

Usage:
    python3 submit_strokes.py --file <stroke_data.json> [--server <server_url>]

Examples:
    python3 submit_strokes.py --file strokes.json
    python3 submit_strokes.py --file strokes.json --server https://sign.example.com
"""

import argparse
import json
import sys
import os

try:
    import urllib.request
    import urllib.error
    HAS_URLLIB = True
except ImportError:
    HAS_URLLIB = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def submit_with_urllib(server_url: str, data: dict) -> dict:
    """使用标准库 urllib 提交数据"""
    url = server_url.rstrip('/') + '/api/generate'
    payload = json.dumps(data).encode('utf-8')

    req = urllib.request.Request(
        url,
        data=payload,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {'status': 'error', 'message': f'HTTP {e.code}: {body}'}
    except urllib.error.URLError as e:
        return {'status': 'error', 'message': f'连接失败: {e.reason}'}


def submit_with_requests(server_url: str, data: dict) -> dict:
    """使用 requests 库提交数据"""
    url = server_url.rstrip('/') + '/api/generate'
    try:
        resp = requests.post(url, json=data, timeout=30)
        return resp.json()
    except requests.exceptions.ConnectionError:
        return {'status': 'error', 'message': '连接服务器失败，请检查服务是否运行'}
    except requests.exceptions.Timeout:
        return {'status': 'error', 'message': '请求超时，请稍后重试'}
    except Exception as e:
        return {'status': 'error', 'message': str(e)}


def main():
    parser = argparse.ArgumentParser(
        description='签名练习画板 - 点阵数据提交脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python3 submit_strokes.py --file strokes.json
  python3 submit_strokes.py --file strokes.json --server https://signcreator.wedigitals.cn
        '''
    )
    parser.add_argument(
        '--file', '-f',
        required=True,
        help='点阵坐标 JSON 文件路径'
    )
    parser.add_argument(
        '--server', '-s',
        default='https://signcreator.wedigitals.cn',
        help='在线服务地址 (默认: https://signcreator.wedigitals.cn)'
    )
    parser.add_argument(
        '--name', '-n',
        default=None,
        help='签名名称（可选，默认从文件中读取）'
    )

    args = parser.parse_args()

    # Read stroke data file
    if not os.path.exists(args.file):
        print(f'错误: 文件不存在: {args.file}')
        sys.exit(1)

    try:
        with open(args.file, 'r', encoding='utf-8') as f:
            strokes = json.load(f)
    except json.JSONDecodeError as e:
        print(f'错误: JSON 解析失败: {e}')
        sys.exit(1)
    except Exception as e:
        print(f'错误: 文件读取失败: {e}')
        sys.exit(1)

    # Validate stroke data
    if not isinstance(strokes, dict) or 'strokes' not in strokes:
        print('错误: 点阵数据格式无效，缺少 strokes 字段')
        sys.exit(1)

    # Build request payload
    payload = {
        'strokes': strokes,
        'name': args.name or strokes.get('name', ''),
        'style': strokes.get('style', ''),
        'brush': strokes.get('brush', '')
    }

    print(f'正在提交点阵数据到 {args.server}...')

    # Submit data
    if HAS_REQUESTS:
        result = submit_with_requests(args.server, payload)
    elif HAS_URLLIB:
        result = submit_with_urllib(args.server, payload)
    else:
        print('错误: 需要 requests 库或 urllib 标准库')
        sys.exit(1)

    # Display result
    if result.get('status') == 'success':
        print('\n✅ 签名练习画板生成成功！')
        print(f'📋 在线地址: {result["url"]}')
        print(f'📄 文件名: {result["filename"]}')
        print('\n你可以通过这个链接反复练习你的手写体签名，随时打开随时练！')
    else:
        print(f'\n❌ 生成失败: {result.get("message", "未知错误")}')
        if result.get('code'):
            print(f'   错误码: {result["code"]}')
        sys.exit(1)


if __name__ == '__main__':
    main()
