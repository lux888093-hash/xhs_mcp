#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用Cookie直接登录小红书并搜索账号
"""

import sys
import time
import asyncio
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.utils.logger import setup_logger, get_logger

logger = get_logger(__name__)


def open_xiaohongshu_with_cookie():
    """使用Cookie打开小红书并搜索"""

    print("\n" + "="*60)
    print("正在启动浏览器并使用Cookie登录小红书...")
    print("="*60 + "\n")

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)
        browser_manager = ChromeDriverManager(config)

        # 检查cookies是否存在
        cookies = cookie_manager.load_cookies()
        if not cookies:
            print(">> 错误: 未找到cookies文件！")
            print(">> 请先运行以下命令获取cookies:")
            print("   python xhs_toolkit.py cookie save")
            return

        print(f">> 已加载 {len(cookies)} 个cookies")

        # 创建浏览器驱动
        print("\n>> 正在启动Chrome浏览器...")
        driver = browser_manager.create_driver()

        # 先访问小红书首页
        print(">> 正在访问小红书首页...")
        driver.get("https://www.xiaohongshu.com")
        time.sleep(3)

        # 加载cookies
        print(">> 正在加载cookies...")
        result = browser_manager.load_cookies(cookies)
        print(f">> Cookies加载结果: {result}")

        # 刷新页面以应用cookies
        print(">> 正在刷新页面...")
        driver.refresh()
        time.sleep(3)

        # 访问搜索页面
        search_url = "https://www.xiaohongshu.com/search_result?keyword=开店的小哲"
        print(f"\n>> 正在搜索: 开店的小哲")
        print(f">> 访问URL: {search_url}\n")
        driver.get(search_url)

        time.sleep(5)

        # 检查登录状态
        current_url = driver.current_url
        page_title = driver.title

        print("="*60)
        print("浏览器已打开并完成搜索！")
        print("="*60)
        print(f"\n当前页面: {page_title}")
        print(f"页面URL: {current_url}\n")

        print("请按照以下步骤操作：")
        print("1. 浏览器应该已经显示搜索结果")
        print("2. 点击'用户'标签查看账号列表")
        print("3. 查找'开店的小哲'账号")
        print("4. 或者直接访问账号主页:")
        print("   https://www.xiaohongshu.com/user/profile/786519528")
        print("\n" + "="*60)
        print(">> 浏览器将保持打开状态，您可以手动操作")
        print(">> 按 Ctrl+C 关闭浏览器并退出")
        print("="*60 + "\n")

        # 保持浏览器打开，等待用户手动操作
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n>> 正在关闭浏览器...")
            browser_manager.close_driver()
            print(">> 已关闭浏览器")

    except Exception as e:
        logger.error(f"操作出错: {e}")
        import traceback
        print(f"\n错误详情: {traceback.format_exc()}")
        print("\n>> 请确保已运行: python xhs_toolkit.py cookie save")


if __name__ == "__main__":
    setup_logger()
    open_xiaohongshu_with_cookie()
