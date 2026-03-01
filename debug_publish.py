#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""调试版：点击发布按钮后截图"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.xiaohongshu.client import XHSClient
from src.xiaohongshu.models import XHSNote
from src.utils.logger import get_logger
import asyncio

logger = get_logger(__name__)

async def main():
    print("="*60)
    print("  AI笔记发布 - 调试版（带截图）")
    print("="*60)

    try:
        config = XHSConfig()

        # 创建笔记
        note = await XHSNote.async_smart_create(
            title="🤖 用AI帮你工作！这3个工具太香了",
            content="""👋 姐妹们！今天分享几个超好用的AI工具，帮你轻松搞定工作生活~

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
AI是助手，不是替代品。关键还是要用好自己的判断力和创造力！""",
            topics=["AI", "人工智能", "效率工具", "职场必备"],
            images=[
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_1.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_2.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_3.png"
            ]
        )

        print(f"\n准备发布: {note.title}")

        # 创建客户端
        client = XHSClient(config)

        # 初始化浏览器
        browser_manager = client.browser_manager
        browser_manager.create_driver()
        driver = browser_manager.driver

        # 加载cookies
        cookie_manager = CookieManager(config)
        cookies = cookie_manager.load_cookies()
        driver.get("https://www.xiaohongshu.com")
        import time
        time.sleep(2)
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except:
                pass

        # 导航到发布页
        driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
        time.sleep(5)

        print("开始自动发布流程...")

        # 执行发布（填写标题、内容、话题）
        from src.xiaohongshu.components.publisher import XHSPublisher
        publisher = XHSPublisher(browser_manager)

        await publisher.fill_title(note.title)
        print("✅ 标题已填写")

        await publisher.fill_content(note.content)
        print("✅ 内容已填写")

        await publisher.fill_topics(note.topics)
        print("✅ 话题已添加")

        # 截图1：点击发布按钮前
        screenshot_before = "debug_before_publish.png"
        driver.save_screenshot(screenshot_before)
        print(f"📸 截图已保存: {screenshot_before}")

        # 查找并点击发布按钮
        from src.xiaohongshu.constants import get_publish_button_selectors
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        wait = WebDriverWait(driver, 10)
        publish_button = None

        for selector in get_publish_button_selectors():
            try:
                if selector.startswith("//"):
                    publish_button = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                else:
                    publish_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                print(f"✅ 找到发布按钮: {selector}")
                break
            except:
                continue

        if not publish_button:
            print("❌ 未找到发布按钮")
            return

        # 点击发布按钮
        print("🚀 点击发布按钮...")
        publish_button.click()

        # 等待
        time.sleep(5)

        # 截图2：点击发布按钮后
        screenshot_after = "debug_after_publish.png"
        driver.save_screenshot(screenshot_after)
        print(f"📸 截图已保存: {screenshot_after}")

        # 检查页面状态
        current_url = driver.current_url
        print(f"\n当前URL: {current_url}")

        # 检查是否有弹窗或对话框
        try:
            alerts = driver.find_elements(By.XPATH, "//div[contains(@class, 'dialog') or contains(@class, 'modal') or contains(@class, 'popup')]")
            if alerts:
                print(f"⚠️ 发现 {len(alerts)} 个对话框")
                for i, alert in enumerate(alerts):
                    print(f"  对话框{i+1}: {alert.text[:100] if alert.text else '无文本'}")
        except:
            pass

        print("\n浏览器将保持打开30秒，您可以查看实际情况...")
        time.sleep(30)

        browser_manager.close_driver()

    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
