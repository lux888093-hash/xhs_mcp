#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""简化调试版：使用完整流程但截图"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from src.core.config import XHSConfig
from src.xiaohongshu.client import XHSClient
from src.xiaohongshu.models import XHSNote
import asyncio
import time

async def main():
    print("="*60)
    print("  AI笔记发布 - 调试版")
    print("="*60)

    try:
        config = XHSConfig()
        client = XHSClient(config)

        # 创建笔记
        note = await XHSNote.async_smart_create(
            title="🤖 用AI帮你工作！这3个工具太香了",
            content="""👋 姐妹们！今天分享几个超好用的AI工具~

📌 1. ChatGPT - 智能助手
✓ 写文案、回邮件、做策划全搞定
✓ 24小时在线，随叫随到

📌 2. AI绘画工具
✓ 输入文字就能生成美图
✓ 做海报、设计图超方便

📌 3. AI写作助手
✓ 帮你写各种文案
✓ 改写、润色、扩写都能做

💡 使用技巧：
• 明确告诉AI你想要什么
• 多尝试不同的提示词

🎯 真实体验：
工作效率提升至少50%！""",
            topics=["AI", "人工智能", "效率工具"],
            images=[
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_1.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_2.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_3.png"
            ]
        )

        print(f"\n发布笔记: {note.title}")
        print("开始自动发布...")

        # 使用publish_note的前半部分
        browser_manager = client.browser_manager
        browser_manager.create_driver()
        driver = browser_manager.driver

        # 加载cookies
        cookies = client.cookie_manager.load_cookies()
        driver.get("https://www.xiaohongshu.com")
        time.sleep(2)
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except:
                pass

        # 导航到发布页
        driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
        time.sleep(5)
        print("✅ 已打开发布页面")

        # 执行发布流程
        from src.xiaohongshu.components.file_uploader import XHSFileUploader
        from src.xiaohongshu.components.content_filler import XHSContentFiller
        from src.xiaohongshu.components.topic_automation import TopicAutomation

        file_uploader = XHSFileUploader(browser_manager)
        content_filler = XHSContentFiller(browser_manager)
        topic_automation = TopicAutomation(browser_manager)

        # 1. 上传图片
        print("📤 上传图片...")
        await file_uploader.upload_images_and_videos(note.images, None)
        print("✅ 图片已上传")

        # 2. 填写标题
        print("📝 填写标题...")
        await content_filler.fill_title(note.title)
        print("✅ 标题已填写")

        # 3. 填写内容
        print("📝 填写内容...")
        await content_filler.fill_content(note.content)
        print("✅ 内容已填写")

        # 4. 添加话题
        print("🏷️ 添加话题...")
        await topic_automation.add_topics(note.topics)
        print("✅ 话题已添加")

        # 截图：点击发布前
        screenshot_before = "D:\\AI\\xhs-toolkit\\debug_before.png"
        driver.save_screenshot(screenshot_before)
        print(f"📸 截图1（点击发布前）: {screenshot_before}")

        # 5. 点击发布按钮
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        wait = WebDriverWait(driver, 10)
        publish_button = wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "[class*='publish']"))
        )

        print("🚀 点击发布按钮...")
        publish_button.click()
        time.sleep(5)

        # 截图：点击发布后
        screenshot_after = "D:\\AI\\xhs-toolkit\\debug_after.png"
        driver.save_screenshot(screenshot_after)
        print(f"📸 截图2（点击发布后）: {screenshot_after}")

        # 检查当前状态
        current_url = driver.current_url
        print(f"\n📍 当前URL: {current_url}")

        # 检查是否有确认对话框
        try:
            from selenium.common.exceptions import TimeoutException
            time.sleep(3)

            # 检查是否有需要确认的元素
            confirm_buttons = driver.find_elements(By.XPATH, "//button[contains(text(), '确认') or contains(text(), '发布') or contains(text(), '提交')]")
            if confirm_buttons and len(confirm_buttons) > 1:
                print(f"⚠️ 发现 {len(confirm_buttons)} 个按钮，可能需要二次确认")
                for i, btn in enumerate(confirm_buttons[:3]):
                    try:
                        text = btn.text
                        print(f"  按钮{i+1}: {text}")
                    except:
                        pass
        except:
            pass

        print("\n浏览器将保持打开30秒，您可以查看实际状态...")
        time.sleep(30)

        browser_manager.close_driver()

    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
