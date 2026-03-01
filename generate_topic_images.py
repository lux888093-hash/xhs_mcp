#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
为热点话题生成精美主题图片
"""

from PIL import Image, ImageDraw, ImageFont
import textwrap
from pathlib import Path


def create_gradient_background(width, height, color1, color2):
    """创建渐变背景"""
    image = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(image)

    for y in range(height):
        ratio = y / height
        r = int(color1[0] * (1 - ratio) + color2[0] * ratio)
        g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
        b = int(color1[2] * (1 - ratio) + color2[2] * ratio)
        draw.rectangle([(0, y), (width, y + 1)], fill=(r, g, b))

    return image


def create_ai_tech_image():
    """AI技术革命 - 科技蓝渐变背景"""
    width, height = 1080, 1440

    # 深蓝到浅蓝渐变
    img = create_gradient_background(width, height, (15, 23, 42), (59, 130, 246))

    draw = ImageDraw.Draw(img)

    # 添加科技感网格线
    for i in range(0, width, 100):
        draw.line([(i, 0), (i, height)], fill=(255, 255, 255, 20), width=1)
    for i in range(0, height, 100):
        draw.line([(0, i), (width, i)], fill=(255, 255, 255, 20), width=1)

    # 尝试使用字体
    try:
        font_title = ImageFont.truetype("msyh.ttc", 90)
        font_desc = ImageFont.truetype("msyh.ttc", 45)
        font_tag = ImageFont.truetype("msyh.ttc", 40)
    except:
        font_title = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_tag = ImageFont.load_default()

    # 标题
    title = "AI技术革命"
    if font_title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 250), title, fill='#FFFFFF', font=font_title)
    else:
        draw.text((width//2 - 200, 250), title, fill='#FFFFFF')

    # 描述
    desc = "人工智能正在改变各行各业"
    if font_desc:
        bbox = draw.textbbox((0, 0), desc, font=font_desc)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 450), desc, fill='#E0E7FF', font=font_desc)

    # 副标题
    sub = "从医疗到教育 AI赋能一切"
    if font_tag:
        bbox = draw.textbbox((0, 0), sub, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 520), sub, fill='#C7D2FE', font=font_tag)

    # 底部标签
    tags = "#人工智能 #科技前沿 #AI应用"
    if font_tag:
        bbox = draw.textbbox((0, 0), tags, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 200), tags, fill='#93C5FD', font=font_tag)

    # 装饰框
    draw.rectangle([(80, 180), (width-80, 650)], outline='#3B82F6', width=8)

    output_path = "temp_images/topic1_ai_tech.jpg"
    img.save(output_path, 'JPEG', quality=95)
    print(f"已生成: {output_path}")
    return output_path


def create_spring_fashion_image():
    """春日穿搭分享 - 粉色渐变"""
    width, height = 1080, 1440

    # 粉色渐变
    img = create_gradient_background(width, height, (255, 182, 193), (255, 218, 223))

    draw = ImageDraw.Draw(img)

    # 添加樱花装饰圆圈
    for i in range(20):
        x = (i * 137) % width
        y = (i * 89) % (height - 300) + 150
        r = (i * 7) % 30 + 10
        draw.ellipse([(x-r, y-r), (x+r, y+r)], fill=(255, 255, 255, 80))

    try:
        font_title = ImageFont.truetype("msyh.ttc", 90)
        font_desc = ImageFont.truetype("msyh.ttc", 45)
        font_tag = ImageFont.truetype("msyh.ttc", 40)
    except:
        font_title = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_tag = ImageFont.load_default()

    # 标题
    title = "春日穿搭分享"
    if font_title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 250), title, fill='#831843', font=font_title)
    else:
        draw.text((width//2 - 200, 250), title, fill='#831843')

    # 描述
    desc = "2026年春季流行趋势"
    if font_desc:
        bbox = draw.textbbox((0, 0), desc, font=font_desc)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 450), desc, fill='#9D174D', font=font_desc)

    sub = "舒适与时尚并存"
    if font_tag:
        bbox = draw.textbbox((0, 0), sub, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 520), sub, fill='#BE185D', font=font_tag)

    # 底部标签
    tags = "#穿搭分享 #春季时尚 #日常穿搭"
    if font_tag:
        bbox = draw.textbbox((0, 0), tags, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 200), tags, fill='#EC4899', font=font_tag)

    # 装饰框
    draw.rectangle([(80, 180), (width-80, 650)], outline='#F472B6', width=8)

    output_path = "temp_images/topic2_spring_fashion.jpg"
    img.save(output_path, 'JPEG', quality=95)
    print(f"已生成: {output_path}")
    return output_path


def create_healthy_life_image():
    """健康生活新方式 - 绿色渐变"""
    width, height = 1080, 1440

    # 绿色渐变
    img = create_gradient_background(width, height, (34, 197, 94), (134, 239, 172))

    draw = ImageDraw.Draw(img)

    # 添加叶子装饰
    for i in range(15):
        x = (i * 151) % width
        y = (i * 97) % (height - 400) + 200
        draw.ellipse([(x, y), (x+60, y+80)], fill=(255, 255, 255, 60))

    try:
        font_title = ImageFont.truetype("msyh.ttc", 90)
        font_desc = ImageFont.truetype("msyh.ttc", 45)
        font_tag = ImageFont.truetype("msyh.ttc", 40)
    except:
        font_title = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_tag = ImageFont.load_default()

    # 标题
    title = "健康生活新方式"
    if font_title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 250), title, fill='#FFFFFF', font=font_title)
    else:
        draw.text((width//2 - 250, 250), title, fill='#FFFFFF')

    # 描述
    desc = "现代人如何在工作与生活中"
    if font_desc:
        bbox = draw.textbbox((0, 0), desc, font=font_desc)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 450), desc, fill='#ECFDF5', font=font_desc)

    sub = "找到平衡点"
    if font_tag:
        bbox = draw.textbbox((0, 0), sub, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 520), sub, fill='#D1FAE5', font=font_tag)

    # 底部标签
    tags = "#健康生活 #工作生活平衡 #养生"
    if font_tag:
        bbox = draw.textbbox((0, 0), tags, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 200), tags, fill='#6EE7B7', font=font_tag)

    # 装饰框
    draw.rectangle([(80, 180), (width-80, 650)], outline='#10B981', width=8)

    output_path = "temp_images/topic3_healthy_life.jpg"
    img.save(output_path, 'JPEG', quality=95)
    print(f"已生成: {output_path}")
    return output_path


def create_digital_nomad_image():
    """数字游民指南 - 紫色渐变"""
    width, height = 1080, 1440

    # 紫色渐变
    img = create_gradient_background(width, height, (139, 92, 246), (192, 132, 252))

    draw = ImageDraw.Draw(img)

    # 添加装饰元素
    for i in range(12):
        x = (i * 167) % width
        y = (i * 113) % (height - 400) + 200
        draw.rectangle([(x, y), (x+40, y+40)], fill=(255, 255, 255, 50), outline=(255, 255, 255, 100))

    try:
        font_title = ImageFont.truetype("msyh.ttc", 90)
        font_desc = ImageFont.truetype("msyh.ttc", 45)
        font_tag = ImageFont.truetype("msyh.ttc", 40)
    except:
        font_title = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_tag = ImageFont.load_default()

    # 标题
    title = "数字游民指南"
    if font_title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 250), title, fill='#FFFFFF', font=font_title)
    else:
        draw.text((width//2 - 200, 250), title, fill='#FFFFFF')

    # 描述
    desc = "远程工作新趋势"
    if font_desc:
        bbox = draw.textbbox((0, 0), desc, font=font_desc)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 450), desc, fill='#EDE9FE', font=font_desc)

    sub = "边旅行边工作成为可能"
    if font_tag:
        bbox = draw.textbbox((0, 0), sub, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 520), sub, fill='#DDD6FE', font=font_tag)

    # 底部标签
    tags = "#数字游民 #远程办公 #自由职业"
    if font_tag:
        bbox = draw.textbbox((0, 0), tags, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 200), tags, fill='#A78BFA', font=font_tag)

    # 装饰框
    draw.rectangle([(80, 180), (width-80, 650)], outline='#8B5CF6', width=8)

    output_path = "temp_images/topic4_digital_nomad.jpg"
    img.save(output_path, 'JPEG', quality=95)
    print(f"已生成: {output_path}")
    return output_path


def create_sustainable_life_image():
    """可持续生活 - 大地色渐变"""
    width, height = 1080, 1440

    # 大地色渐变
    img = create_gradient_background(width, height, (120, 113, 108), (214, 211, 209))

    draw = ImageDraw.Draw(img)

    # 添加自然元素装饰
    for i in range(18):
        x = (i * 121) % width
        y = (i * 87) % (height - 400) + 200
        draw.ellipse([(x, y), (x+50, y+50)], fill=(255, 255, 255, 40))

    try:
        font_title = ImageFont.truetype("msyh.ttc", 90)
        font_desc = ImageFont.truetype("msyh.ttc", 45)
        font_tag = ImageFont.truetype("msyh.ttc", 40)
    except:
        font_title = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_tag = ImageFont.load_default()

    # 标题
    title = "可持续生活"
    if font_title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 250), title, fill='#FFFFFF', font=font_title)
    else:
        draw.text((width//2 - 200, 250), title, fill='#FFFFFF')

    # 描述
    desc = "环保意识觉醒"
    if font_desc:
        bbox = draw.textbbox((0, 0), desc, font=font_desc)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 450), desc, fill='#F5F5F4', font=font_desc)

    sub = "低碳生活从点滴做起"
    if font_tag:
        bbox = draw.textbbox((0, 0), sub, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, 520), sub, fill='#E7E5E4', font=font_tag)

    # 底部标签
    tags = "#环保 #可持续生活 #低碳"
    if font_tag:
        bbox = draw.textbbox((0, 0), tags, font=font_tag)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, height - 200), tags, fill='#A8A29E', font=font_tag)

    # 装饰框
    draw.rectangle([(80, 180), (width-80, 650)], outline='#78716C', width=8)

    output_path = "temp_images/topic5_sustainable_life.jpg"
    img.save(output_path, 'JPEG', quality=95)
    print(f"已生成: {output_path}")
    return output_path


def main():
    """生成所有话题图片"""
    print("\n" + "="*60)
    print("开始生成所有热点话题的精美图片...")
    print("="*60 + "\n")

    # 确保目录存在
    Path("temp_images").mkdir(parents=True, exist_ok=True)

    # 生成所有图片
    images = [
        create_ai_tech_image(),
        create_spring_fashion_image(),
        create_healthy_life_image(),
        create_digital_nomad_image(),
        create_sustainable_life_image()
    ]

    print("\n" + "="*60)
    print(f"成功生成 {len(images)} 张话题图片!")
    print("="*60)

    return images


if __name__ == "__main__":
    main()
