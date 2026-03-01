#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建测试图片
"""

from PIL import Image, ImageDraw, ImageFont
import textwrap
from pathlib import Path


def create_topic_image(topic_title, topic_desc, output_path="temp_images/test_image.jpg"):
    """
    创建热点话题封面图

    Args:
        topic_title: 话题标题
        topic_desc: 话题描述
        output_path: 输出路径
    """
    # 确保目录存在
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # 创建图片 (小红书推荐尺寸: 1080x1440, 3:4比例)
    img_width = 1080
    img_height = 1440
    img = Image.new('RGB', (img_width, img_height), color='#f5f5f5')

    draw = ImageDraw.Draw(img)

    # 尝试使用系统字体
    try:
        # Windows系统字体
        font_large = ImageFont.truetype("msyh.ttc", 80)
        font_medium = ImageFont.truetype("msyh.ttc", 50)
        font_small = ImageFont.truetype("msyh.ttc", 40)
    except:
        try:
            font_large = ImageFont.load_default()
            font_medium = ImageFont.load_default()
            font_small = ImageFont.load_default()
        except:
            font_large = None
            font_medium = None
            font_small = None

    # 绘制背景装饰
    draw.rectangle([(50, 50), (img_width-50, img_height-50)],
                   outline='#FF2442', width=10)

    # 绘制标题
    title = topic_title
    if font_large:
        bbox = draw.textbbox((0, 0), title, font=font_large)
        text_width = bbox[2] - bbox[0]
        text_x = (img_width - text_width) // 2
        draw.text((text_x, 200), title, fill='#333333', font=font_large)
    else:
        draw.text((img_width//2 - 200, 200), title, fill='#333333')

    # 绘制描述文字（自动换行）
    desc_lines = textwrap.wrap(topic_desc, width=15)
    y_offset = 500

    if font_small:
        for line in desc_lines:
            bbox = draw.textbbox((0, 0), line, font=font_small)
            text_width = bbox[2] - bbox[0]
            text_x = (img_width - text_width) // 2
            draw.text((text_x, y_offset), line, fill='#666666', font=font_small)
            y_offset += 80
    else:
        for line in desc_lines:
            draw.text((100, y_offset), line, fill='#666666')
            y_offset += 60

    # 底部装饰
    draw.rectangle([(100, img_height-300), (img_width-100, img_height-250)],
                   fill='#FF2442')
    if font_medium:
        text = "热点分享"
        bbox = draw.textbbox((0, 0), text, font=font_medium)
        text_width = bbox[2] - bbox[0]
        text_x = (img_width - text_width) // 2
        draw.text((text_x, img_height-280), text, fill='white', font=font_medium)

    # 保存图片
    img.save(output_path, 'JPEG', quality=95)
    print(f">> 图片已创建: {output_path}")
    return output_path


if __name__ == "__main__":
    # AI技术革命话题
    create_topic_image(
        topic_title="AI技术革命",
        topic_desc="人工智能正在改变各行各业，从医疗到教育，AI赋能一切",
        output_path="temp_images/ai_revolution.jpg"
    )

    # 春日穿搭分享话题
    create_topic_image(
        topic_title="春日穿搭分享",
        topic_desc="2026年春季流行趋势，舒适与时尚并存",
        output_path="temp_images/spring_fashion.jpg"
    )

    # 健康生活新方式话题
    create_topic_image(
        topic_title="健康生活新方式",
        topic_desc="现代人如何在工作与生活中找到平衡点",
        output_path="temp_images/healthy_life.jpg"
    )

    # 数字游民指南话题
    create_topic_image(
        topic_title="数字游民指南",
        topic_desc="远程工作新趋势，边旅行边工作成为可能",
        output_path="temp_images/digital_nomad.jpg"
    )

    # 可持续生活话题
    create_topic_image(
        topic_title="可持续生活",
        topic_desc="环保意识觉醒，低碳生活从点滴做起",
        output_path="temp_images/sustainable_life.jpg"
    )

    print("\n>> 所有测试图片已创建完成！")
