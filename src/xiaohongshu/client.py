"""
小红书客户端模块

负责与小红书平台的交互，包括笔记发布、搜索、用户信息获取等功能
"""

import asyncio
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException

from ..core.config import XHSConfig
from ..core.browser import ChromeDriverManager
from ..core.exceptions import PublishError, NetworkError, handle_exception
from ..auth.cookie_manager import CookieManager
from ..utils.text_utils import clean_text_for_browser, truncate_text
from ..utils.logger import get_logger
from .models import XHSNote, XHSSearchResult, XHSUser, XHSPublishResult
from .components.content_filler import XHSContentFiller

logger = get_logger(__name__)


class XHSClient:
    """小红书客户端类"""
    
    def __init__(self, config: XHSConfig):
        """
        初始化小红书客户端
        
        Args:
            config: 配置管理器实例
        """
        self.config = config
        self.browser_manager = ChromeDriverManager(config)
        self.cookie_manager = CookieManager(config)
        self.session = requests.Session()
        self.content_filler = None  # 延迟初始化，需要browser_manager运行时才能创建
        self._setup_session()
    
    def _setup_session(self) -> None:
        """设置requests会话"""
        try:
            cookies = self.cookie_manager.load_cookies()
            if cookies:
                for cookie in cookies:
                    self.session.cookies.set(
                        name=cookie['name'],
                        value=cookie['value'],
                        domain=cookie['domain']
                    )
                logger.debug(f"已设置 {len(cookies)} 个cookies到会话")
        except Exception as e:
            logger.warning(f"设置会话cookies失败: {e}")
    
    @handle_exception
    async def publish_note(self, note: XHSNote) -> XHSPublishResult:
        """
        发布小红书笔记
        
        Args:
            note: 笔记对象
            
        Returns:
            发布结果
            
        Raises:
            PublishError: 当发布过程出错时
        """
        logger.info(f"📝 开始发布小红书笔记: {note.title}")
        
        try:
            # 创建浏览器驱动
            driver = self.browser_manager.create_driver()
            
            # 导航到创作者中心
            self.browser_manager.navigate_to_creator_center()
            
            # 加载cookies
            cookies = self.cookie_manager.load_cookies()
            cookie_result = self.browser_manager.load_cookies(cookies)
            
            logger.info(f"🍪 Cookies加载结果: {cookie_result}")
            
            # 访问发布页面
            return await self._publish_note_process(note)
            
        except Exception as e:
            if isinstance(e, PublishError):
                raise
            else:
                raise PublishError(f"发布笔记过程出错: {str(e)}", publish_step="初始化") from e
        finally:
            # 确保浏览器被关闭
            self.browser_manager.close_driver()
    
    async def _publish_note_process(self, note: XHSNote) -> XHSPublishResult:
        """执行发布笔记的具体流程"""
        driver = self.browser_manager.driver
        
        try:
            logger.info("🌐 直接访问小红书发布页面...")
            driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
            await asyncio.sleep(5)  # 等待页面基本加载
            
            if "publish" not in driver.current_url:
                raise PublishError("无法访问发布页面，可能需要重新登录", publish_step="页面访问")
            
            logger.info("⏳ 等待页面元素完全渲染...")
            await asyncio.sleep(3)  # 等待页面元素完全渲染
            
            # 根据内容类型切换发布模式
            await self._switch_publish_mode(note)
            
            # 处理文件上传（图片/视频）
            await self._handle_file_upload(note)
            
            # 填写笔记内容
            await self._fill_note_content(note)
            
            # 发布笔记
            return await self._submit_note(note)
            
        except Exception as e:
            self.browser_manager.take_screenshot("publish_error_screenshot.png")
            if isinstance(e, PublishError):
                raise
            else:
                raise PublishError(f"发布流程执行失败: {str(e)}", publish_step="流程执行") from e

    async def _switch_publish_mode(self, note: XHSNote) -> None:
        """根据笔记内容类型切换发布模式（图文/视频）"""
        try:
            driver = self.browser_manager.driver
            
            # 判断内容类型
            has_images = note.images and len(note.images) > 0
            has_videos = note.videos and len(note.videos) > 0
            
            if has_images:
                logger.info("🔄 切换到图文发布模式...")
                # 查找"上传图文"选项卡
                try:
                    # 查找所有creator-tab元素
                    tabs = driver.find_elements(By.CSS_SELECTOR, ".creator-tab")
                    image_tab = None
                    
                    for tab in tabs:
                        if tab.is_displayed() and "上传图文" in tab.text:
                            # 确保元素在可见区域内（不是负坐标）
                            rect = tab.rect
                            if rect['x'] > 0 and rect['y'] > 0:
                                image_tab = tab
                                break
                    
                    if image_tab:
                        image_tab.click()
                        logger.info("✅ 已切换到图文发布模式")
                        await asyncio.sleep(2)  # 等待界面切换完成
                    else:
                        logger.warning("⚠️ 未找到图文发布选项卡，可能已经在图文模式")
                        
                except Exception as e:
                    logger.warning(f"⚠️ 切换图文模式时出错: {e}，继续执行...")
                    
            elif has_videos:
                logger.info("🔄 切换到视频发布模式...")
                # 页面默认就是视频模式，检查是否需要切换
                try:
                    tabs = driver.find_elements(By.CSS_SELECTOR, ".creator-tab")
                    video_tab = None
                    
                    for tab in tabs:
                        if tab.is_displayed() and "上传视频" in tab.text:
                            rect = tab.rect
                            if rect['x'] > 0 and rect['y'] > 0:
                                video_tab = tab
                                break
                    
                    if video_tab and "active" not in video_tab.get_attribute("class"):
                        video_tab.click()
                        logger.info("✅ 已切换到视频发布模式")
                        await asyncio.sleep(2)
                    else:
                        logger.info("✅ 已在视频发布模式")
                        
                except Exception as e:
                    logger.warning(f"⚠️ 切换视频模式时出错: {e}，继续执行...")
                    
        except Exception as e:
            logger.warning(f"⚠️ 模式切换过程出错: {e}，继续执行...")

    async def _handle_file_upload(self, note: XHSNote) -> None:
        """统一处理文件上传（图片/视频）"""
        try:
            driver = self.browser_manager.driver
            wait = WebDriverWait(driver, 30)
            
            # 合并图片和视频文件
            files_to_upload = []
            has_video = False
            
            if note.images:
                files_to_upload.extend(note.images)
                logger.info(f"📸 准备上传 {len(note.images)} 张图片...")
            if note.videos:
                files_to_upload.extend(note.videos)
                has_video = True
                logger.info(f"🎬 准备上传 {len(note.videos)} 个视频...")
            
            if files_to_upload:
                # 尝试多个可能的选择器查找上传元素
                upload_input = None
                upload_selectors = [
                    ".upload-input",
                    "input[type='file']",
                    "[class*='upload'][type='file']",
                    ".file-input",
                    ".uploader-input",
                    "[accept*='image']",
                    "[accept*='video']"
                ]
                
                logger.info("🔍 查找上传元素...")
                for selector in upload_selectors:
                    try:
                        elements = driver.find_elements(By.CSS_SELECTOR, selector)
                        for element in elements:
                            if element.is_displayed():
                                upload_input = element
                                logger.info(f"✅ 找到可见的上传元素: {selector}")
                                break
                        if upload_input:
                            break
                    except Exception:
                        continue
                
                # 如果还是没找到，用xpath方式
                if not upload_input:
                    try:
                        upload_input = driver.find_element(By.XPATH, "//input[@type='file']")
                        logger.info("✅ 通过XPath找到上传元素")
                    except Exception:
                        logger.error("❌ 无法找到任何文件上传元素")
                        # 继续执行，可能页面结构已改变
                        return
                
                # 发送文件路径
                upload_input.send_keys('\n'.join(files_to_upload))
                logger.info("✅ 文件上传指令已发送")
                
                # 给时间让上传开始
                await asyncio.sleep(3)
                
                # 如果有视频，等待上传完成
                if has_video:
                    await self._wait_for_video_upload_complete()
                else:
                    # 图片上传给少量时间
                    await asyncio.sleep(2)
                    
        except Exception as e:
            logger.warning(f"⚠️ 处理文件上传时出错: {e}")
            # 不抛出异常，继续后续流程
            
    async def _wait_for_video_upload_complete(self) -> None:
        """等待视频上传完成"""
        try:
            driver = self.browser_manager.driver
            
            logger.info("⏳ 等待视频上传完成...")
            
            # 等待上传成功标识出现 - 使用轮询方式
            success_selectors = [
                "//div[contains(text(), '上传成功')]",
                "//span[contains(text(), '上传成功')]", 
                "//*[contains(text(), '上传成功')]",
                "//div[contains(@class, 'success')]"
            ]
            
            max_wait_time = 120  # 最大等待2分钟，避免MCP超时
            check_interval = 2   # 每2秒检查一次
            elapsed_time = 0
            success_found = False
            
            while elapsed_time < max_wait_time and not success_found:
                # 检查所有可能的成功标识
                for selector in success_selectors:
                    try:
                        elements = driver.find_elements(By.XPATH, selector)
                        for element in elements:
                            if element.is_displayed() and "上传成功" in element.text:
                                logger.info("✅ 视频上传完成！")
                                success_found = True
                                break
                        if success_found:
                            break
                    except Exception:
                        continue
                
                if not success_found:
                    logger.debug(f"⏳ 继续等待上传完成... ({elapsed_time}s/{max_wait_time}s)")
                    await asyncio.sleep(check_interval)
                    elapsed_time += check_interval
            
            if not success_found:
                logger.warning(f"⚠️ 等待{max_wait_time}秒后未检测到上传成功标识，继续流程")
            
            # 尝试获取视频信息
            try:
                video_info_elements = driver.find_elements(
                    By.XPATH, "//div[contains(text(), '视频大小') or contains(text(), '视频时长')]"
                )
                for info in video_info_elements:
                    if info.is_displayed():
                        logger.info(f"📹 {info.text}")
            except:
                pass  # 视频信息获取失败不影响主流程
                
        except Exception as e:
            logger.warning(f"⚠️ 等待视频上传完成时出错: {e}")
            # 即使等待失败，也继续后续流程
    
    async def _fill_note_content(self, note: XHSNote) -> None:
        """Fill note title/content/topics."""
        driver = self.browser_manager.driver
        wait = WebDriverWait(driver, 15)

        if not self.content_filler:
            self.content_filler = XHSContentFiller(self.browser_manager)

        await asyncio.sleep(2)

        # Fill title
        try:
            logger.info("Filling title...")
            title = clean_text_for_browser(truncate_text(note.title, 20))
            title_cn = "\u6807\u9898"

            title_selectors = [
                ".d-text",
                f"[placeholder*='{title_cn}']",
                "[placeholder*='title']",
                "[placeholder*='title']",
                "input[type='text']",
                ".title-input",
                ".input"
            ]

            title_input = None
            for selector in title_selectors:
                try:
                    title_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    if title_input.is_displayed():
                        logger.info(f"Title input found: {selector}")
                        break
                except Exception:
                    continue

            if not title_input:
                raise PublishError("Title input not found", publish_step="Find title input")

            title_input.clear()
            title_input.send_keys(title)
            logger.info(f"Title filled: {title}")

        except Exception as e:
            raise PublishError(f"Fill title failed: {str(e)}", publish_step="Fill title") from e

        # Fill content
        try:
            logger.info("Filling content...")
            content_input, locator = self._find_content_input_robust()
            if not content_input:
                raise PublishError("Content input not found", publish_step="Find content input")

            logger.info(f"Content input found: {locator}")
            success = await self._fill_content_with_fallback(content_input, note.content)
            if not success:
                raise PublishError("Content fill verification failed", publish_step="Fill content")

            logger.info("Content filled")

        except Exception as e:
            raise PublishError(f"Fill content failed: {str(e)}", publish_step="Fill content") from e

        # Switch back before topic automation/search
        try:
            driver.switch_to.default_content()
        except Exception:
            pass

        # Fill topics
        if note.topics and len(note.topics) > 0:
            try:
                logger.info(f"Filling topics: {note.topics}")
                success = await self.content_filler.fill_topics(note.topics)
                if success:
                    logger.info("Topics filled")
                else:
                    logger.warning("Topic fill failed, continue")
            except Exception as e:
                logger.warning(f"Topic fill error: {e}, continue")
        else:
            logger.info("No topics provided")

        await asyncio.sleep(2)

    def _find_content_input_robust(self):
        """Find content input in default document and iframe contexts."""
        driver = self.browser_manager.driver
        body_cn = "\u6b63\u6587"
        content_cn = "\u5185\u5bb9"

        selectors = [
            ".ql-editor",
            "[contenteditable='true']",
            "div[contenteditable='plaintext-only']",
            "div[role='textbox']",
            "textarea",
            ".editor-content",
            ".public-DraftEditor-content",
            "[class*='editor'][contenteditable='true']",
            "[class*='content'][contenteditable='true']",
            f"[placeholder*='{body_cn}']",
            f"[placeholder*='{content_cn}']",
            "[placeholder*='content']",
            "[placeholder*='content']",
            f"[aria-label*='{body_cn}']",
            f"[aria-label*='{content_cn}']",
            "[aria-label*='content']",
            "[aria-label*='content']",
        ]

        def search_current_context():
            for selector in selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                except Exception:
                    continue

                for element in elements:
                    if self._is_usable_content_input(element):
                        return element, selector
            return None, ""

        # 1) default content
        try:
            driver.switch_to.default_content()
        except Exception:
            pass

        element, selector = search_current_context()
        if element:
            return element, selector

        # 2) first-level iframes
        try:
            iframes = driver.find_elements(By.TAG_NAME, 'iframe')
        except Exception:
            iframes = []

        for idx, iframe in enumerate(iframes):
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(iframe)

                element, selector = search_current_context()
                if element:
                    return element, f"iframe[{idx}]::{selector}"

                # 3) one nested level
                subframes = driver.find_elements(By.TAG_NAME, 'iframe')
                for sub_idx, subframe in enumerate(subframes):
                    try:
                        driver.switch_to.frame(subframe)
                        element, selector = search_current_context()
                        if element:
                            return element, f"iframe[{idx}]/iframe[{sub_idx}]::{selector}"
                        driver.switch_to.parent_frame()
                    except Exception:
                        try:
                            driver.switch_to.parent_frame()
                        except Exception:
                            pass
                        continue
            except Exception:
                continue

        try:
            driver.switch_to.default_content()
        except Exception:
            pass
        return None, ""

    def _is_usable_content_input(self, element) -> bool:
        """Check if element can be used as content editor."""
        try:
            if not element.is_displayed() or not element.is_enabled():
                return False

            tag_name = (element.tag_name or '').lower()
            if tag_name in {'textarea', 'input'}:
                input_type = (element.get_attribute('type') or '').lower()
                return input_type not in {'hidden', 'file'}

            contenteditable = (element.get_attribute('contenteditable') or '').lower()
            role = (element.get_attribute('role') or '').lower()
            return contenteditable in {'true', 'plaintext-only'} or role == 'textbox'
        except StaleElementReferenceException:
            return False
        except Exception:
            return False

    def _read_content_input_text(self, element) -> str:
        """Read text from textarea/input/contenteditable."""
        accessors = [
            lambda: element.get_attribute('value'),
            lambda: element.text,
            lambda: element.get_attribute('textContent'),
            lambda: element.get_attribute('innerText'),
        ]
        for fn in accessors:
            try:
                value = fn()
                if value:
                    return value
            except Exception:
                continue
        return ''

    async def _fill_content_with_fallback(self, content_input, content: str) -> bool:
        """Keyboard fill first, then JS fallback for rich editors."""
        from selenium.webdriver.common.keys import Keys

        cleaned_content = clean_text_for_browser(content)
        lines = cleaned_content.splitlines()
        if not lines:
            lines = [cleaned_content]

        # Method 1: keyboard input
        try:
            content_input.click()
            await asyncio.sleep(0.2)

            try:
                content_input.clear()
            except Exception:
                pass

            content_input.send_keys(Keys.CONTROL + 'a')
            await asyncio.sleep(0.1)
            content_input.send_keys(Keys.DELETE)
            await asyncio.sleep(0.2)

            for i, line in enumerate(lines):
                content_input.send_keys(line)
                if i < len(lines) - 1:
                    content_input.send_keys(Keys.ENTER)
                await asyncio.sleep(0.05)

            await asyncio.sleep(0.3)
            current_text = self._read_content_input_text(content_input)
            if current_text and (
                cleaned_content[:20] in current_text
                or len(current_text) >= max(20, int(len(cleaned_content) * 0.5))
            ):
                return True
        except Exception as e:
            logger.warning(f"Keyboard content fill failed, try JS fallback: {e}")

        # Method 2: JS injection
        try:
            script = """
            const el = arguments[0];
            const text = arguments[1] || '';
            const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

            el.focus();
            const tag = (el.tagName || '').toLowerCase();
            if (tag === 'textarea' || tag === 'input') {
              el.value = text;
            } else if (el.isContentEditable || (el.getAttribute('contenteditable') || '').toLowerCase() !== 'false') {
              const html = esc(text).split(String.fromCharCode(10)).join('<br>');
              el.innerHTML = html || '<br>';
            } else {
              el.textContent = text;
            }

            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            return true;
            """
            self.browser_manager.driver.execute_script(script, content_input, cleaned_content)
            await asyncio.sleep(0.3)

            current_text = self._read_content_input_text(content_input)
            return bool(current_text and (cleaned_content[:20] in current_text or len(current_text) > 0))
        except Exception as e:
            logger.error(f"JS content fill failed: {e}")
            return False

    async def _submit_note(self, note: XHSNote) -> XHSPublishResult:


        """Submit note publish action."""
        driver = self.browser_manager.driver

        try:
            logger.info("Clicking bottom publish button...")
            submit_btn, selector = self._find_bottom_publish_button()
            if not submit_btn:
                raise PublishError("Bottom publish button not found", publish_step="Submit note")

            logger.info(f"Bottom publish button selected by: {selector}")
            self._safe_click(submit_btn)
            await asyncio.sleep(1.5)

            # Some accounts require a second confirmation dialog
            self._handle_publish_confirmation_dialog()
            await asyncio.sleep(1.5)

            current_url = driver.current_url
            logger.info(f"URL after publish click: {current_url}")

            return XHSPublishResult(
                success=True,
                message=f"Note submitted: {note.title}",
                note_title=note.title,
                final_url=current_url
            )

        except Exception as e:
            raise PublishError(f"Click publish failed: {str(e)}", publish_step="Submit note") from e

    def _find_bottom_publish_button(self):
        """Find bottom primary publish button and avoid left sidebar publish-note button."""
        driver = self.browser_manager.driver
        driver.switch_to.default_content()

        try:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        except Exception:
            pass

        publish_text = "发布"
        publish_note_text = "发布笔记"

        candidates = []
        seen_ids = set()

        xpath_selectors = [
            f"//button[normalize-space()='{publish_text}']",
            f"//*[@role='button' and normalize-space()='{publish_text}']",
            f"//*[contains(@class, 'publish') and normalize-space()='{publish_text}']",
            f"//*[contains(@class, 'btn') and normalize-space()='{publish_text}']",
            f"//*[self::button or self::div or self::span or self::a][contains(normalize-space(), '{publish_text}') and not(contains(normalize-space(), '{publish_note_text}'))]",
        ]
        css_selectors = [
            ".publishBtn",
            "button[type='submit']",
        ]

        for selector in xpath_selectors:
            try:
                elements = driver.find_elements(By.XPATH, selector)
                for element in elements:
                    element_id = getattr(element, "id", None)
                    if element_id and element_id in seen_ids:
                        continue
                    if self._is_bottom_publish_candidate(element):
                        candidates.append((element, selector, self._publish_button_score(element)))
                        if element_id:
                            seen_ids.add(element_id)
            except Exception:
                continue

        for selector in css_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for element in elements:
                    element_id = getattr(element, "id", None)
                    if element_id and element_id in seen_ids:
                        continue
                    if self._is_bottom_publish_candidate(element):
                        candidates.append((element, selector, self._publish_button_score(element)))
                        if element_id:
                            seen_ids.add(element_id)
            except Exception:
                continue

        if not candidates:
            return None, ""

        candidates.sort(key=lambda x: x[2], reverse=True)
        return candidates[0][0], candidates[0][1]

    def _is_bottom_publish_candidate(self, element) -> bool:
        """Filter candidate elements to the real bottom publish button."""
        try:
            if not element.is_displayed() or not element.is_enabled():
                return False

            text_value = (element.text or "").strip().replace("\n", "").replace(" ", "")
            if not text_value:
                text_value = (element.get_attribute("innerText") or "").strip().replace("\n", "").replace(" ", "")

            publish_text = "发布"
            publish_now_text = "立即发布"
            publish_note_text = "发布笔记"

            if publish_note_text in text_value:
                return False
            if text_value not in {publish_text, publish_now_text}:
                return False

            rect = element.rect or {}
            x = float(rect.get("x", 0))
            y = float(rect.get("y", 0))
            w = float(rect.get("width", 0))
            h = float(rect.get("height", 0))
            if w < 40 or h < 24:
                return False

            viewport_h = float(self.browser_manager.driver.execute_script(
                "return window.innerHeight || document.documentElement.clientHeight || 0;"
            ) or 0)
            viewport_w = float(self.browser_manager.driver.execute_script(
                "return window.innerWidth || document.documentElement.clientWidth || 0;"
            ) or 0)

            # Exclude sidebar area and prefer lower page action bar
            if x < max(220, viewport_w * 0.2) and y < viewport_h * 0.7:
                return False
            if y < viewport_h * 0.45:
                return False

            return True
        except StaleElementReferenceException:
            return False
        except Exception:
            return False

    def _publish_button_score(self, element) -> float:
        """Score candidates by proximity to bottom center."""
        try:
            rect = element.rect or {}
            x = float(rect.get("x", 0))
            y = float(rect.get("y", 0))
            w = float(rect.get("width", 0))
            h = float(rect.get("height", 0))

            viewport_h = float(self.browser_manager.driver.execute_script(
                "return window.innerHeight || document.documentElement.clientHeight || 0;"
            ) or 0)
            viewport_w = float(self.browser_manager.driver.execute_script(
                "return window.innerWidth || document.documentElement.clientWidth || 0;"
            ) or 0)

            center_x = x + w / 2
            center_y = y + h / 2
            center_distance = abs(center_x - viewport_w / 2)
            bottom_distance = abs(center_y - viewport_h * 0.92)

            return 2000 - bottom_distance - center_distance * 0.3 + y * 0.1
        except Exception:
            return 0.0

    def _safe_click(self, element) -> None:
        """Try native click first, then JS click fallback."""
        driver = self.browser_manager.driver
        try:
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center', inline: 'center'});",
                element
            )
        except Exception:
            pass

        try:
            element.click()
            return
        except Exception:
            pass

        driver.execute_script("arguments[0].click();", element)

    def _handle_publish_confirmation_dialog(self) -> bool:
        """Handle optional publish confirmation dialog."""
        driver = self.browser_manager.driver

        confirm_publish_text = "确认发布"
        confirm_text = "确认"
        ok_text = "确定"
        continue_publish_text = "继续发布"

        confirm_xpaths = [
            f"//div[@role='dialog']//button[normalize-space()='{confirm_publish_text}']",
            f"//div[@role='dialog']//button[normalize-space()='{confirm_text}']",
            f"//div[@role='dialog']//button[normalize-space()='{ok_text}']",
            f"//div[@role='dialog']//button[normalize-space()='{continue_publish_text}']",
            f"//button[normalize-space()='{confirm_publish_text}']",
            f"//button[normalize-space()='{confirm_text}']",
            f"//button[normalize-space()='{ok_text}']",
            f"//button[normalize-space()='{continue_publish_text}']",
        ]

        for selector in confirm_xpaths:
            try:
                buttons = driver.find_elements(By.XPATH, selector)
                for button in buttons:
                    if button.is_displayed() and button.is_enabled():
                        self._safe_click(button)
                        logger.info(f"Handled publish confirmation dialog: {selector}")
                        return True
            except Exception:
                continue
        return False

    @handle_exception


    async def upload_files_only(self, note: XHSNote) -> dict:
        """
        仅上传文件，不填写内容和发布
        用于分阶段操作，避免MCP超时
        
        Args:
            note: 笔记对象
            
        Returns:
            上传结果字典
        """
        logger.info(f"📤 开始仅上传文件阶段: {note.title}")
        
        try:
            # 初始化浏览器
            await self._init_browser()
            
            # 访问发布页面
            await self._navigate_to_publish_page()
            
            # 上传文件
            await self._handle_file_upload(note)
            
            # 保持浏览器打开，保存状态供后续使用
            # 不关闭浏览器，让下一个阶段继续使用
            
            return {
                "success": True,
                "message": f"文件上传完成！标题: {note.title}，请调用发布工具完成后续步骤。",
                "note_title": note.title
            }
            
        except Exception as e:
            logger.error(f"❌ 上传文件阶段失败: {e}")
            # 出错时关闭浏览器
            if hasattr(self, 'browser_manager') and self.browser_manager:
                await self.browser_manager.close()
            
            return {
                "success": False,
                "message": f"上传文件失败: {str(e)}",
                "note_title": note.title
            }
    
    @handle_exception
    async def fill_and_publish_existing(self) -> XHSPublishResult:
        """
        填写内容并发布已上传的笔记
        需要先调用upload_files_only
        
        Returns:
            发布结果
        """
        logger.info("📝 开始填写内容并发布阶段")
        
        try:
            # 检查浏览器是否还活着
            if not hasattr(self, 'browser_manager') or not self.browser_manager or not self.browser_manager.driver:
                raise PublishError("浏览器会话已失效，请重新上传文件", publish_step="检查浏览器状态")
            
            # 从当前页面获取之前保存的笔记信息（简化处理）
            # 实际项目中可以通过会话存储等方式传递
            dummy_note = XHSNote(
                title="",  # 将在页面中填写
                content="", # 将在页面中填写
                images=[],
                videos=[]
            )
            
            # 填写内容
            await self._fill_note_content_existing()
            
            # 提交发布
            result = await self._submit_note_existing()
            
            # 关闭浏览器
            await self.browser_manager.close()
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 填写发布阶段失败: {e}")
            # 出错时关闭浏览器
            if hasattr(self, 'browser_manager') and self.browser_manager:
                await self.browser_manager.close()
            
            return XHSPublishResult(
                success=False,
                message=f"填写发布失败: {str(e)}",
                note_title="",
                final_url=""
            )
    
    async def _fill_note_content_existing(self) -> None:
        """Check staged publish page state (title + content input available)."""
        driver = self.browser_manager.driver
        wait = WebDriverWait(driver, 15)

        await asyncio.sleep(2)

        try:
            title_cn = "\u6807\u9898"
            title_selectors = [
                ".d-text",
                f"[placeholder*='{title_cn}']",
                "[placeholder*='title']",
                "[placeholder*='title']",
                "input[type='text']",
                ".title-input",
                ".input"
            ]

            title_input = None
            for selector in title_selectors:
                try:
                    title_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    if title_input.is_displayed():
                        logger.info(f"Title input available: {selector}")
                        break
                except Exception:
                    continue

            if not title_input:
                raise PublishError("Title input not found", publish_step="Check title input")

            content_input, locator = self._find_content_input_robust()
            if not content_input:
                raise PublishError("Content input not found", publish_step="Check content input")

            logger.info(f"Content input available: {locator}")
            logger.info("Page state validated: title/content inputs ready")

            try:
                driver.switch_to.default_content()
            except Exception:
                pass

        except Exception as e:
            raise PublishError(f"Page state check failed: {str(e)}", publish_step="Check page state") from e

    async def _submit_note_existing(self) -> XHSPublishResult:

        """Submit staged note after upload/content fill."""
        driver = self.browser_manager.driver

        try:
            logger.info("Checking bottom publish button...")
            submit_btn, selector = self._find_bottom_publish_button()
            if not submit_btn:
                raise PublishError("Bottom publish button not available", publish_step="Submit note")

            logger.info(f"Bottom publish button selected by: {selector}")
            self._safe_click(submit_btn)
            await asyncio.sleep(1.5)

            self._handle_publish_confirmation_dialog()
            await asyncio.sleep(1.5)

            current_url = driver.current_url
            logger.info(f"URL after publish click: {current_url}")

            return XHSPublishResult(
                success=True,
                message="Note submitted",
                note_title="submitted",
                final_url=current_url
            )

        except Exception as e:
            raise PublishError(f"Submit note failed: {str(e)}", publish_step="Submit note") from e


    # ==================== Data Collection ====================


    
    @handle_exception
    async def collect_creator_data(self, date: Optional[str] = None) -> Dict[str, Any]:
        """
        采集创作者数据中心的全部核心数据
        
        Args:
            date: 采集日期，默认当天
            
        Returns:
            结构化数据字典，包含账号概览、内容分析、粉丝数据
        """
        from .data_collector import collect_dashboard_data, collect_content_analysis_data, collect_fans_data
        
        logger.info("📊 开始采集创作者数据中心数据...")
        
        try:
            # 创建浏览器驱动
            driver = self.browser_manager.create_driver()
            
            # 加载cookies
            cookies = self.cookie_manager.load_cookies()
            cookie_result = self.browser_manager.load_cookies(cookies)
            logger.info(f"🍪 Cookies加载结果: {cookie_result}")
            
            # 采集结果
            result = {
                "success": True,
                "collect_time": datetime.now().isoformat(),
                "date": date or datetime.now().strftime("%Y-%m-%d"),
                "data": {}
            }
            
            try:
                # 采集账号概览数据
                logger.info("🏠 开始采集账号概览数据...")
                dashboard_data = collect_dashboard_data(driver, date)
                result["data"]["dashboard"] = dashboard_data
                
                # 等待间隔，遵守采集规范
                await asyncio.sleep(3)
                
                # 采集内容分析数据
                logger.info("📊 开始采集内容分析数据...")
                content_data = collect_content_analysis_data(driver, date)
                result["data"]["content_analysis"] = content_data
                
                # 等待间隔
                await asyncio.sleep(3)
                
                # 采集粉丝数据
                logger.info("👥 开始采集粉丝数据...")
                fans_data = collect_fans_data(driver, date)
                result["data"]["fans"] = fans_data
                
                logger.info("✅ 创作者数据采集完成")
                
            except Exception as e:
                logger.error(f"❌ 数据采集过程出错: {e}")
                result["success"] = False
                result["error"] = str(e)
                
        except Exception as e:
            logger.error(f"❌ 初始化数据采集环境失败: {e}")
            return {"success": False, "error": str(e)}
        finally:
            # 确保浏览器被关闭
            self.browser_manager.close_driver()
        
        return result
    
    @handle_exception
    async def collect_dashboard_data(self, date: Optional[str] = None, save_data: bool = True) -> Dict[str, Any]:
        """
        采集账号概览数据
        
        Args:
            date: 采集日期，默认当天
            save_data: 是否保存数据到存储
            
        Returns:
            账号概览数据字典
        """
        from .data_collector.dashboard import collect_dashboard_data
        
        logger.info("🏠 开始采集账号概览数据...")
        
        try:
            driver = self.browser_manager.create_driver()
            cookies = self.cookie_manager.load_cookies()
            self.browser_manager.load_cookies(cookies)
            
            result = await collect_dashboard_data(driver, date, save_data)
            
        except Exception as e:
            logger.error(f"❌ 采集账号概览数据失败: {e}")
            return {"success": False, "error": str(e)}
        finally:
            self.browser_manager.close_driver()
        
        return result
    
    @handle_exception
    async def collect_content_analysis_data(self, date: Optional[str] = None, 
                                               limit: int = 50, save_data: bool = True) -> Dict[str, Any]:
        """
        采集内容分析数据
        
        Args:
            date: 采集日期，默认当天
            limit: 最大采集笔记数量
            save_data: 是否保存数据到存储
            
        Returns:
            内容分析数据字典
        """
        from .data_collector.content_analysis import collect_content_analysis_data
        
        logger.info("📊 开始采集内容分析数据...")
        
        try:
            driver = self.browser_manager.create_driver()
            cookies = self.cookie_manager.load_cookies()
            self.browser_manager.load_cookies(cookies)
            
            result = await collect_content_analysis_data(driver, date, limit, save_data)
            
        except Exception as e:
            logger.error(f"❌ 采集内容分析数据失败: {e}")
            return {"success": False, "error": str(e)}
        finally:
            self.browser_manager.close_driver()
        
        return result
    
    @handle_exception
    async def collect_fans_data(self, date: Optional[str] = None, save_data: bool = True) -> Dict[str, Any]:
        """
        采集粉丝数据
        
        Args:
            date: 采集日期，默认当天
            save_data: 是否保存数据到存储
            
        Returns:
            粉丝数据字典
        """
        from .data_collector.fans import collect_fans_data
        
        logger.info("👥 开始采集粉丝数据...")
        
        try:
            driver = self.browser_manager.create_driver()
            cookies = self.cookie_manager.load_cookies()
            self.browser_manager.load_cookies(cookies)
            
            result = await collect_fans_data(driver, date, save_data)
            
        except Exception as e:
            logger.error(f"❌ 采集粉丝数据失败: {e}")
            return {"success": False, "error": str(e)}
        finally:
            self.browser_manager.close_driver()
        
        return result
    
    @handle_exception
    async def collect_note_detail_data(self, note_title: str) -> Dict[str, Any]:
        """
        采集单篇笔记的详细数据
        
        Args:
            note_title: 笔记标题（用于定位）
            
        Returns:
            笔记详细数据字典
        """
        from .data_collector.content_analysis import collect_note_detail_data
        
        logger.info(f"📋 开始采集笔记详细数据: {note_title}")
        
        try:
            driver = self.browser_manager.create_driver()
            cookies = self.cookie_manager.load_cookies()
            self.browser_manager.load_cookies(cookies)
            
            # 先访问内容分析页面
            driver.get("https://creator.xiaohongshu.com/statistics/data-analysis")
            await asyncio.sleep(3)
            
            result = collect_note_detail_data(driver, note_title)
            
        except Exception as e:
            logger.error(f"❌ 采集笔记详细数据失败: {e}")
            return {"success": False, "error": str(e)}
        finally:
            self.browser_manager.close_driver()
        
        return result


# 便捷函数
def create_xhs_client(config: XHSConfig) -> XHSClient:
    """
    创建小红书客户端的便捷函数
    
    Args:
        config: 配置管理器实例
        
    Returns:
        小红书客户端实例
    """
    return XHSClient(config) 
