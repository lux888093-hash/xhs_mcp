"""
小红书笔记互动辅助脚本 - 手动模式
帮助打开页面并提供清晰的互动指引
"""
import time
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.config import XHSConfig
from src.core.browser import ChromeDriverManager
from src.auth.cookie_manager import CookieManager
from src.utils.logger import get_logger

logger = get_logger(__name__)


def interact_with_note_manual(note_url: str, comment_text: str):
    """
    打开笔记页面，提供手动互动指引

    Args:
        note_url: 笔记链接
        comment_text: 建议的评论内容
    """
    config = XHSConfig()
    browser_manager = ChromeDriverManager(config)
    cookie_manager = CookieManager(config)

    try:
        # 创建浏览器
        driver = browser_manager.create_driver()
        logger.info("✅ 浏览器已启动")

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        if cookies:
            result = browser_manager.load_cookies(cookies)
            logger.info(f"🍪 Cookies加载: {result}")

        # 访问笔记页面
        logger.info(f"📱 正在访问笔记...")
        driver.get(note_url)
        time.sleep(5)

        # 刷新页面
        driver.refresh()
        time.sleep(5)

        print("\n" + "="*60)
        print("笔记页面已打开！")
        print("="*60)
        print("\n互动步骤：")
        print(f"\n1. 点赞：点击视频下方的点赞按钮（爱心图标）")
        print(f"\n2. 评论（建议内容）：")
        print(f"   {comment_text}")
        print(f"\n   操作步骤：")
        print(f"   - 点击评论框")
        print(f"   - 复制上面的评论内容")
        print(f"   - 点击发送按钮")
        print("\n" + "="*60)

        # 保持浏览器打开，等待用户手动操作
        logger.info("浏览器将保持打开，请手动完成点赞和评论...")
        logger.info("完成后可以直接关闭浏览器窗口")

        # 长时间等待，让用户手动操作
        input("\n按 Enter 键关闭浏览器...")

    except Exception as e:
        logger.error(f"❌ 操作失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        browser_manager.close_driver()
        logger.info("👋 浏览器已关闭")


if __name__ == "__main__":
    # 小琳kuku的第一个视频笔记（音效10.0）
    NOTE_URL = "https://www.xiaohongshu.com/explore/69293745000000001e02adce?xsec_token=ABFXjhjHfvUB7D0jjxB-0QbxHllPKmr8QPBZTQpiwBfPk=&xsec_source=pc_user"

    # 评论内容（移除emoji避免编码问题）
    COMMENT = "音效太有网感了！剪辑必备，已收藏"

    interact_with_note_manual(NOTE_URL, COMMENT)
