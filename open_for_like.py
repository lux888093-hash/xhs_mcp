"""
打开小红书笔记页面并保持运行，方便手动点赞评论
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


def open_note_and_keep(note_url: str, comment_text: str, keep_minutes: int = 10):
    """
    打开笔记页面并保持指定时长

    Args:
        note_url: 笔记链接
        comment_text: 建议评论内容
        keep_minutes: 保持浏览器打开的分钟数
    """
    config = XHSConfig()
    browser_manager = ChromeDriverManager(config)
    cookie_manager = CookieManager(config)

    driver = None

    try:
        # 创建浏览器
        driver = browser_manager.create_driver()
        logger.info("浏览器已启动")

        # 加载cookies
        cookies = cookie_manager.load_cookies()
        if cookies:
            result = browser_manager.load_cookies(cookies)
            logger.info(f"Cookies加载: {result}")

        # 访问笔记页面
        logger.info(f"正在访问笔记...")
        driver.get(note_url)
        time.sleep(5)

        # 刷新页面
        driver.refresh()
        time.sleep(5)

        print("\n" + "="*70)
        print(" 笔记页面已打开！")
        print("="*70)
        print(f"\n【笔记链接】")
        print(f"  {note_url}")
        print(f"\n【建议评论】")
        print(f"  {comment_text}")
        print(f"\n【操作步骤】")
        print(f"  1. 找到视频下方的点赞按钮（爱心图标），点击点赞")
        print(f"  2. 点击评论区输入框")
        print(f"  3. 复制粘贴上面的评论内容")
        print(f"  4. 点击发送按钮")
        print(f"\n【提示】")
        print(f"  浏览器将保持打开 {keep_minutes} 分钟")
        print(f"  完成后可直接关闭浏览器窗口，或等待自动关闭")
        print("="*70 + "\n")

        # 保持浏览器打开
        logger.info(f"浏览器将保持打开 {keep_minutes} 分钟...")
        for i in range(keep_minutes * 60, 0, -30):
            if i % 60 == 0:
                logger.info(f"剩余时间: {i//60} 分钟")
            time.sleep(30)

        logger.info("时间到，准备关闭浏览器...")

    except Exception as e:
        logger.error(f"操作失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if driver:
            browser_manager.close_driver()
            logger.info("浏览器已关闭")


if __name__ == "__main__":
    # 小琳kuku的最新视频笔记
    NOTE_URL = "https://www.xiaohongshu.com/explore/69293745000000001e02adce?xsec_token=ABFXjhjHfvUB7D0jjxB-0QbxHllPKmr8QPBZTQpiwBfPk=&xsec_source=pc_user"

    # 建议的评论内容
    COMMENT = "音效太有网感了！剪辑必备，已收藏"

    # 保持浏览器打开10分钟
    open_note_and_keep(NOTE_URL, COMMENT, keep_minutes=10)
