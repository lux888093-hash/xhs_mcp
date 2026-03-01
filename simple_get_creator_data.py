#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单查看创作者中心数据
"""

import sys
import time
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from selenium.webdriver.common.by import By

try:
    config = XHSConfig()
    cookie_manager = CookieManager(config)
    browser_manager = ChromeDriverManager(config)

    cookies = cookie_manager.load_cookies()
    if not cookies:
        print("Error: No cookies found")
        sys.exit(1)

    print(f"Loaded {len(cookies)} cookies")
    print("\nStarting browser...")

    driver = browser_manager.create_driver()

    print("Accessing Xiaohongshu...")
    driver.get("https://www.xiaohongshu.com")
    time.sleep(2)
    browser_manager.load_cookies(cookies)
    driver.refresh()
    time.sleep(3)

    print("Accessing Creator Center...")
    driver.get("https://creator.xiaohongshu.com")
    time.sleep(8)

    current_url = driver.current_url
    print(f"\nCurrent URL: {current_url}")

    if "creator" in current_url:
        print("Successfully entered Creator Center!")
    else:
        print("Warning: May not have entered Creator Center")

    # Extract data
    print("\nExtracting data...")

    data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "url": current_url,
        "title": driver.title
    }

    try:
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # Find key stats
        import re

        print("\n=== Account Stats ===")

        # Look for fan count, notes count, etc.
        patterns = {
            "fans": r"粉丝[：:]\s*([\d\.万千亿]+)",
            "following": r"关注[：:]\s*([\d\.万千亿]+)",
            "likes": r"获赞[：:]\s*([\d\.万千亿]+)",
            "notes": r"笔记[：:]\s*([\d\.万千亿]+)"
        }

        for key, pattern in patterns.items():
            match = re.search(pattern, page_text)
            if match:
                value = match.group(1)
                data[key] = value
                print(f"{key}: {value}")

        # Get all meaningful numbers
        all_numbers = re.findall(r'(\d+\.?\d*[万千亿]?)', page_text)
        significant = []
        for num in all_numbers:
            if any(u in num for u in ["万", "千", "亿"]) or (num.replace(".","").isdigit() and len(num) > 2):
                significant.append(num)

        if significant:
            data["numbers"] = significant[:20]
            print(f"\nAll numbers found: {', '.join(significant[:15])}")

        # Save to file
        output = "my_creator_data.json"
        with open(output, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"\nData saved to: {output}")

    except Exception as e:
        print(f"Extraction error: {e}")

    print("\n=== Browser stays open for manual viewing ===")
    print("Press Ctrl+C to exit...\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nClosing browser...")
        browser_manager.close_driver()

except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
