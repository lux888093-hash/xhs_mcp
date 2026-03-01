from PIL import Image, ImageDraw, ImageFont
import textwrap

# 创建图片
width, height = 1080, 1920
image = Image.new('RGB', (width, height), color='#1a1a2e')
draw = ImageDraw.Draw(image)

# 尝试加载中文字体,如果失败则使用默认字体
try:
    # 尝试常见的中文字体路径
    font_paths = [
        'C:/Windows/Fonts/msyh.ttc',  # 微软雅黑
        'C:/Windows/Fonts/simhei.ttf',  # 黑体
        'C:/Windows/Fonts/simsun.ttc',  # 宋体
        'C:/Windows/Fonts/STXIHEI.TTC', # 华文细黑
    ]
    font_large = None
    font_medium = None
    font_small = None

    for font_path in font_paths:
        try:
            font_large = ImageFont.truetype(font_path, 80)
            font_medium = ImageFont.truetype(font_path, 50)
            font_small = ImageFont.truetype(font_path, 40)
            break
        except:
            continue

    if font_large is None:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()
except:
    font_large = ImageFont.load_default()
    font_medium = ImageFont.load_default()
    font_small = ImageFont.load_default()

# 绘制渐变背景(简化版,使用半透明矩形)
for i in range(5):
    y = 200 + i * 330
    draw.rectangle([50, y, width-50, y+300], outline='#4ecca3', width=3)

# 标题
title = "🔥 这周AI圈10件大事"
# 计算标题位置居中
bbox = draw.textbbox((0, 0), title, font=font_large)
text_width = bbox[2] - bbox[0]
x = (width - text_width) / 2
draw.text((x, 80), title, fill='#4ecca3', font=font_large)

# 副标题
subtitle = "速览 · 错过你就out了"
bbox = draw.textbbox((0, 0), subtitle, font=font_medium)
text_width = bbox[2] - bbox[0]
x = (width - text_width) / 2
draw.text((x, 180), subtitle, fill='#eeeeee', font=font_medium)

# 事件列表
events = [
    "1️⃣ Claude 4.5发布",
    "2️⃣ GPT-5传闻四起",
    "3️⃣ 大模型价格战",
    "4️⃣ 视频生成AI爆火",
    "5️⃣ AI Agent应用爆发",
    "6️⃣ AI+医疗新突破",
    "7️⃣ 教育领域AI落地",
    "8️⃣ AI芯片大战升级",
    "9️⃣ AI监管政策收紧",
    "🔟 开源社区崛起"
]

y_start = 280
for i, event in enumerate(events):
    y = y_start + i * 150
    # 绘制编号圆圈
    draw.ellipse([80, y, 150, y+70], fill='#4ecca3', outline='#ffffff', width=2)

    # 绘制事件文字
    bbox = draw.textbbox((0, 0), event, font=font_medium)
    text_height = bbox[3] - bbox[1]
    draw.text((180, y + 35 - text_height//2), event, fill='#ffffff', font=font_medium)

# 底部提示
tip = "💡 让AI为你的生活和工作服务"
bbox = draw.textbbox((0, 0), tip, font=font_small)
text_width = bbox[2] - bbox[0]
x = (width - text_width) / 2
draw.text((x, height - 200), tip, fill='#4ecca3', font=font_small)

# 保存图片
output_path = 'ai_hotspot_cover.png'
image.save(output_path, quality=95)
print(f"图片已保存: {output_path}")
