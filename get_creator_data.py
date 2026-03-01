#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看小红书创作者中心个人数据
"""

import sys
import time
import json
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.utils.logger import setup_logger, get_logger
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

logger = get_logger(__name__)


def get_creator_center_data():
    """获取创作者中心数据"""

    print("\n" + "="*70)
    print("小红书创作者中心个人数据查询工具")
    print("="*70 + "\n")

    try:
        # 初始化
        config = XHSConfig()
        cookie_manager = CookieManager(config)
        browser_manager = ChromeDriverManager(config)

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        if not cookies:
            print(">> 错误: 未找到cookies")
            print(">> 请先运行: python xhs_toolkit.py cookie save")
            return

        print(f">> 已加载 {len(cookies)} 个cookies")

        # 创建浏览器
        print("\n>> 正在启动Chrome浏览器...")
        driver = browser_manager.create_driver()

        # 访问小红书首页并登录
        print(">> 正在访问小红书首页...")
        driver.get("https://www.xiaohongshu.com")
        time.sleep(2)
        browser_manager.load_cookies(cookies)
        driver.refresh()
        time.sleep(3)

        # 访问创作者中心
        creator_url = "https://creator.xiaohongshu.com"
        print(f"\n>> 正在访问创作者中心: {creator_url}")
        driver.get(creator_url)

        print(">> 等待页面加载...")
        time.sleep(5)

        # 检查是否成功进入创作者中心
        current_url = driver.current_url
        print(f"\n>> 当前页面: {current_url}")

        if "creator" in current_url.lower():
            print(">> ✅ 成功进入创作者中心")
        else:
            print(">> ⚠️ 可能未成功进入创作者中心")
            print(">> 请确保cookies有效并包含创作者中心权限")

        print("\n" + "="*70)
        print(">> 开始提取创作者中心数据...")
        print("="*70 + "\n")

        # 提取数据
        data = extract_creator_data(driver)

        # 保存数据
        output_file = "creator_center_data.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"\n>> 数据已保存到: {output_file}")

        # 显示报告
        display_creator_report(data)

        print("\n" + "="*70)
        print(">> 浏览器保持打开，您可以查看创作者中心详情")
        print(">> 按 Ctrl+C 退出")
        print("="*70 + "\n")

        # 保持浏览器打开
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n>> 正在关闭浏览器...")
            browser_manager.close_driver()
            print(">> 已关闭浏览器")

    except Exception as e:
        logger.error(f"获取数据出错: {e}")
        import traceback
        print(f"\n错误详情: {traceback.format_exc()}")


def extract_creator_data(driver):
    """提取创作者中心数据"""

    data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "url": driver.current_url,
        "page_title": driver.title,
        "account_info": {},
        "stats": {},
        "content_data": {}
    }

    print("【页面信息】")
    print(f"  URL: {driver.current_url}")
    print(f"  标题: {driver.title}")

    try:
        # 获取页面文本
        page_source = driver.page_source
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # 查找账号名称
        print("\n【账号信息】")
        try:
            # 尝试多种选择器
            name_selectors = [
                ".user-name",
                ".creator-name",
                "[class*='name']",
                ".profile-name"
            ]

            for selector in name_selectors:
                try:
                    name_elem = driver.find_element(By.CSS_SELECTOR, selector)
                    if name_elem and name_elem.text:
                        data["account_info"]["name"] = name_elem.text
                        print(f"  账号名称: {name_elem.text}")
                        break
                except:
                    continue
        except:
            pass

        # 查找小红书号
        import re
        xhs_id_match = re.search(r'小红书号[：:]\s*(\w+)', page_text)
        if xhs_id_match:
            data["account_info"]["xhs_id"] = xhs_id_match.group(1)
            print(f"  小红书号: {xhs_id_match.group(1)}")

        # 查找粉丝数据
        print("\n【粉丝数据】")
        stats_keywords = ["粉丝", "关注", "获赞", "收藏", "笔记"]
        for keyword in stats_keywords:
            pattern = f"{keyword}\\s*[:：]?\\s*([\\d\\.万千亿]+)"
            match = re.search(pattern, page_text)
            if match:
                data["stats"][keyword] = match.group(1)
                print(f"  {keyword}: {match.group(1)}")

        # 查找所有数字（可能包含笔记数等）
        numbers = re.findall(r'(\d+\.?\d*[万千亿]?)', page_text)
        if numbers:
            # 过滤掉太小的数字，保留可能是数据的
            significant_numbers = []
            for num in numbers:
                # 保留带单位的数字或大于100的数字
                if any(unit in num for unit in ["万", "千", "亿"]) or (num.isdigit() and int(num) > 100):
                    significant_numbers.append(num)

            if significant_numbers:
                data["stats"]["all_numbers"] = significant_numbers[:20]
                print(f"\n  数据统计: {', '.join(significant_numbers[:10])}")

        # 检测创作者中心的功能模块
        print("\n【功能模块检测】")
        modules = {
            "数据中心": ["数据", "统计", "分析"],
            "内容管理": ["笔记", "内容", "发布"],
            "粉丝管理": ["粉丝", "用户", "互动"],
            "变现中心": ["变现", "开店", "店铺"],
            "帮助中心": ["帮助", "教程", "指南"]
        }

        for module, keywords in modules.items():
            if any(kw in page_text for kw in keywords):
                data["content_data"][module] = "detected"
                print(f"  ✓ {module}: 可用")

        # 查找链接
        print("\n【页面链接】")
        links = driver.find_elements(By.TAG_NAME, "a")
        creator_links = []
        for link in links[:30]:  # 只取前30个
            try:
                href = link.get_attribute("href")
                text = link.text
                if href and text and "creator" in href:
                    creator_links.append({"text": text.strip(), "url": href})
            except:
                pass

        if creator_links:
            data["content_data"]["links"] = creator_links[:10]
            print(f"  找到 {len(creator_links)} 个创作者中心链接")

        # 截图前100行文本用于详细分析
        lines = page_text.split('\n')[:100]
        data["content_data"]["page_preview"] = lines[:50]

    except Exception as e:
        print(f"  提取数据时出错: {e}")

    return data


def display_creator_report(data):
    """显示创作者中心数据报告"""

    print("\n" + "="*70)
    print("创作者中心数据报告")
    print("="*70 + "\n")

    print("【账号信息】")
    for key, value in data.get("account_info", {}).items():
        print(f"  {key}: {value}")

    print("\n【数据统计】")
    stats = data.get("stats", {})
    if stats:
        for key, value in stats.items():
            if key != "all_numbers":
                print(f"  {key}: {value}")

        if "all_numbers" in stats:
            print(f"\n  所有数值数据: {', '.join(stats['all_numbers'][:15])}")

    print("\n【可用功能】")
    modules = data.get("content_data", {})
    if "links" in modules:
        print(f"  检测到 {len(modules['links'])} 个功能入口")

    print("\n" + "="*70)


if __name__ == "__main__":
    setup_logger()
    get_creator_center_data()
