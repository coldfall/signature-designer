#!/usr/bin/env python3
"""
本地渲染签名：根据笔画轨迹坐标生成签名图片和视频
"""

import json
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os

def render_signature_image(strokes_data, output_path, size=(1536, 1024), bg_color=(255,255,255), line_color=(0,0,0), line_width=3):
    """
    根据笔画轨迹坐标渲染签名图片（使用PIL）
    
    Args:
        strokes_data: 包含strokes列表的字典
        output_path: 输出图片路径
        size: 图片尺寸 (width, height)
        bg_color: 背景色 (R,G,B)
        line_color: 线条颜色 (R,G,B)
        line_width: 线条宽度
    """
    # 创建空白图片
    img = Image.new('RGB', size, bg_color)
    draw = ImageDraw.Draw(img)
    
    # 绘制每个笔画
    for stroke in strokes_data['strokes']:
        points = stroke['points']
        # 将归一化坐标转换为实际像素坐标
        pixel_points = [(int(p[0] * size[0]), int(p[1] * size[1])) for p in points]
        
        # 绘制线条
        if len(pixel_points) > 1:
            # 使用曲线插值让线条更平滑
            for i in range(len(pixel_points) - 1):
                draw.line([pixel_points[i], pixel_points[i+1]], fill=line_color, width=line_width)
        
        # 在点的位置上画小圆点（模拟笔触）
        for px, py in pixel_points:
            r = line_width // 2 + 1
            draw.ellipse([px-r, py-r, px+r, py+r], fill=line_color)
    
    # 保存图片
    img.save(output_path)
    print(f'✅ 签名图片已保存: {output_path}')
    return output_path

def render_signature_video(strokes_data, output_path, size=(1920, 1080), fps=30, bg_color=(255,255,255), line_color=(0,0,0), line_width=3):
    """
    根据笔画轨迹坐标渲染签名视频（使用OpenCV）
    
    Args:
        strokes_data: 包含strokes列表的字典
        output_path: 输出视频路径
        size: 视频尺寸 (width, height)
        fps: 帧率
        bg_color: 背景色 (R,G,B)
        line_color: 线条颜色 (R,G,B)
        line_width: 线条宽度
    """
    # 初始化视频写入器
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, size)
    
    # 创建空白帧
    frame = np.full((size[1], size[0], 3), bg_color, dtype=np.uint8)
    
    # 计算总帧数
    total_strokes = len(strokes_data['strokes'])
    frames_per_stroke = fps // 2  # 每个笔画约0.5秒
    total_frames = total_strokes * frames_per_stroke
    
    # 逐帧绘制
    current_stroke = 0
    for frame_idx in range(total_frames):
        # 复制上一帧
        if frame_idx > 0:
            frame = prev_frame.copy()
        else:
            frame = np.full((size[1], size[0], 3), bg_color, dtype=np.uint8)
        
        # 绘制已完成的所有笔画
        for i in range(min(current_stroke, total_strokes)):
            stroke = strokes_data['strokes'][i]
            points = stroke['points']
            pixel_points = [(int(p[0] * size[0]), int(p[1] * size[1])) for p in points]
            
            # 绘制线条
            for j in range(len(pixel_points) - 1):
                cv2.line(frame, pixel_points[j], pixel_points[j+1], line_color, line_width)
            
            # 绘制点
            for px, py in pixel_points:
                cv2.circle(frame, (px, py), line_width//2 + 1, line_color, -1)
        
        # 绘制当前笔画（部分）
        if current_stroke < total_strokes:
            stroke = strokes_data['strokes'][current_stroke]
            points = stroke['points']
            pixel_points = [(int(p[0] * size[0]), int(p[1] * size[1])) for p in points]
            
            # 计算当前笔画的完成比例
            stroke_progress = (frame_idx % frames_per_stroke) / frames_per_stroke
            num_points_to_draw = max(2, int(len(pixel_points) * stroke_progress))
            
            # 绘制部分线条
            for j in range(num_points_to_draw - 1):
                cv2.line(frame, pixel_points[j], pixel_points[j+1], line_color, line_width)
            
            # 绘制已完成的点的圆点
            for j in range(num_points_to_draw):
                px, py = pixel_points[j]
                cv2.circle(frame, (px, py), line_width//2 + 1, line_color, -1)
        
        # 写入帧
        out.write(frame)
        prev_frame = frame.copy()
        
        # 更新当前笔画
        if frame_idx % frames_per_stroke == 0 and frame_idx > 0:
            current_stroke += 1
    
    # 释放视频写入器
    out.release()
    print(f'✅ 签名视频已保存: {output_path}')
    return output_path

def create_preview_image(hd_image_path, output_path, watermark='【方案一】', scale=0.67):
    """
    从高清图创建预览图（缩小+加水印）
    
    Args:
        hd_image_path: 高清图路径
        output_path: 预览图路径
        watermark: 水印文字
        scale: 缩放比例
    """
    # 读取高清图
    img = Image.open(hd_image_path)
    
    # 缩小
    w, h = img.size
    new_size = (int(w * scale), int(h * scale))
    img_preview = img.resize(new_size, Image.LANCZOS)
    
    # 添加水印
    draw = ImageDraw.Draw(img_preview)
    try:
        font = ImageFont.truetype('/System/Library/Fonts/PingFang.ttc', 40)
    except:
        font = ImageFont.load_default()
    
    draw.text((20, 20), watermark, fill='red', font=font)
    
    # 保存预览图
    img_preview.save(output_path)
    print(f'✅ 预览图已保存: {output_path}')
    return output_path

def generate_strokes_from_description(name, style, brush):
    """
    根据描述生成笔画轨迹坐标（示例函数，实际需要调用LLM）
    
    Args:
        name: 名字
        style: 风格（飘逸/沉稳/可爱/娟秀）
        brush: 笔触（钢笔/毛笔）
    
    Returns:
        strokes_data: 笔画轨迹坐标字典
    """
    # 这里只是示例，实际需要调用LLM生成
    # 示例：为"周长兴"生成简单的笔画轨迹
    if name == "周长兴":
        strokes_data = {
            "name": name,
            "style": style,
            "brush": brush,
            "strokes": [
                {"stroke": 1, "char": "周", "type": "撇", "points": [[0.05,0.20],[0.08,0.35],[0.10,0.50],[0.08,0.65],[0.05,0.80]]},
                {"stroke": 2, "char": "周", "type": "横折钩", "points": [[0.15,0.25],[0.35,0.25],[0.35,0.75],[0.30,0.85]]},
                {"stroke": 3, "char": "周", "type": "内部横", "points": [[0.18,0.45],[0.32,0.45]]},
                {"stroke": 4, "char": "周", "type": "内部竖", "points": [[0.25,0.35],[0.25,0.65]]},
                {"stroke": 5, "char": "长", "type": "撇", "points": [[0.45,0.20],[0.42,0.50],[0.44,0.80]]},
                {"stroke": 6, "char": "长", "type": "横", "points": [[0.40,0.55],[0.65,0.55]]},
                {"stroke": 7, "char": "长", "type": "竖提", "points": [[0.55,0.55],[0.55,0.85],[0.65,0.85]]},
                {"stroke": 8, "char": "长", "type": "捺", "points": [[0.58,0.60],[0.75,0.45],[0.85,0.40]]},
                {"stroke": 9, "char": "兴", "type": "点", "points": [[0.75,0.15],[0.78,0.25]]},
                {"stroke": 10, "char": "兴", "type": "撇", "points": [[0.85,0.15],[0.82,0.35]]},
                {"stroke": 11, "char": "兴", "type": "横", "points": [[0.72,0.45],[0.92,0.45]]},
                {"stroke": 12, "char": "兴", "type": "左右点", "points": [[0.78,0.55],[0.82,0.70],[0.86,0.55],[0.90,0.70]]},
                {"stroke": 13, "char": "兴", "type": "竖折", "points": [[0.82,0.75],[0.82,0.90],[0.90,0.90]]}
            ]
        }
        return strokes_data
    else:
        # 对于其他名字，返回空数据
        return {"name": name, "style": style, "brush": brush, "strokes": []}

if __name__ == '__main__':
    # 测试
    print('正在测试本地渲染...')
    
    # 1. 生成笔画轨迹坐标（示例）
    strokes_data = generate_strokes_from_description("周长兴", "飘逸", "钢笔")
    
    # 2. 渲染高清签名图
    hd_path = '/Users/apple/Desktop/Products/codebuddy/handsigncreator/generated-images/test_hd_final.png'
    render_signature_image(strokes_data, hd_path, size=(1536, 1024), line_width=3)
    
    # 3. 创建预览图
    preview_path = '/Users/apple/Desktop/Products/codebuddy/handsigncreator/generated-images/test_preview_final.png'
    create_preview_image(hd_path, preview_path, watermark='【方案一】', scale=0.67)
    
    # 4. 渲染视频
    video_path = '/Users/apple/Desktop/Products/codebuddy/handsigncreator/generated-images/test_video_final.mp4'
    render_signature_video(strokes_data, video_path, size=(1920, 1080), fps=30, line_width=3)
    
    print('\n✅ 测试完成！')
    print(f'   高清图: {hd_path}')
    print(f'   预览图: {preview_path}')
    print(f'   视频: {video_path}')
