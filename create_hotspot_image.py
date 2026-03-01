"""
基于热点话题创建小红书配图
"""
from PIL import Image, ImageDraw, ImageFont
import textwrap
from pathlib import Path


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


def create_ai_hotspot_image():
    """创建AI热点主题图片"""
    return create_hotspot_image(
        title="🤖 AI热点速递",
        subtitle="这周AI圈10件大事",
        topics=[
            "⚡ 全球AI热点追踪",
            "🔧 AI辅助内容创作",
            "📊 自动化监控工具",
            "💬 干货无废话",
        ],
        output_path="temp_images/ai_hotspot_cover.png"
    )


def create_xiaohongshu_hotspot_image():
    """创建小红书热点运营图片"""
    return create_hotspot_image(
        title="📱 小红书热点",
        subtitle="爆款话题这样找",
        topics=[
            "🎯 新人博主找话题",
            "🔥 实用追踪工具",
            "💡 自媒体运营干货",
            "📈 流量密码揭秘",
        ],
        output_path="temp_images/xhs_hotspot_cover.png"
    )


def create_video_cover_image(
    title="🔥 今日热点",
    subtitle="持续更新中",
    topics=None,
    output_path="temp_images/video_cover.png"
):
    """创建适合视频剪辑的竖版封面图（9:16比例）

    特点：
    - 1080x1920 竖版尺寸，适合短视频平台
    - 上下留有空间，便于添加字幕/标题
    - 视觉焦点居中，冲击力强
    """

    # 竖版尺寸（9:16比例，适合短视频）
    width = 1080
    height = 1920

    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)

    # 渐变背景（深紫到亮橙，更有视觉冲击力）
    for y in range(height):
        ratio = y / height
        # 从深紫到橙红的渐变
        r = int(80 + ratio * 175)  # 80 -> 255
        g = int(40 + ratio * 60)   # 40 -> 100
        b = int(120 + ratio * 50)  # 120 -> 170
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # 加载字体
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",  # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/simsun.ttc",  # 宋体
        "/System/Library/Fonts/PingFang.ttc",  # Mac 苹方
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
    ]

    title_font = None
    subtitle_font = None
    topic_font = None

    for font_path in font_paths:
        try:
            title_font = ImageFont.truetype(font_path, 100)
            subtitle_font = ImageFont.truetype(font_path, 50)
            topic_font = ImageFont.truetype(font_path, 45)
            break
        except:
            continue

    if title_font is None:
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()
        topic_font = ImageFont.load_default()

    # 添加装饰性元素（大圆圈，增加视觉层次）
    for i in range(3):
        x = 150 + i * 350
        y = 200
        radius = 80 + i * 20
        draw.ellipse([x-radius, y-radius, x+radius, y+radius],
                     outline=(255, 255, 255, 80), width=4)

    # 主标题（居中偏上）
    title_y = 600
    draw.text((width//2, title_y), title, fill=(255, 255, 255),
              font=title_font, anchor="mm")

    # 副标题
    subtitle_y = title_y + 150
    draw.text((width//2, subtitle_y), subtitle, fill=(255, 255, 255),
              font=subtitle_font, anchor="mm")

    # 热点话题列表
    if topics is None:
        topics = [
            "⚡ AI技术突破",
            "📱 产品动态更新",
            "🔥 热门事件追踪",
            "💡 实用工具推荐",
            "🎯 行业趋势分析",
        ]

    topics_y = subtitle_y + 120
    for topic in topics[:5]:  # 最多显示5个
        draw.text((width//2, topics_y), topic, fill=(255, 255, 255),
                  font=topic_font, anchor="mm")
        topics_y += 80

    # 底部装饰条（适合添加LOGO或其他信息）
    draw.rectangle([100, height-200, width-100, height-160],
                   fill=(255, 255, 255), outline=None)

    # 保存图片
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    print(f"[OK] Video cover image created: {output_path}")

    return output_path


def create_video_ready_hotspot_image():
    """创建短视频热点封面"""
    return create_video_cover_image(
        title="🔥 热点速递",
        subtitle="每日更新 最新资讯",
        topics=[
            "⚡ 科技前沿",
            "📱 数码新品",
            "🔥 社会热点",
            "💡 实用干货",
            "🎯 趋势分析",
        ],
        output_path="temp_images/video_hotspot_cover.png"
    )


if __name__ == "__main__":
    print("Creating hotspot themed images...")
    create_ai_hotspot_image()
    create_xiaohongshu_hotspot_image()
    create_video_ready_hotspot_image()  # 新增视频封面
    print("[OK] All images created successfully!")
