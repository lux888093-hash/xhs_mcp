# -*- coding: utf-8 -*-
"""
自动打开小琳kuku的前3篇文章，等待手动评论
"""
import time
import sys
from pathlib import Path

# 添加项目路径
PROJECT_DIR = Path(r"D:\AI\xhs-toolkit")
sys.path.insert(0, str(PROJECT_DIR))

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

# 配置
USER_URL = "https://www.xiaohongshu.com/user/profile/6556a0d70000000002035f67?xsec_source=pc_user"

# 3条不同的评论内容
COMMENTS = [
    "音效太有网感了！剪辑必备，已收藏",
    "博主整理得太用心了，剪辑师必备资源",
    "每次更新都必看，音效质量真的很高",
]

# 每个笔记停留时间（秒）
WAIT_TIME = 30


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
                # 清理URL，只保留基础部分
                clean_url = href.split('?')[0]
                if clean_url not in notes:
                    notes.append(clean_url)
                    if len(notes) >= count:
                        break

        print(f"[OK] 找到 {len(notes)} 篇笔记")
        for i, note_url in enumerate(notes, 1):
            print(f"   {i}. {note_url}")

    except Exception as e:
        print(f"[ERROR] 获取笔记列表失败: {e}")

    return notes


def open_note_for_comment(driver, note_url: str, comment_text: str, index: int, total: int, wait_seconds: int):
    """打开笔记页面，等待手动评论"""
    try:
        print(f"\n{'=' * 60}")
        print(f"[NOTE {index}/{total}] {note_url}")
        print(f"{'=' * 60}")
        print(f"\n评论内容: {comment_text}")
        print(f"\n[操作指引]")
        print("1. 页面已在浏览器中打开")
        print("2. 点击页面上的点赞按钮（爱心图标）")
        print("3. 点击评论框，复制粘贴上面的评论内容")
        print("4. 点击发送按钮")
        print(f"\n[等待] 将在 {wait_seconds} 秒后自动继续...")
        print(f"[提示] 如果需要更多时间，可以按 Ctrl+C 暂停\n")

        driver.get(note_url)
        time.sleep(wait_seconds)

        print(f"[OK] 已完成第 {index} 篇笔记")

    except KeyboardInterrupt:
        print("\n[PAUSED] 用户中断，按 Enter 继续...")
        input()
    except Exception as e:
        print(f"[ERROR] 操作失败: {e}")


def main():
    """主函数"""

    print("-" * 60)
    print("自动打开小琳kuku的前3篇文章进行评论")
    print("-" * 60)

    # 创建浏览器
    print("[INIT] 正在启动浏览器...")
    driver = create_driver()
    print("[OK] 浏览器已启动")
    print("[INFO] 请在浏览器中确认已登录小红书账号")
    time.sleep(2)

    # 获取笔记列表
    note_urls = get_user_notes(driver, USER_URL, count=3)

    if not note_urls:
        print("[ERROR] 未找到笔记，请检查用户主页")
        time.sleep(30)
        driver.quit()
        return

    # 逐个打开笔记
    print(f"\n[START] 开始处理 {len(note_urls)} 篇笔记...")

    for i, (note_url, comment) in enumerate(zip(note_urls, COMMENTS), 1):
        open_note_for_comment(driver, note_url, comment, i, len(note_urls), WAIT_TIME)

    print("\n" + "=" * 60)
    print("[DONE] 所有笔记已处理完成！")
    print("=" * 60)
    print(f"[INFO] 浏览器将保持打开 {WAIT_TIME} 秒供你检查...")
    time.sleep(WAIT_TIME)

    driver.quit()
    print("[BYE] 浏览器已关闭")


if __name__ == "__main__":
    main()
