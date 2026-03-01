#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""带验证的AI笔记发布"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.xiaohongshu.client import XHSClient
from src.xiaohongshu.models import XHSNote
from src.utils.logger import get_logger
import asyncio

logger = get_logger(__name__)

async def main():
    print("="*60)
    print("  AI笔记发布（带详细验证）")
    print("="*60)

    try:
        # 初始化配置
        config = XHSConfig()

        # 创建笔记对象
        note = await XHSNote.async_smart_create(
            title="🤖 用AI帮你工作！这3个工具太香了",
            content="""👋 姐妹们！今天分享几个超好用的AI工具，帮你轻松搞定工作生活~

📌 1. ChatGPT - 智能助手
✓ 写文案、回邮件、做策划全搞定
✓ 24小时在线，随叫随到
✓ 就像请了个私人助理

📌 2. AI绘画工具
✓ 输入文字就能生成美图
✓ 做海报、设计图超方便
✓ 不用学PS也能做出好看的作品

📌 3. AI写作助手
✓ 帮你写各种文案
✓ 改写、润色、扩写都能做
✓ 新媒体运营必备神器

💡 使用小技巧：
• 明确告诉AI你想要什么
• 多尝试不同的提示词
• 结合自己的创意修改

🎯 真实体验：
用了一段时间后发现，工作效率提升了至少50%！

⚠️ 注意事项：
AI是助手，不是替代品。关键还是要用好自己的判断力和创造力！

💬 评论区说说：
你们用过什么AI工具？有什么心得体验？""",
            topics=["AI", "人工智能", "效率工具", "职场必备"],
            images=[
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_1.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_2.png",
                "D:\\AI\\xhs-toolkit\\temp_images\\ai_image_3.png"
            ]
        )

        print(f"\n笔记信息：")
        print(f"  - 标题: {note.title}")
        print(f"  - 图片: {len(note.images)}张")
        print(f"  - 话题: {len(note.topics)}个")
        print()

        # 创建客户端并发布
        print("正在初始化小红书客户端...")
        client = XHSClient(config)

        print("开始发布笔记...")
        result = await client.publish_note(note)

        print()
        print("="*60)
        if result.success:
            print("  ✅ 发布成功！")
        else:
            print("  ❌ 发布失败")
        print("="*60)
        print()
        print(f"返回信息: {result.message}")
        print(f"发布步骤: {result.publish_step}")
        print()

        # 验证：检查当前URL
        try:
            driver = client.browser_manager.driver
            current_url = driver.current_url
            print(f"当前页面URL: {current_url}")

            if "publish" not in current_url:
                print("✅ URL已跳转，可能发布成功！")
            else:
                print("⚠️ URL仍在发布页面，可能发布失败或需要确认")
        except:
            pass

    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
