#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打开小红书发布页面，用户手动完成发布"""
from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
import time

config = XHSConfig()
cookie_manager = CookieManager(config)

print("="*60)
print("  AI笔记发布助手")
print("="*60)
print()
print("内容已准备好：")
print("  标题：🤖 用AI帮你工作！这3个工具太香了")
print("  图片：temp_images 文件夹中的3张图片")
print("  正文和话题标签见下方")
print()
print("="*60)

# 初始化浏览器
browser_manager = ChromeDriverManager(config)
driver = browser_manager.create_driver()

# 加载cookies并导航
cookies = cookie_manager.load_cookies()
driver.get("https://www.xiaohongshu.com")
time.sleep(2)
for cookie in cookies:
    try:
        driver.add_cookie(cookie)
    except:
        pass

# 打开发布页面
print("✅ 浏览器已启动，正在打开发布页面...")
driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
time.sleep(5)

print()
print("="*60)
print("  请在浏览器中完成以下操作：")
print("="*60)
print()
print("1. 上传3张图片（从 temp_images 文件夹）")
print("2. 复制以下标题：")
print("   🤖 用AI帮你工作！这3个工具太香了")
print()
print("3. 复制以下正文：")
print("""
👋 姐妹们！今天分享几个超好用的AI工具，帮你轻松搞定工作生活~

📌 1. ChatGPT - 智能助手
✓ 写文案、回邮件、做策划全搞定
✓ 24小时在线，随叫随到
✓ 就像请了个私人助理

📌 2. AI绘画工具
✓ 输入文字就能生成美图
✓ 做海报、设计图超方便
✓ 不用学PS也能做出好看的作品

📌 3. AI写作助手
✓ 帮你写各种文案
✓ 改写、润色、扩写都能做
✓ 新媒体运营必备神器

💡 使用小技巧：
• 明确告诉AI你想要什么
• 多尝试不同的提示词
• 结合自己的创意修改

🎯 真实体验：
用了一段时间后发现，工作效率提升了至少50%！

⚠️ 注意事项：
AI是助手，不是替代品。关键还是要用好自己的判断力和创造力！

💬 评论区说说：
你们用过什么AI工具？有什么心得体验？
""")
print("4. 添加话题标签：#AI #人工智能 #效率工具 #职场必备")
print("5. 点击发布按钮")
print()
print("="*60)
print()
print("浏览器将在5分钟后自动关闭，或者您可以手动关闭浏览器")
print()

# 保持5分钟
for i in range(300, 0, -60):
    mins = i // 60
    print(f"  倒计时: {mins} 分钟...")
    time.sleep(60)

print()
print("时间到，正在关闭浏览器...")
browser_manager.close_driver()
print("✅ 完成！")
