#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接访问并分析指定账号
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


def analyze_account_directly(user_id="786519528"):
    """直接分析指定账号"""

    print("\n" + "="*70)
    print("直接访问并分析小红书账号")
    print(f"账号ID: {user_id}")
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

        # 直接访问账号主页
        account_url = f"https://www.xiaohongshu.com/user/profile/{user_id}"
        print(f"\n>> 正在访问账号主页: {account_url}")
        driver.get(account_url)

        print(">> 等待页面加载...")
        time.sleep(8)

        # 分析页面
        print("\n" + "="*70)
        print(">> 开始分析账号数据...")
        print("="*70 + "\n")

        data = analyze_page(driver, user_id)

        # 保存结果
        output_file = f"account_{user_id}_analysis.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"\n>> 分析完成！结果已保存到: {output_file}")

        # 显示报告
        display_report(data)

        print("\n" + "="*70)
        print(">> 浏览器保持打开，您可以查看账号详情")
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


def analyze_page(driver, user_id):
    """分析页面数据"""

    data = {
        "user_id": user_id,
        "url": driver.current_url,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "page_title": driver.title,
        "account_info": {},
        "stats": {},
        "content_keywords": [],
        "account_type": []
    }

    print("【页面信息】")
    print(f"  URL: {driver.current_url}")
    print(f"  标题: {driver.title}")

    try:
        # 获取页面文本
        page_text = driver.find_element(By.TAG_NAME, "body").text
        lines = page_text.split('\n')[:100]  # 前100行

        print(f"\n【账号信息】")

        # 查找账号名称（通常是第一行）
        if lines:
            data["account_info"]["name"] = lines[0]
            print(f"  账号名称: {lines[0]}")

        # 查找小红书号
        for line in lines:
            if "小红书号：" in line or "小红书号:" in line:
                data["account_info"]["xhs_id"] = line.strip()
                print(f"  {line.strip()}")
                break

        # 查找简介
        for i, line in enumerate(lines):
            if "简介" in line or "关注" in line:
                desc_lines = []
                for j in range(i+1, min(i+5, len(lines))):
                    if lines[j].strip():
                        desc_lines.append(lines[j].strip())
                if desc_lines:
                    data["account_info"]["description"] = " ".join(desc_lines[:3])
                    print(f"  简介: {data['account_info']['description'][:100]}...")
                break

        # 查找粉丝数据
        print(f"\n【粉丝数据】")
        stats_found = []
        for line in lines:
            line = line.strip()
            # 查找包含数字和"粉丝"、"关注"、"获赞"的行
            if any(word in line for word in ["粉丝", "关注", "获赞", "笔记"]):
                stats_found.append(line)

        if stats_found:
            data["stats"]["raw_stats"] = stats_found[:5]
            for stat in stats_found[:5]:
                print(f"  {stat}")

        # 提取数字
        import re
        numbers = re.findall(r'(\d+\.?\d*[万千亿]?)', page_text)
        fans_numbers = []
        for num in numbers:
            if any(unit in num for unit in ["万", "千", "亿"]):
                fans_numbers.append(num)

        if fans_numbers:
            data["stats"]["fans_numbers"] = fans_numbers[:5]
            print(f"\n  数值数据: {', '.join(fans_numbers[:5])}")

        # 关键词分析
        print(f"\n【关键词分析】")
        keywords_map = {
            "课程教学": ["课程", "教程", "教学", "培训", "学习", "入门", "实战"],
            "开店电商": ["开店", "电商", "店铺", "变现", "副业", "赚钱", "收益"],
            "视频剪辑": ["剪辑", "视频", "PR", "AE", "剪映", "拍摄", "后期"],
            "运营推广": ["运营", "流量", "爆款", "涨粉", "推广", "引流"],
            "工具软件": ["软件", "工具", "模板", "素材", "插件"]
        }

        for category, keywords in keywords_map.items():
            found = [kw for kw in keywords if kw in page_text]
            if found:
                data["content_keywords"].extend(found)
                data["account_type"].append(category)
                print(f"  ✓ {category}: {', '.join(found)}")

        # 检测笔记标题
        print(f"\n【笔记内容分析】")
        if "笔记" in page_text:
            # 查找笔记相关的数字
            note_count_match = re.search(r'笔记\s*(\d+)', page_text)
            if note_count_match:
                data["stats"]["note_count"] = note_count_match.group(1)
                print(f"  笔记数量: {note_count_match.group(1)}")

        # 查找可能的笔记标题（短文本行）
        possible_titles = []
        for line in lines[:50]:
            line = line.strip()
            if 5 < len(line) < 50 and not any(char in line for char in ['【', '】', 'http', '//']):
                if not any(word in line for word in ['粉丝', '关注', '获赞', '简介', '小红书号']):
                    possible_titles.append(line)

        if possible_titles:
            data["recent_titles"] = possible_titles[:5]
            print(f"  最近笔记标题样例:")
            for title in possible_titles[:5]:
                print(f"    - {title}")

    except Exception as e:
        print(f"  分析出错: {e}")

    return data


def display_report(data):
    """显示分析报告"""

    print("\n" + "="*70)
    print("账号分析报告")
    print("="*70 + "\n")

    print("【基本信息】")
    for key, value in data.get("account_info", {}).items():
        print(f"  {key}: {value}")

    print("\n【数据统计】")
    for key, value in data.get("stats", {}).items():
        if key == "raw_stats":
            print(f"  {key}:")
            for item in value:
                print(f"    - {item}")
        else:
            print(f"  {key}: {value}")

    print("\n【账号类型】")
    if data.get("account_type"):
        for t in data["account_type"]:
            print(f"  ✓ {t}")
        print(f"\n  判断: 该账号是 {' + '.join(data['account_type'])} 类账号")
    else:
        print("  未检测到明确的账号类型特征")

    print("\n【关键词】")
    if data.get("content_keywords"):
        print(f"  {', '.join(set(data['content_keywords']))}")

    print("\n" + "="*70)


if __name__ == "__main__":
    setup_logger()
    analyze_account_directly("786519528")
