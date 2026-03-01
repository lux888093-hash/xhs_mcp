#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速打开小红书创作者中心
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.core.xhs_urls import XHSUrls
from src.auth.cookie_manager import CookieManager

try:
    print("\n" + "="*70)
    print("正在打开小红书创作者中心...")
    print("="*70 + "\n")

    # 初始化
    config = XHSConfig()
    cookie_manager = CookieManager(config)
    browser_manager = ChromeDriverManager(config)

    # 加载cookies
    cookies = cookie_manager.load_cookies()
    if not cookies:
        print("错误: 未找到cookies")
        print("请先运行: python xhs_toolkit.py cookie save")
        input("\n按回车退出...")
        sys.exit(1)

    print(f"已加载 {len(cookies)} 个cookies")

    # 创建浏览器
    print("\n正在启动Chrome浏览器...")
    driver = browser_manager.create_driver()

    # 直接访问创作者中心首页（使用正确的URL）
    creator_url = XHSUrls.CREATOR_HOME
    print(f"正在访问创作者中心:\n  {creator_url}\n")

    driver.get(creator_url)
    time.sleep(5)

    # 检查当前页面
    current_url = driver.current_url

    print("="*70)
    print("创作者中心已打开！")
    print("="*70)
    print(f"\n当前页面: {driver.title}")
    print(f"页面URL: {current_url}\n")

    if "creator" in current_url and "home" in current_url:
        print("状态: 成功进入创作者中心首页")
    else:
        print("状态: 请确认页面加载正确")

    print("\n" + "="*70)
    print("您可以查看:")
    print("  - 账号概览")
    print("  - 内容数据")
    print("  - 粉丝分析")
    print("  - 发布笔记")
    print("="*70)
    print("\n浏览器保持打开，按 Ctrl+C 退出\n")

    # 保持浏览器打开
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在关闭浏览器...")
        browser_manager.close_driver()
        print("已关闭浏览器")

except Exception as e:
    print(f"\n错误: {e}")
    import traceback
    traceback.print_exc()
    input("\n按回车退出...")
