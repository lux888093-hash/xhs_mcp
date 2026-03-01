#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从已打开的浏览器中提取并保存小红书Cookies
"""

import sys
import time
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.utils.logger import setup_logger, get_logger
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import json

logger = get_logger(__name__)


def extract_cookies_from_open_browser():
    """从已打开的Chrome浏览器中提取cookies"""

    print("\n" + "="*70)
    print("小红书Cookie提取工具")
    print("="*70)

    print("\n>> 使用说明：")
    print("1. 请确保Chrome浏览器已打开并登录小红书")
    print("2. 脚本将连接到您的Chrome浏览器")
    print("3. 自动提取小红书的cookies并保存")
    print("\n" + "="*70 + "\n")

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)

        # 配置Chrome选项连接到现有浏览器
        chrome_options = Options()
        chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")

        print(">> 尝试连接到Chrome浏览器...")
        print(">> 如果连接失败，请按以下步骤操作：")
        print("\n   1. 完全关闭Chrome浏览器")
        print("   2. 使用以下命令启动Chrome（启用远程调试）：")
        print('      chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\\temp\\chrome_debug"')
        print("   3. 在打开的Chrome中登录小红书")
        print("   4. 重新运行此脚本")
        print("\n" + "="*70)

        try:
            # 尝试连接到现有浏览器
            driver = webdriver.Chrome(options=chrome_options)
            print(">> ✅ 成功连接到Chrome浏览器\n")
        except Exception as e:
            print(f"\n>> ❌ 连接失败: {e}")
            print("\n>> 请使用上面的方法启动Chrome，或者运行自动保存脚本：")
            print("   python save_xiaohongshu_web_cookies.py")
            return False

        # 获取所有cookies
        print(">> 正在提取所有cookies...")
        all_cookies = driver.get_cookies()
        print(f">> 浏览器中共有 {len(all_cookies)} 个cookies")

        # 筛选小红书相关的cookies
        print("\n>> 正在筛选小红书相关cookies...")
        xhs_cookies = []
        xhs_domains = [
            '.xiaohongshu.com',
            'xiaohongshu.com',
            '.xhslink.com',
            'xhslink.com',
            '.feishu.cn',
            'feishu.cn'  # 小红书使用飞书相关的域名
        ]

        for cookie in all_cookies:
            cookie_domain = cookie.get('domain', '')
            for domain in xhs_domains:
                if domain in cookie_domain:
                    xhs_cookies.append(cookie)
                    break

        print(f">> 找到 {len(xhs_cookies)} 个小红书相关cookies")

        if len(xhs_cookies) == 0:
            print("\n>> ⚠️ 未找到小红书cookies")
            print(">> 请确保：")
            print("   1. Chrome浏览器已打开")
            print("   2. 已登录小红书官网 https://www.xiaohongshu.com")
            return False

        # 显示关键cookies
        print("\n>> 关键Cookies信息：")
        important_cookies = ['web_session', 'a1', 'webId', 'x-user-id-creator.xiaohongshu.com',
                           'x-user-id', 'web_session', 'gid']
        for cookie in xhs_cookies:
            if cookie['name'] in important_cookies:
                value_preview = cookie['value'][:30] + '...' if len(cookie['value']) > 30 else cookie['value']
                print(f"   ✓ {cookie['name']}: {value_preview}")

        # 保存cookies
        cookies_file = cookie_manager.cookies_file
        print(f"\n>> 正在保存cookies到: {cookies_file}")

        with open(cookies_file, 'w', encoding='utf-8') as f:
            json.dump(xhs_cookies, f, ensure_ascii=False, indent=2)

        print(f">> ✅ 成功保存 {len(xhs_cookies)} 个cookies")

        # 验证cookies
        print("\n>> 正在验证cookies...")
        validation = cookie_manager.validate_cookies()

        if validation:
            print(">> ✅ Cookies验证成功！")
            print(">> 下次可以直接使用cookies登录小红书")
        else:
            print(">> ⚠️ Cookies验证可能有问题，但已保存")

        print("\n" + "="*70)
        print("✅ Cookie保存完成！")
        print("="*70)
        print("\n下次使用命令：")
        print("  python open_xiaohongshu_search.py")
        print("  将自动使用cookies登录，无需手动操作")
        print("="*70 + "\n")

        return True

    except Exception as e:
        logger.error(f"提取cookies失败: {e}")
        import traceback
        print(f"\n错误详情: {traceback.format_exc()}")

        print("\n>> 如果上面的方法不work，推荐使用自动保存脚本：")
        print("   python save_xiaohongshu_web_cookies.py")
        return False


if __name__ == "__main__":
    setup_logger()
    success = extract_cookies_from_open_browser()

    if success:
        print("\n✅ 成功！下次可以直接登录小红书官网了！")
    else:
        print("\n💡 建议：运行以下脚本自动保存cookies")
        print("   python save_xiaohongshu_web_cookies.py")
