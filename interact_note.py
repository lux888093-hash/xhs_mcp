"""
小红书笔记互动脚本 - 点赞和评论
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


def interact_with_note(note_url: str, comment_text: str):
    """
    给指定笔记点赞并评论

    Args:
        note_url: 笔记链接
        comment_text: 评论内容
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
        logger.info(f"📱 正在访问笔记: {note_url}")
        driver.get(note_url)
        time.sleep(5)  # 等待页面加载

        # 刷新页面以确保cookies生效
        driver.refresh()
        time.sleep(5)

        # ===== 点赞操作 =====
        logger.info("❤️  正在点赞...")

        # 尝试多种可能的选择器
        like_selectors = [
            # 通过aria-label
            "button[aria-label*='赞']",
            "button[aria-label*='like']",
            # 通过类名（小红书常用）
            ".like-btn",
            ".feed-like",
            "button[class*='like']",
            "div[class*='like'] button",
            # SVG图标
            "svg[class*='icon-like']",
            # 通用选择器
            ".operate-item.like",
            ".interactions .like-btn",
        ]

        like_button = None
        for selector in like_selectors:
            try:
                like_button = driver.find_element("css selector", selector)
                if like_button and like_button.is_displayed():
                    logger.info(f"✅ 找到点赞按钮: {selector}")
                    break
            except:
                continue

        if like_button:
            # 检查是否已点赞
            is_liked = like_button.get_attribute("aria-pressed") == "true" or \
                      "active" in like_button.get_attribute("class") or \
                      "liked" in like_button.get_attribute("class")

            if not is_liked:
                driver.execute_script("arguments[0].click();", like_button)
                logger.info("✅ 点赞成功！")
                time.sleep(2)
            else:
                logger.info("ℹ️  已经点赞过了")
        else:
            logger.warning("⚠️  未找到点赞按钮")

        # ===== 评论操作 =====
        logger.info("💬 正在评论...")

        # 尝试多种评论框选择器
        comment_selectors = [
            "textarea[placeholder*='评论']",
            "textarea[placeholder*='说点什么']",
            ".comment-input",
            ".publish-note-comment-input",
            "div[class*='comment-input'] textarea",
            "div[class*='comment-box'] textarea",
        ]

        comment_box = None
        for selector in comment_selectors:
            try:
                comment_box = driver.find_element("css selector", selector)
                if comment_box and comment_box.is_displayed():
                    logger.info(f"✅ 找到评论框: {selector}")
                    break
            except:
                continue

        if comment_box:
            # 点击评论框
            driver.execute_script("arguments[0].focus();", comment_box)
            time.sleep(1)

            # 输入评论
            driver.execute_script("""
                arguments[0].value = arguments[1];
                arguments[0].dispatchEvent(new Event('input', { bubbles: true }));
                arguments[0].dispatchEvent(new Event('change', { bubbles: true }));
            """, comment_box, comment_text)

            logger.info(f"✅ 评论内容已输入: {comment_text}")
            time.sleep(1)

            # 查找发送按钮
            send_selectors = [
                "button[class*='send']",
                "button[class*='publish']",
                "button[class*='submit']",
                ".send-btn",
                ".publish-btn",
                "button[type='submit']",
            ]

            send_button = None
            for selector in send_selectors:
                try:
                    send_button = driver.find_element("css selector", selector)
                    if send_button and send_button.is_displayed():
                        logger.info(f"✅ 找到发送按钮: {selector}")
                        break
                except:
                    continue

            if send_button:
                driver.execute_script("arguments[0].click();", send_button)
                logger.info("✅ 评论发送成功！")
                time.sleep(2)
            else:
                logger.warning("⚠️  未找到发送按钮，请手动发送评论")
        else:
            logger.warning("⚠️  未找到评论框")

        logger.info("✨ 互动完成！")
        logger.info("⏸️  浏览器将保持打开30秒，请确认操作...")
        time.sleep(30)

    except Exception as e:
        logger.error(f"❌ 操作失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        browser_manager.close_driver()


if __name__ == "__main__":
    # 小琳kuku的第一个视频笔记
    NOTE_URL = "https://www.xiaohongshu.com/explore/69293745000000001e02adce?xsec_token=ABFXjhjHfvUB7D0jjxB-0QbxHllPKmr8QPBZTQpiwBfPk=&xsec_source=pc_user"

    # 评论内容
    COMMENT = "音效太有网感了！剪辑必备 🔥✨ 已收藏"

    interact_with_note(NOTE_URL, COMMENT)
