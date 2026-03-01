# -*- coding: utf-8 -*-
"""
批量评论小琳kuku的前3篇文章
"""
import time
import json
import sys
from pathlib import Path

# 添加项目路径
PROJECT_DIR = Path(r"D:\AI\xhs-toolkit")
sys.path.insert(0, str(PROJECT_DIR))

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

# 配置
COOKIES_FILE = PROJECT_DIR / "xhs_cookies.json"
USER_URL = "https://www.xiaohongshu.com/user/profile/6556a0d70000000002035f67?xsec_source=pc_user"

# 3条不同的评论内容
COMMENTS = [
    "音效太有网感了！剪辑必备，已收藏",
    "博主整理得太用心了，剪辑师必备资源",
    "每次更新都必看，音效质量真的很高",
]


def create_driver():
    """创建 Chrome 浏览器"""
    chrome_options = Options()
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    chrome_options.add_argument(f"--user-data-dir={PROJECT_DIR / '.chrome-profile'}")

    # 使用系统的 Chrome
    chrome_options.binary_location = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

    driver = webdriver.Chrome(options=chrome_options)

    # 设置超时
    driver.set_page_load_timeout(30)
    driver.set_script_timeout(30)

    return driver


def load_cookies(driver, cookies_file):
    """加载 cookies"""
    try:
        with open(cookies_file, 'r', encoding='utf-8') as f:
            cookies = json.load(f)

        # 先访问小红书主页
        driver.get("https://www.xiaohongshu.com")
        time.sleep(2)

        # 添加 cookies
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception as e:
                print(f"添加 cookie 失败: {e}")

        print("[OK] Cookies 加载完成")
        return True
    except Exception as e:
        print(f"[ERROR] 加载 cookies 失败: {e}")
        return False


def get_user_notes(driver, user_url: str, count: int = 3):
    """获取用户主页的前N篇笔记链接"""
    print(f"[INFO] 正在访问用户主页...")

    driver.get(user_url)
    time.sleep(5)

    # 刷新页面
    driver.refresh()
    time.sleep(5)

    notes = []

    try:
        # 查找所有笔记链接
        note_elements = driver.find_elements(By.CSS_SELECTOR, "a[href*='/explore/']")

        for elem in note_elements[:count * 2]:
            href = elem.get_attribute("href")
            if href and "/explore/" in href:
                if href not in notes:
                    notes.append(href)
                    if len(notes) >= count:
                        break

        print(f"[OK] 找到 {len(notes)} 篇笔记")
        for i, note_url in enumerate(notes, 1):
            print(f"   {i}. {note_url}")

    except Exception as e:
        print(f"[ERROR] 获取笔记列表失败: {e}")

    return notes


def comment_note(driver, note_url: str, comment_text: str):
    """给指定笔记评论"""
    try:
        print(f"[INFO] 正在访问笔记...")
        driver.get(note_url)
        time.sleep(5)

        # 先点赞
        print("[ACTION] 正在点赞...")
        try:
            # 滚动到页面中间
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(1)

            # 查找并点击点赞按钮
            like_selectors = [
                "button[aria-label*='赞']",
                ".like-btn",
                "button[class*='like']",
            ]

            for selector in like_selectors:
                try:
                    like_btn = driver.find_element(By.CSS_SELECTOR, selector)
                    if like_btn and like_btn.is_displayed():
                        driver.execute_script("arguments[0].click();", like_btn)
                        print("[OK] 点赞成功！")
                        time.sleep(1)
                        break
                except:
                    continue
        except Exception as e:
            print(f"[WARN] 点赞失败: {e}")

        # 评论
        print("[ACTION] 正在评论...")

        # 滚动到评论区
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
        time.sleep(1)

        # 查找评论框
        comment_selectors = [
            "textarea[placeholder*='评论']",
            "textarea[placeholder*='说点什么']",
            ".comment-input",
        ]

        comment_box = None
        for selector in comment_selectors:
            try:
                comment_box = driver.find_element(By.CSS_SELECTOR, selector)
                if comment_box and comment_box.is_displayed():
                    print("[OK] 找到评论框")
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
            """, comment_box, comment_text)

            print(f"[OK] 评论内容已输入: {comment_text}")
            time.sleep(2)

            # 查找发送按钮
            send_selectors = [
                "button[class*='send']",
                "button[class*='publish']",
                ".send-btn",
            ]

            send_button = None
            for selector in send_selectors:
                try:
                    send_button = driver.find_element(By.CSS_SELECTOR, selector)
                    if send_button and send_button.is_displayed():
                        break
                except:
                    continue

            if send_button:
                driver.execute_script("arguments[0].click();", send_button)
                print("[OK] 评论发送成功！")
                time.sleep(2)
            else:
                print("[WARN] 未找到发送按钮")
        else:
            print("[WARN] 未找到评论框")

        time.sleep(3)

    except Exception as e:
        print(f"[ERROR] 评论失败: {e}")


def main():
    """主函数"""

    print("-" * 60)
    print("批量评论小琳kuku的前3篇文章")
    print("-" * 60)

    # 创建浏览器
    print("[INIT] 正在启动浏览器...")
    driver = create_driver()
    print("[OK] 浏览器已启动")

    # 加载 cookies
    if COOKIES_FILE.exists():
        load_cookies(driver, COOKIES_FILE)
    else:
        print("[WARN] 未找到 cookies 文件")

    # 获取笔记列表
    note_urls = get_user_notes(driver, USER_URL, count=3)

    if not note_urls:
        print("[ERROR] 未找到笔记，请检查用户主页")
        input("按 Enter 键关闭浏览器...")
        driver.quit()
        return

    # 逐个评论
    print(f"\n[START] 开始批量评论 {len(note_urls)} 篇笔记...\n")

    for i, (note_url, comment) in enumerate(zip(note_urls, COMMENTS), 1):
        print(f"\n{'-' * 60}")
        print(f"[PROCESS] 正在处理第 {i}/{len(note_urls)} 篇")
        print(f"{'-' * 60}")
        print(f"评论内容: {comment}")

        comment_note(driver, note_url, comment)

        if i < len(note_urls):
            print(f"[WAIT] 等待3秒后处理下一篇...")
            time.sleep(3)

    print("\n[DONE] 批量评论完成！")
    input("按 Enter 键关闭浏览器...")

    driver.quit()
    print("[BYE] 浏览器已关闭")


if __name__ == "__main__":
    main()
