#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看小红书粉丝数据
"""

import sys
import time
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.core.xhs_urls import XHSUrls
from src.auth.cookie_manager import CookieManager
from selenium.webdriver.common.by import By

try:
    print("\n" + "="*70)
    print("正在打开小红书粉丝数据页面...")
    print("="*70 + "\n")

    # 初始化
    config = XHSConfig()
    cookie_manager = CookieManager(config)
    browser_manager = ChromeDriverManager(config)

    # 加载cookies
    cookies = cookie_manager.load_cookies()
    print(f"已加载 {len(cookies)} 个cookies")

    # 创建浏览器
    print("\n正在启动浏览器...")
    driver = browser_manager.create_driver()

    # 访问小红书并登录
    driver.get("https://www.xiaohongshu.com")
    time.sleep(2)
    browser_manager.load_cookies(cookies)
    driver.refresh()
    time.sleep(3)

    # 直接访问粉丝数据页面（使用正确的URL）
    fans_url = XHSUrls.DATA_FANS
    print(f"\n正在访问粉丝数据页面:")
    print(f"  {fans_url}\n")

    driver.get(fans_url)
    time.sleep(8)

    # 检查当前页面
    current_url = driver.current_url

    print("="*70)
    print("粉丝数据页面已打开！")
    print("="*70)
    print(f"\n页面URL: {current_url}")
    print(f"页面标题: {driver.title}\n")

    if "fans" in current_url:
        print("状态: 成功进入粉丝数据页面")
    else:
        print("状态: 请检查页面是否正确加载")

    # 尝试提取一些基本信息
    print("\n" + "="*70)
    print("正在提取粉丝数据...")
    print("="*70 + "\n")

    try:
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # 查找关键数据
        import re

        # 查找粉丝总数
        fans_match = re.search(r'粉丝[总数]?[：:]?\s*([\d\.万千亿]+)', page_text)
        if fans_match:
            print(f"粉丝总数: {fans_match.group(1)}")

        # 查找其他数据
        keywords = ["粉丝增长", "新增粉丝", "女性占比", "年龄分布", "地域分布", "兴趣分布"]
        for kw in keywords:
            if kw in page_text:
                print(f"发现数据: {kw}")

        # 提取所有有意义的数字
        all_numbers = re.findall(r'(\d+\.?\d*[万千亿%]+)', page_text)
        if all_numbers:
            print(f"\n页面数据点: {len(all_numbers)} 个")
            print(f"示例数据: {', '.join(all_numbers[:10])}")

        # 保存数据
        data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "url": current_url,
            "title": driver.title,
            "page_numbers": all_numbers[:20] if all_numbers else []
        }

        output_file = "fans_data.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"\n数据已保存到: {output_file}")

    except Exception as e:
        print(f"数据提取出错: {e}")

    print("\n" + "="*70)
    print("您可以查看以下内容:")
    print("  - 粉丝总数及增长趋势")
    print("  - 粉丝画像（性别、年龄、地域）")
    print("  - 粉丝兴趣分布")
    print("  - 粉丝活跃度分析")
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
