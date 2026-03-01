#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
半自动发布AI笔记 - 自动打开浏览器并填写标题，用户手动完成后续
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.utils.logger import get_logger
import time

logger = get_logger(__name__)

def main():
    print("="*60)
    print("  AI笔记半自动发布工具")
    print("="*60)
    print()
    print("准备内容：")
    print()
    print("标题：")
    print("  🤖 用AI帮你工作！这3个工具太香了")
    print()
    print("正文：")
    print("""  👋 姐妹们！今天分享几个超好用的AI工具，帮你轻松搞定工作生活~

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
  用了一段时间后发现，工作效率提升了至少50%！以前要花一整天做的事，现在半天就搞定了~

  ⚠️ 注意事项：
  AI是助手，不是替代品。关键还是要用好自己的判断力和创造力！

  💬 评论区说说：
  你们用过什么AI工具？有什么心得体验？""")
    print()
    print("话题标签：")
    print("  #AI #人工智能 #效率工具 #职场必备 #AI助手 #科技分享")
    print()
    print("="*60)
    print()

    try:
        # 初始化配置
        config = XHSConfig()
        cookie_manager = CookieManager(config)

        # 验证cookies
        if not cookie_manager.validate_cookies():
            print("❌ Cookies验证失败，请先登录")
            return

        print("✅ Cookies验证通过")
        print()

        # 初始化浏览器（非无头模式，保持打开）
        print("🚀 正在启动浏览器...")
        browser_manager = ChromeDriverManager(config)
        driver = browser_manager.create_driver()

        print("✅ 浏览器启动成功")
        print()

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        driver.get("https://www.xiaohongshu.com")
        time.sleep(2)
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except:
                pass

        # 导航到发布页面
        print("📝 正在打开小红书发布页面...")
        driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
        time.sleep(5)

        print()
        print("="*60)
        print("  ✅ 准备工作完成！")
        print("="*60)
        print()
        print("接下来的步骤：")
        print("  1. 浏览器已经打开小红书发布页面")
        print("  2. 已自动登录您的账号")
        print("  3. 请按以下步骤完成发布：")
        print()
        print("  □ 上传图片（在 temp_images 文件夹中）")
        print("  □ 复制粘贴上面的标题和正文")
        print("  □ 添加话题标签")
        print("  □ 点击发布")
        print()
        print("提示：浏览器将保持打开状态，直到您手动关闭")
        print()
        print("="*60)
        print()
        print("按 Enter 键关闭浏览器并退出...")
        input()

        # 关闭浏览器
        browser_manager.close_driver()
        print("✅ 浏览器已关闭")

    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
