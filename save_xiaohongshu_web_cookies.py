#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
保存小红书官网Cookies
启动浏览器 -> 用户手动登录 -> 自动保存cookies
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
import json

logger = get_logger(__name__)


def save_xiaohongshu_web_cookies():
    """保存小红书官网cookies"""

    print("\n" + "="*70)
    print("小红书官网Cookie保存工具")
    print("="*70)

    print("\n>> 使用说明：")
    print("1. 浏览器将自动打开小红书官网")
    print("2. 请在浏览器中完成登录（扫码或账号密码登录）")
    print("3. 登录成功后，回到这里按回车键")
    print("4. 脚本将自动保存cookies到本地")
    print("\n" + "="*70 + "\n")

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)
        browser_manager = ChromeDriverManager(config)

        # 创建浏览器驱动
        print(">> 正在启动Chrome浏览器...")
        driver = browser_manager.create_driver()

        # 访问小红书官网
        print(">> 正在打开小红书官网...")
        driver.get("https://www.xiaohongshu.com")

        print("\n" + "="*70)
        print("请在浏览器中完成登录操作")
        print("="*70)
        print("\n提示：")
        print("- 使用小红书App扫码登录（推荐）")
        print("- 或使用手机号/邮箱登录")
        print("\n登录成功后，请回到这里按回车键继续...")
        print("="*70 + "\n")

        input(">> 按回车键继续保存cookies...")

        # 获取cookies
        print("\n>> 正在获取cookies...")
        cookies = driver.get_cookies()

        print(f">> 成功获取 {len(cookies)} 个cookies")

        # 显示关键cookies
        print("\n>> 关键Cookies信息：")
        important_cookies = ['web_session', 'a1', 'webId', 'x-user-id-creator.xiaohongshu.com']
        for cookie in cookies:
            if cookie['name'] in important_cookies:
                value_preview = cookie['value'][:20] + '...' if len(cookie['value']) > 20 else cookie['value']
                print(f"   - {cookie['name']}: {value_preview}")

        # 保存cookies
        print("\n>> 正在保存cookies到文件...")
        cookies_file = config.cookies_file

        # 保存为JSON格式
        with open(cookies_file, 'w', encoding='utf-8') as f:
            json.dump(cookies, f, ensure_ascii=False, indent=2)

        print(f">> Cookies已保存到: {cookies_file}")
        print(f">> 共保存 {len(cookies)} 个cookies")

        # 验证cookies
        print("\n>> 正在验证cookies...")
        validation = cookie_manager.validate_cookies()

        if validation:
            print(">> ✅ Cookies验证成功！")
            print(">> 下次可以直接使用cookies登录小红书官网")
        else:
            print(">> ⚠️ Cookies验证失败，可能需要重新获取")

        print("\n" + "="*70)
        print("Cookie保存完成！")
        print("="*70)

        # 询问是否关闭浏览器
        print("\n是否关闭浏览器？(y/n): ", end='')
        try:
            choice = input().strip().lower()
            if choice == 'y':
                browser_manager.close_driver()
                print(">> 浏览器已关闭")
            else:
                print("\n>> 浏览器将保持打开，您可以手动关闭")
                print(">> 提示: 脚本会继续运行，按 Ctrl+C 退出")
                try:
                    while True:
                        time.sleep(1)
                except KeyboardInterrupt:
                    print("\n>> 正在关闭浏览器...")
                    browser_manager.close_driver()
        except:
            print("\n>> 浏览器将保持打开")

        return True

    except Exception as e:
        logger.error(f"保存cookies失败: {e}")
        import traceback
        print(f"\n错误详情: {traceback.format_exc()}")
        return False


if __name__ == "__main__":
    setup_logger()
    success = save_xiaohongshu_web_cookies()

    if success:
        print("\n✅ 成功保存cookies！")
        print("\n下次使用：")
        print("  python open_xiaohongshu_search.py")
        print("  将自动使用保存的cookies登录")
    else:
        print("\n❌ 保存cookies失败，请重试")
