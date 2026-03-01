"""
基于真实热点话题生成小红书配图
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import json


def create_hotspot_image(
    title="🔥 今日热点追踪",
    subtitle="AI工具帮你发现爆款话题",
    topics=None,
    output_path="hotspot_cover.png"
):
    """创建热点主题封面图"""

    # 图片尺寸（小红书推荐 3:4 或 1:1）
    width = 1080
    height = 1080

    # 创建渐变背景
    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)

    # 渐变色（橙红色到深红色，代表热点）
    for y in range(height):
        r = int(255 - (y / height) * 50)
        g = int(100 - (y / height) * 30)
        b = int(50 + (y / height) * 20)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # 尝试加载中文字体
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",  # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/simsun.ttc",  # 宋体
        "/System/Library/Fonts/PingFang.ttc",  # Mac 苹方
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
    ]

    title_font = None
    text_font = None

    for font_path in font_paths:
        try:
            title_font = ImageFont.truetype(font_path, 80)
            text_font = ImageFont.truetype(font_path, 40)
            break
        except:
            continue

    if title_font is None:
        title_font = ImageFont.load_default()
        text_font = ImageFont.load_default()

    # 添加装饰性圆圈
    for i in range(5):
        x = 100 + i * 200
        y = 150
        draw.ellipse([x, y, x+100, y+100], outline=(255, 255, 255, 100), width=3)

    # 主标题
    title_y = 350
    draw.text((width//2, title_y), title, fill=(255, 255, 255),
              font=title_font, anchor="mm")

    # 副标题
    subtitle_y = title_y + 120
    draw.text((width//2, subtitle_y), subtitle, fill=(255, 255, 255),
              font=text_font, anchor="mm")

    # 热点话题列表
    if topics is None:
        topics = [
            "✨ AI圈10件大事速览",
            "🔥 自动化监控小红书热点",
            "💡 人人都能用的热点追踪工具",
            "📱 新人博主找热门话题",
        ]

    topics_y = subtitle_y + 100
    for topic in topics[:4]:  # 最多显示4个
        draw.text((width//2, topics_y), topic, fill=(255, 255, 255),
                  font=text_font, anchor="mm")
        topics_y += 60

    # 底部装饰
    draw.rectangle([100, height-150, width-100, height-130],
                   fill=(255, 255, 255), outline=None)

    # 保存图片
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    print(f"[OK] Hotspot image created: {output_path}")

    return output_path


def main():
    """基于真实热点生成图片"""

    # 从MCP获取的真实热点话题（AI相关）
    hot_topics = [
        "🤖 现在还有啥是AI不能干的",
        "💡 AI时代创业门槛真的大大降低了",
        "🚀 我是如何靠AI开发APP",
        "⚡ 超越GPT的新突破",
    ]

    # 生成图片
    output_path = create_hotspot_image(
        title="🔥 AI热点速递",
        subtitle="2026年2月 · 热门话题追踪",
        topics=hot_topics,
        output_path="temp_images/ai_hotspot_realtime.png"
    )

    print(f"\n✅ 图片生成成功: {output_path}")
    print("\n包含的热点话题:")
    for i, topic in enumerate(hot_topics, 1):
        print(f"  {i}. {topic}")


if __name__ == "__main__":
    main()
