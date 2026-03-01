#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书账号数据分析工具
分析指定账号的数据、内容类型、课程信息等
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


def search_and_analyze_account(account_name="开店的小哲"):
    """搜索并分析小红书账号"""

    print("\n" + "="*70)
    print(f"小红书账号数据分析工具")
    print(f"目标账号: {account_name}")
    print("="*70 + "\n")

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)
        browser_manager = ChromeDriverManager(config)

        # 检查cookies
        cookies = cookie_manager.load_cookies()
        if not cookies:
            print(">> 错误: 未找到cookies，请先运行:")
            print("   python xhs_toolkit.py cookie save")
            return

        print(f">> 已加载 {len(cookies)} 个cookies")

        # 创建浏览器驱动
        print("\n>> 正在启动Chrome浏览器...")
        driver = browser_manager.create_driver()

        # 访问小红书首页并登录
        print(">> 正在访问小红书首页...")
        driver.get("https://www.xiaohongshu.com")
        time.sleep(3)

        # 加载cookies
        print(">> 正在加载cookies...")
        result = browser_manager.load_cookies(cookies)
        print(f">> Cookies加载结果: {result}")

        driver.refresh()
        time.sleep(3)

        # 搜索账号
        search_url = f"https://www.xiaohongshu.com/search_result?keyword={account_name}"
        print(f"\n>> 正在搜索账号: {account_name}")
        driver.get(search_url)
        time.sleep(5)

        print("\n" + "="*70)
        print(">> 浏览器已打开搜索结果页面")
        print("="*70)

        print("\n请手动操作：")
        print("1. 在搜索结果中找到目标账号")
        print("2. 点击进入账号主页")
        print("3. 查看账号信息后，回到这里按回车键")
        print("4. 脚本将尝试自动分析账号数据")
        print("\n提示: 如果找不到账号，请检查搜索结果中的'用户'标签")
        print("="*70 + "\n")

        input(">> 找到并进入账号主页后，按回车键继续分析...\n")

        # 分析当前页面
        print(">> 开始分析账号数据...")
        print("="*70)

        account_data = extract_account_data(driver)

        # 保存分析结果
        output_file = "account_analysis_result.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(account_data, f, ensure_ascii=False, indent=2)

        print(f"\n>> 分析结果已保存到: {output_file}")

        # 显示分析报告
        display_analysis_report(account_data)

        print("\n" + "="*70)
        print(">> 浏览器将保持打开，您可以继续查看账号详情")
        print(">> 按 Ctrl+C 关闭浏览器并退出")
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
        logger.error(f"分析过程出错: {e}")
        import traceback
        print(f"\n错误详情: {traceback.format_exc()}")


def extract_account_data(driver):
    """从页面提取账号数据"""

    account_data = {
        "url": driver.current_url,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "basic_info": {},
        "content_stats": {},
        "notes_analysis": {}
    }

    try:
        # 提取账号名称
        try:
            name_elements = driver.find_elements(By.CLASS_NAME, "user-name")
            if name_elements:
                account_data["basic_info"]["name"] = name_elements[0].text
                print(f"✓ 账号名称: {name_elements[0].text}")
        except:
            pass

        # 提取小红书号
        try:
            url = driver.current_url
            if "/user/profile/" in url:
                user_id = url.split("/user/profile/")[-1].split("?")[0]
                account_data["basic_info"]["user_id"] = user_id
                print(f"✓ 账号ID: {user_id}")
        except:
            pass

        # 提取简介
        try:
            desc_elements = driver.find_elements(By.CLASS_NAME, "user-desc")
            if desc_elements:
                account_data["basic_info"]["description"] = desc_elements[0].text
                print(f"✓ 简介: {desc_elements[0].text[:50]}...")
        except:
            pass

        # 提取粉丝数据
        try:
            info_elements = driver.find_elements(By.CLASS_NAME, "user-info")
            if info_elements:
                info_text = info_elements[0].text
                account_data["basic_info"]["info_text"] = info_text
                print(f"✓ 粉丝信息: {info_text}")
        except:
            pass

        # 提取数字数据（粉丝、关注、获赞数）
        try:
            count_elements = driver.find_elements(By.CLASS_NAME, "count")
            if count_elements:
                counts = [elem.text for elem in count_elements]
                account_data["content_stats"]["counts"] = counts
                print(f"✓ 数据统计: {counts}")
        except:
            pass

        # 检查是否有课程相关内容
        page_source = driver.page_source
        keywords = ["课程", "教程", "教学", "培训", "学习", "变现", "开店", "副业"]

        course_keywords_found = []
        for keyword in keywords:
            if keyword in page_source:
                course_keywords_found.append(keyword)

        if course_keywords_found:
            account_data["notes_analysis"]["course_keywords"] = course_keywords_found
            print(f"✓ 发现课程相关关键词: {course_keywords_found}")

        # 分析笔记内容
        print("\n>> 正在分析笔记内容...")
        try:
            # 尝试获取笔记列表
            note_elements = driver.find_elements(By.CLASS_NAME, "note-item")
            if note_elements:
                account_data["content_stats"]["note_count"] = len(note_elements)
                print(f"✓ 检测到 {len(note_elements)} 篇笔记")

                # 提取前几篇笔记的标题
                note_titles = []
                for i, note in enumerate(note_elements[:5]):
                    try:
                        title = note.find_element(By.CLASS_NAME, "title").text
                        note_titles.append(title)
                    except:
                        pass

                if note_titles:
                    account_data["content_stats"]["recent_note_titles"] = note_titles
                    print(f"✓ 最近笔记标题:")
                    for title in note_titles:
                        print(f"   - {title}")
        except:
            pass

    except Exception as e:
        print(f">> 提取数据时出错: {e}")

    return account_data


def display_analysis_report(data):
    """显示分析报告"""

    print("\n" + "="*70)
    print("账号分析报告")
    print("="*70 + "\n")

    print("【基本信息】")
    if "basic_info" in data:
        for key, value in data["basic_info"].items():
            print(f"  {key}: {value}")

    print("\n【内容统计】")
    if "content_stats" in data:
        for key, value in data["content_stats"].items():
            if key == "recent_note_titles":
                print(f"  {key}:")
                for title in value:
                    print(f"    - {title}")
            else:
                print(f"  {key}: {value}")

    print("\n【笔记分析】")
    if "notes_analysis" in data:
        for key, value in data["notes_analysis"].items():
            print(f"  {key}: {value}")

    # 判断是否为卖课账号
    print("\n【账号类型判断】")
    course_keywords = data.get("notes_analysis", {}).get("course_keywords", [])
    if course_keywords:
        print(f"  ✓ 检测到课程相关内容")
        print(f"  关键词: {', '.join(course_keywords)}")
        print("  判断: 可能是卖课/教学类账号")
    else:
        print("  未检测到明显的课程相关内容")

    print("\n" + "="*70)


if __name__ == "__main__":
    setup_logger()
    search_and_analyze_account("开店的小哲")
