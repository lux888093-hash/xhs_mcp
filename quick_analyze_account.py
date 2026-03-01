#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速分析当前打开的小红书账号页面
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

logger = get_logger(__name__)


def quick_analyze():
    """快速分析当前页面"""

    print("\n" + "="*70)
    print("小红书账号快速分析工具")
    print("="*70)

    print("\n>> 使用说明：")
    print("1. 浏览器将自动打开并搜索'开店的小哲'")
    print("2. 请在30秒内找到并点击进入账号主页")
    print("3. 30秒后脚本将自动分析当前页面数据")
    print("\n" + "="*70 + "\n")

    try:
        # 初始化
        config = XHSConfig()
        cookie_manager = CookieManager(config)
        browser_manager = ChromeDriverManager(config)

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        if not cookies:
            print(">> 错误: 未找到cookies")
            return

        print(f">> 已加载 {len(cookies)} 个cookies")

        # 创建浏览器
        print("\n>> 正在启动浏览器...")
        driver = browser_manager.create_driver()

        # 访问小红书并登录
        driver.get("https://www.xiaohongshu.com")
        time.sleep(2)
        browser_manager.load_cookies(cookies)
        driver.refresh()
        time.sleep(3)

        # 搜索账号
        search_url = "https://www.xiaohongshu.com/search_result?keyword=开店的小哲"
        print(f">> 正在搜索: 开店的小哲")
        driver.get(search_url)
        time.sleep(5)

        print("\n" + "="*70)
        print(">> 浏览器已打开搜索页面")
        print("="*70)
        print("\n>> 请快速操作：")
        print("   1. 点击'用户'标签")
        print("   2. 找到'开店的小哲'账号")
        print("   3. 点击进入账号主页")
        print("\n>> 等待30秒后自动分析当前页面...")
        print("="*70 + "\n")

        # 等待30秒让用户操作
        for i in range(30, 0, -5):
            print(f">> 倒计时: {i}秒...")
            time.sleep(5)

        # 分析当前页面
        print("\n" + "="*70)
        print(">> 开始分析当前页面...")
        print("="*70 + "\n")

        account_data = analyze_current_page(driver)

        # 保存结果
        output_file = "xiaohongshu_account_analysis.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(account_data, f, ensure_ascii=False, indent=2)

        print(f"\n>> 分析完成！结果已保存到: {output_file}")

        # 显示报告
        display_report(account_data)

        print("\n" + "="*70)
        print(">> 分析完成！浏览器保持打开以便您查看")
        print(">> 按 Ctrl+C 退出")
        print("="*70 + "\n")

        # 保持浏览器打开
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n>> 正在关闭浏览器...")
            browser_manager.close_driver()

    except Exception as e:
        logger.error(f"分析出错: {e}")
        import traceback
        print(f"\n错误: {traceback.format_exc()}")


def analyze_current_page(driver):
    """分析当前页面"""

    data = {
        "url": driver.current_url,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "page_title": driver.title,
        "basic_info": {},
        "stats": {},
        "content_analysis": {}
    }

    print("【页面信息】")
    print(f"  URL: {driver.current_url}")
    print(f"  标题: {driver.title}")

    # 尝试提取账号ID
    if "/user/profile/" in driver.current_url:
        try:
            user_id = driver.current_url.split("/user/profile/")[-1].split("?")[0]
            data["basic_info"]["user_id"] = user_id
            print(f"\n【账号信息】")
            print(f"  ✓ 账号ID: {user_id}")
        except:
            pass

    # 提取页面文本内容进行分析
    try:
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # 查找数字（可能是粉丝数、笔记数等）
        import re
        numbers = re.findall(r'(\d+(?:\.\d+)?[万千亿]?)', page_text)
        if numbers:
            data["stats"]["numbers_found"] = numbers[:10]
            print(f"\n【数字信息】")
            print(f"  发现数字: {', '.join(numbers[:10])}")

        # 检测关键词
        keywords = {
            "课程类": ["课程", "教程", "教学", "培训", "学习"],
            "开店类": ["开店", "电商", "店铺", "变现", "副业"],
            "剪辑类": ["剪辑", "视频", "PR", "AE", "剪映"],
            "运营类": ["运营", "流量", "爆款", "涨粉"]
        }

        print(f"\n【关键词分析】")
        for category, kw_list in keywords.items():
            found = []
            for kw in kw_list:
                if kw in page_text:
                    found.append(kw)
            if found:
                data["content_analysis"][category] = found
                print(f"  ✓ {category}: {', '.join(found)}")

    except Exception as e:
        print(f"  提取页面内容出错: {e}")

    # 尝试提取特定元素
    try:
        # 尝试找到笔记元素
        notes = driver.find_elements(By.CLASS_NAME, "note-item")
        if notes:
            data["stats"]["notes_on_page"] = len(notes)
            print(f"\n【笔记信息】")
            print(f"  当前页面笔记数: {len(notes)}")
    except:
        pass

    return data


def display_report(data):
    """显示分析报告"""

    print("\n" + "="*70)
    print("账号分析报告")
    print("="*70 + "\n")

    print("【基本信息】")
    for key, value in data.get("basic_info", {}).items():
        print(f"  {key}: {value}")

    print("\n【统计数据】")
    for key, value in data.get("stats", {}).items():
        print(f"  {key}: {value}")

    print("\n【内容分析】")
    analysis = data.get("content_analysis", {})
    if analysis:
        for category, keywords in analysis.items():
            print(f"  {category}: {', '.join(keywords)}")

    # 判断账号类型
    print("\n【账号类型判断】")
    all_keywords = []
    for kw_list in analysis.values():
        all_keywords.extend(kw_list)

    if all_keywords:
        print(f"  检测到关键词: {', '.join(set(all_keywords))}")

        if any(kw in ["课程", "教程", "教学", "培训"] for kw in all_keywords):
            print("  → 判断: 教育培训类账号")
        if any(kw in ["开店", "电商", "变现"] for kw in all_keywords):
            print("  → 判断: 电商/开店类账号")
        if any(kw in ["剪辑", "视频", "PR"] for kw in all_keywords):
            print("  → 判断: 剪辑教学类账号")
    else:
        print("  未检测到明显的分类特征")

    print("\n" + "="*70)


if __name__ == "__main__":
    setup_logger()
    quick_analyze()
