"""
深度分析小红书账号
"""
import asyncio
import json
from pathlib import Path
from datetime import datetime

from src.xiaohongshu.client import XiaohongshuClient
from src.core.browser import Browser
from src.core.config import Config


async def deep_analyze_account(account_name: str, user_id: str = None):
    """深度分析账号"""
    print(f"🔍 开始深度分析账号: {account_name}")
    print("=" * 60)

    # 初始化客户端
    config = Config()
    browser = Browser(config)
    await browser.start()

    client = XiaohongshuClient(browser, config)

    # 获取主页数据
    profile_url = f"https://www.xiaohongshu.com/user/profile/{user_id}" if user_id else None

    # 访问账号主页
    if profile_url:
        print(f"\n📱 访问主页: {profile_url}")
        await browser.navigate_to(profile_url)
        await asyncio.sleep(3)  # 等待页面加载

        # 获取页面源码
        page_content = await browser.page.content()

        # 保存页面内容
        output_file = f"account_analysis_{account_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        Path(output_file).write_text(page_content, encoding='utf-8')
        print(f"✅ 页面内容已保存到: {output_file}")

    # 分析笔记列表
    print("\n📝 分析笔记内容...")

    # 这里可以添加更多的分析逻辑
    analysis_data = {
        "account_name": account_name,
        "user_id": user_id,
        "analysis_time": datetime.now().isoformat(),
        "deep_analysis": {
            "content_strategy": {},
            "posting_pattern": {},
            "engagement_analysis": {},
            "monetization": {}
        }
    }

    # 保存分析结果
    json_file = f"deep_analysis_{account_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    Path(json_file).write_text(json.dumps(analysis_data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"✅ 分析数据已保存到: {json_file}")

    await browser.stop()
    return analysis_data


if __name__ == "__main__":
    # 小琳kuku的user_id
    user_id = "6556a0d70000000002035f67"
    asyncio.run(deep_analyze_account("小琳kuku", user_id))
