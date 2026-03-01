#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')

from src.core.config import XHSConfig
from src.xiaohongshu.client import XHSClient
from src.xiaohongshu.models import XHSNote
import asyncio
import time

async def main():
    print("快速测试：只到点击发布按钮为止")
    
    config = XHSConfig()
    client = XHSClient(config)
    
    # 简化笔记
    note = await XHSNote.async_smart_create(
        title="测试笔记",
        content="测试内容",
        topics=["AI"],
        images=["D:\AI\xhs-toolkit\temp_images\ai_image_1.png"]
    )
    
    # 初始化浏览器
    browser_manager = client.browser_manager
    browser_manager.create_driver()
    driver = browser_manager.driver
    
    # 登录
    cookies = client.cookie_manager.load_cookies()
    driver.get("https://www.xiaohongshu.com")
    time.sleep(2)
    for cookie in cookies:
        try:
            driver.add_cookie(cookie)
        except:
            pass
    
    # 打开发布页
    driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
    time.sleep(8)
    print("✅ 发布页已加载")
    
    # 使用完整发布流程
    result = await client.publish_note(note)
    
    print(f"\n结果: {result.success}")
    print(f"消息: {result.message}")
    print(f"URL: {driver.current_url}")
    
    # 截图
    driver.save_screenshot("D:\AI\xhs-toolkit\final_state.png")
    print("📸 截图已保存")
    
    print("\n保持浏览器打开30秒...")
    time.sleep(30)
    
    browser_manager.close_driver()

asyncio.run(main())
