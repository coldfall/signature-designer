#!/usr/bin/env python3
"""生成签名书写视频"""
import subprocess
import sys
import os

SKILL_DIR = "/Applications/CodeBuddy CN.app/Contents/Resources/app/extensions/genie/out/extension/builtin/buddy-multimodal-generation"
SCRIPT = os.path.join(SKILL_DIR, "scripts/buddy-cloud.py")
TOKEN = os.environ.get("BUDDY_TOKEN", "")

def generate_video(prompt):
    """生成视频"""
    if not TOKEN:
        print("错误: 未设置 BUDDY_TOKEN 环境变量", file=sys.stderr)
        sys.exit(1)
    
    env = os.environ.copy()
    cmd = [sys.executable, SCRIPT, 'video', prompt, '--token', TOKEN]
    
    print(f"正在生成视频...")
    result = subprocess.run(cmd, capture_output=False, text=True, env=env)

if __name__ == '__main__':
    prompt = "一支细钢笔在纯白纸上手写中文艺术签名'周长兴'三个字，可爱圆润风格，特写镜头聚焦钢笔尖和笔画，慢速展示每一笔的起笔运笔收笔过程，线条纤细流畅，钢笔笔触清晰可见，完成后定格展示完整签名"
    generate_video(prompt)
