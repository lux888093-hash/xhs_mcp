#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建AI主题的配图
"""
from PIL import Image, ImageDraw, ImageFont
import os

def create_ai_image(text, filename, bg_color):
    """创建AI主题图片"""
    # 图片尺寸（小红书推荐 1080x1440 或 1080x1080）
    width, height = 1080, 1080

    # 创建图片
    img = Image.new('RGB', (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # 尝试使用系统字体，如果失败则使用默认字体
    try:
        # Windows系统字体
        font_large = ImageFont.truetype("C:\\Windows\\Fonts\\msyh.ttc", 120)  # 微软雅黑
        font_small = ImageFont.truetype("C:\\Windows\\Fonts\\msyh.ttc", 50)
    except:
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # 绘制装饰元素（圆圈）
    draw.ellipse([100, 100, 300, 300], fill=(255, 255, 255, 50))
    draw.ellipse([780, 100, 980, 300], fill=(255, 255, 255, 50))
    draw.ellipse([100, 780, 300, 980], fill=(255, 255, 255, 50))

    # 绘制主标题
    # 计算文本位置（居中）
    bbox = draw.textbbox((0, 0), text, font=font_large)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    position = ((width - text_width) // 2, (height - text_height) // 2 - 50)

    # 绘制阴影
    draw.text((position[0]+3, position[1]+3), text, fill=(0, 0, 0, 100), font=font_large)
    # 绘制主文本
    draw.text(position, text, fill=(255, 255, 255), font=font_large)

    # 绘制副标题
    subtitle = "AI工具分享"
    bbox_sub = draw.textbbox((0, 0), subtitle, font=font_small)
    sub_width = bbox_sub[2] - bbox_sub[0]
    sub_position = ((width - sub_width) // 2, position[1] + 180)
    draw.text(sub_position, subtitle, fill=(200, 200, 200), font=font_small)

    # 保存图片
    img.save(filename, quality=95)
    print(f"✅ 已创建: {filename}")

# 创建输出目录
output_dir = "temp_images"
os.makedirs(output_dir, exist_ok=True)

# 创建3张不同配色的AI主题图片
create_ai_image("🤖 AI助手", f"{output_dir}/ai_image_1.jpg", "#667eea")
create_ai_image("🚀 AI工具", f"{output_dir}/ai_image_2.jpg", "#f093fb")
create_ai_image("✨ AI效率", f"{output_dir}/ai_image_3.jpg", "#4facfe")

print(f"\n✅ 图片创建完成！保存在 {output_dir} 目录")
