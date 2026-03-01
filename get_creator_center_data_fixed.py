#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看小红书创作者中心个人数据（修复版）
使用正确的URL常量，避免重定向问题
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
    print("小红书创作者中心数据查询工具")
    print("="*70 + "\n")

    # 初始化
    config = XHSConfig()
    cookie_manager = CookieManager(config)
    browser_manager = ChromeDriverManager(config)

    # 加载cookies
    cookies = cookie_manager.load_cookies()
    if not cookies:
        print("Error: No cookies found")
        print("Please run: python xhs_toolkit.py cookie save")
        sys.exit(1)

    print(f"Loaded {len(cookies)} cookies")
    print("\nStarting browser...")

    # 创建浏览器
    driver = browser_manager.create_driver()

    # 访问创作者中心（使用正确的URL）
    creator_url = XHSUrls.CREATOR_HOME
    print(f"Accessing Creator Center: {creator_url}")
    driver.get(creator_url)

    time.sleep(5)

    # 检查当前URL
    current_url = driver.current_url
    print(f"\nCurrent URL: {current_url}")

    if "creator" in current_url:
        print("SUCCESS: Entered Creator Center")
    else:
        print("WARNING: May not be in Creator Center")
        print(f"Expected: {creator_url}")
        print(f"Got: {current_url}")

    # 提取数据
    print("\n" + "="*70)
    print("Extracting data...")
    print("="*70 + "\n")

    data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "target_url": creator_url,
        "actual_url": current_url,
        "title": driver.title
    }

    try:
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # 查找关键数据
        import re

        print("=== Account Stats ===")

        # 查找粉丝数、关注数等
        patterns = {
            "fans": r"粉丝[::]\s*([\d\.万千亿]+)",
            "following": r"关注[::]\s*([\d\.万千亿]+)",
            "likes": r"获赞[::]\s*([\d\.万千亿]+)",
            "notes": r"笔记[::]\s*([\d\.万千亿]+)"
        }

        found_stats = False
        for key, pattern in patterns.items():
            match = re.search(pattern, page_text)
            if match:
                value = match.group(1)
                data[key] = value
                print(f"{key}: {value}")
                found_stats = True

        if not found_stats:
            print("No structured stats found in page text")
            print("Trying to extract all numbers...")

        # 提取所有有意义的数字
        all_numbers = re.findall(r'(\d+\.?\d*[万千亿]?)', page_text)
        significant = []

        for num in all_numbers:
            # 保留带单位的数字或大于100的数字
            if any(unit in num for unit in ["万", "千", "亿"]):
                significant.append(num)
            elif num.replace(".", "").isdigit() and len(num) > 2:
                significant.append(num)

        if significant:
            data["numbers"] = significant[:30]
            print(f"\nFound {len(significant)} significant numbers")
            print(f"Sample: {', '.join(significant[:15])}")

        # 保存数据
        output_file = "creator_center_data_fixed.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"\nData saved to: {output_file}")

    except Exception as e:
        print(f"Extraction error: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "="*70)
    print("Browser stays open for manual viewing")
    print("Press Ctrl+C to exit")
    print("="*70 + "\n")

    # 保持浏览器打开
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nClosing browser...")
        browser_manager.close_driver()
        print("Done")

except Exception as e:
    print(f"\nError: {e}")
    import traceback
    traceback.print_exc()
