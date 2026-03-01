#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接采集小红书创作者数据
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.xiaohongshu.data_collector.dashboard import collect_dashboard_data
from src.xiaohongshu.data_collector.content_analysis import collect_content_analysis_data
from src.xiaohongshu.data_collector.fans import collect_fans_data
from src.utils.logger import get_logger
import asyncio

logger = get_logger(__name__)

async def main():
    print("🚀 开始采集小红书创作者数据...")

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)

        # 验证cookies
        if not cookie_manager.validate_cookies():
            print("❌ Cookies验证失败，请先登录")
            return

        print("✅ Cookies验证通过")

        # 初始化浏览器
        browser_manager = ChromeDriverManager(config)
        driver = browser_manager.create_driver()
        print("✅ 浏览器启动成功")

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        driver.get("https://www.xiaohongshu.com")
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception as e:
                pass  # 忽略cookie错误

        # 采集仪表板数据（同步函数）
        print("\n📊 采集仪表板数据...")
        dashboard_result = collect_dashboard_data(driver, save_data=True)
        if dashboard_result.get('success'):
            print(f"✅ 仪表板数据采集成功: {len(dashboard_result.get('data', []))} 条记录")
        else:
            print(f"⚠️ 仪表板数据采集失败: {dashboard_result.get('error', 'Unknown error')}")

        # 采集内容分析数据（异步函数）
        print("\n📈 采集内容分析数据...")
        try:
            content_result = await collect_content_analysis_data(driver, save_data=True)
            if content_result.get('success'):
                print(f"✅ 内容分析数据采集成功: {len(content_result.get('data', []))} 条记录")
            else:
                print(f"⚠️ 内容分析数据采集失败: {content_result.get('error', 'Unknown error')}")
        except Exception as e:
            print(f"⚠️ 内容分析数据采集异常: {e}")

        # 采集粉丝数据（异步函数）
        print("\n👥 采集粉丝数据...")
        try:
            fans_result = await collect_fans_data(driver, save_data=True)
            if fans_result.get('success'):
                print(f"✅ 粉丝数据采集成功: {len(fans_result.get('data', []))} 条记录")
            else:
                print(f"⚠️ 粉丝数据采集失败: {fans_result.get('error', 'Unknown error')}")
        except Exception as e:
            print(f"⚠️ 粉丝数据采集异常: {e}")

        # 关闭浏览器
        browser_manager.close_driver()

        print("\n✅ 数据采集完成！")

    except Exception as e:
        print(f"❌ 采集失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
