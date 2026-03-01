"""
小红书MCP服务器模块

提供MCP协议的服务器实现，支持AI客户端通过MCP协议与小红书交互
"""

import os
import json
import asyncio
import signal
import sys
import socket
import uuid
import time
from pathlib import Path
from typing import Dict, Any, List
from dataclasses import dataclass, asdict

from fastmcp import FastMCP

from ..core.config import XHSConfig
from ..core.exceptions import format_error_message, XHSToolkitError
from ..xiaohongshu.client import XHSClient
from ..xiaohongshu.public_analyzer import XHSPublicAnalyzer
from ..xiaohongshu.models import XHSNote
from ..utils.ai_media_generator import AIMediaGenerator
from ..utils.logger import get_logger, setup_logger
from ..data import storage_manager, data_scheduler
from ..auth.smart_auth_server import SmartAuthServer, create_smart_auth_server

logger = get_logger(__name__)


@dataclass
class PublishTask:
    """发布任务数据类"""
    task_id: str
    status: str  # "pending", "uploading", "filling", "publishing", "completed", "failed"
    note: XHSNote
    progress: int  # 0-100
    message: str
    result: Dict[str, Any] = None
    start_time: float = None
    end_time: float = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        # 移除note对象，避免序列化问题
        if 'note' in data:
            data['note_title'] = self.note.title
            data['note_has_images'] = bool(self.note.images)
            data['note_has_videos'] = bool(self.note.videos)
            del data['note']
        return data


class TaskManager:
    """任务管理器"""
    
    def __init__(self):
        self.tasks: Dict[str, PublishTask] = {}
        self.running_tasks: Dict[str, asyncio.Task] = {}
    
    def create_task(self, note: XHSNote) -> str:
        """创建新任务"""
        task_id = str(uuid.uuid4())[:8]  # 使用短ID
        task = PublishTask(
            task_id=task_id,
            status="pending",
            note=note,
            progress=0,
            message="任务已创建，准备开始",
            start_time=time.time()
        )
        self.tasks[task_id] = task
        logger.info(f"📋 创建新任务: {task_id} - {note.title}")
        return task_id
    
    def get_task(self, task_id: str) -> PublishTask:
        """获取任务"""
        return self.tasks.get(task_id)
    
    def update_task(self, task_id: str, status: str = None, progress: int = None, message: str = None, result: Dict = None):
        """更新任务状态"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            if status:
                task.status = status
            if progress is not None:
                task.progress = progress
            if message:
                task.message = message
            if result:
                task.result = result
            if status in ["completed", "failed"]:
                task.end_time = time.time()
            logger.info(f"📋 更新任务 {task_id}: {status} ({progress}%) - {message}")
    
    def remove_old_tasks(self, max_age_seconds: int = 3600):
        """移除超过指定时间的旧任务"""
        current_time = time.time()
        expired_tasks = []
        for task_id, task in self.tasks.items():
            if task.end_time and (current_time - task.end_time) > max_age_seconds:
                expired_tasks.append(task_id)
        
        for task_id in expired_tasks:
            del self.tasks[task_id]
            if task_id in self.running_tasks:
                self.running_tasks[task_id].cancel()
                del self.running_tasks[task_id]
            logger.info(f"🗑️ 清理过期任务: {task_id}")


class MCPServer:
    """MCP服务器管理器"""
    
    def __init__(self, config: XHSConfig):
        """
        初始化MCP服务器
        
        Args:
            config: 配置管理器实例
        """
        self.config = config
        self.xhs_client = XHSClient(config)
        self.public_analyzer = XHSPublicAnalyzer(config)
        self.ai_media_generator = AIMediaGenerator()
        self.mcp = FastMCP("小红书MCP服务器")
        self.task_manager = TaskManager()  # 添加任务管理器
        self.scheduler_initialized = False  # 调度器初始化标志
        self.auth_server = create_smart_auth_server(config)  # 智能认证服务器
        self._setup_tools()
        self._setup_resources()
        self._setup_prompts()

    def _build_hot_topics_content(self, keyword: str, hot_topics: List[Dict[str, Any]]) -> str:
        """将热点快照转换为可用于AI生成的正文描述。"""
        lines = [f"关键词：{keyword}", "热点列表："]
        for idx, item in enumerate(hot_topics[:8], start=1):
            topic = str(item.get("topic") or "").strip()
            score = item.get("score")
            if not topic:
                continue
            lines.append(f"{idx}. {topic}（热度分={score}）")
        lines.append("请围绕以上热点制作一张小红书封面图，风格要抓眼、信息层级清晰。")
        return "\n".join(lines)

    def _generate_hotspot_template_image(
        self,
        keyword: str,
        hot_topics: List[Dict[str, Any]],
        output_path: str = "",
    ) -> str:
        """
        当AI媒体生成不可用时，生成一张本地模板热点图（兜底）。
        """
        try:
            from PIL import Image, ImageDraw, ImageFont
        except Exception as e:
            raise ValueError(f"模板出图失败：缺少Pillow依赖: {e}") from e

        width, height = 1080, 1080
        img = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(img)

        # 橙红渐变背景，贴合“热点”视觉语义
        for y in range(height):
            ratio = y / max(height - 1, 1)
            r = int(255 - ratio * 45)
            g = int(110 - ratio * 40)
            b = int(60 + ratio * 30)
            draw.line([(0, y), (width, y)], fill=(r, g, b))

        font_paths = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]

        title_font = None
        text_font = None
        for fp in font_paths:
            try:
                title_font = ImageFont.truetype(fp, 72)
                text_font = ImageFont.truetype(fp, 38)
                break
            except Exception:
                continue
        if title_font is None or text_font is None:
            title_font = ImageFont.load_default()
            text_font = ImageFont.load_default()

        title = f"🔥 {keyword}热点速递"
        subtitle = "今日值得跟进的话题"
        draw.text((width // 2, 170), title, fill=(255, 255, 255), font=title_font, anchor="mm")
        draw.text((width // 2, 250), subtitle, fill=(255, 245, 245), font=text_font, anchor="mm")

        items = []
        for item in hot_topics[:4]:
            topic = str(item.get("topic") or "").strip()
            if topic:
                items.append(topic)
        if not items:
            items = ["热点追踪中", "建议稍后重试"]

        y = 410
        for idx, topic in enumerate(items, start=1):
            text = f"{idx}. {topic[:28]}"
            draw.text((130, y), text, fill=(255, 255, 255), font=text_font)
            y += 110

        draw.rectangle([100, height - 130, width - 100, height - 118], fill=(255, 255, 255))

        if not output_path:
            ts = time.strftime("%Y%m%d_%H%M%S", time.localtime())
            output_path = f"temp_images/hotspot_cover_{ts}.png"
        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        return str(out)
    
    async def _initialize_data_collection(self) -> None:
        """初始化数据采集功能"""
        if self.scheduler_initialized:
            return  # 已经初始化过了
            
        try:
            import os
            logger.info("📊 初始化数据采集功能...")
            
            # 检查cookies是否存在，数据采集需要登录状态
            cookies = self.xhs_client.cookie_manager.load_cookies()
            if not cookies:
                logger.warning("⚠️ 未找到cookies文件，跳过数据采集功能初始化")
                logger.info("💡 数据采集需要登录状态，请先运行: python xhs_toolkit.py cookie save")
                self.scheduler_initialized = False
                return
            
            logger.info(f"✅ 检测到 {len(cookies)} 个cookies，可以进行数据采集")
            
            # 初始化存储管理器
            storage_manager.initialize()
            storage_info = storage_manager.get_storage_info()
            logger.info(f"💾 存储配置: {storage_info['storage_types']}")
            
            # 检查是否启用自动采集
            enable_auto_collection = os.getenv('ENABLE_AUTO_COLLECTION', 'false').lower() == 'true'
            
            if enable_auto_collection:
                # 初始化调度器
                data_scheduler.initialize(self.xhs_client)
                
                # 启动调度器
                await data_scheduler.start()
                
                if data_scheduler.is_running():
                    job_info = data_scheduler.get_job_info()
                    logger.info("⏰ 数据采集调度器已启动")
                    
                    # 显示下次执行时间
                    if job_info.get('jobs'):
                        for job in job_info['jobs']:
                            next_run = job.get('next_run_time')
                            if next_run:
                                logger.info(f"📅 下次采集时间: {next_run}")
                else:
                    logger.warning("⚠️ 调度器启动失败")
            else:
                logger.info("📊 自动数据采集已禁用")
                
            self.scheduler_initialized = True
            
        except Exception as e:
            import traceback
            logger.error(f"❌ 数据采集功能初始化失败: {e}")
            logger.error(f"❌ 错误详情: {traceback.format_exc()}")
            self.scheduler_initialized = False
    
    def _setup_tools(self) -> None:
        """设置MCP工具"""
        
        @self.mcp.tool()
        async def test_connection() -> str:
            """
            测试MCP连接是否正常
            
            Returns:
                连接状态信息
            """
            logger.info("🧪 收到连接测试请求")
            try:
                import time
                import os
                current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
                
                # 检查配置
                config_status = self.config.to_dict()
                config_status["current_time"] = current_time
                
                # 添加数据采集状态
                config_status["data_collection"] = {
                    "scheduler_initialized": self.scheduler_initialized,
                    "auto_collection_enabled": os.getenv('ENABLE_AUTO_COLLECTION', 'false').lower() == 'true',
                    "storage_info": storage_manager.get_storage_info() if self.scheduler_initialized else None
                }
                
                logger.info(f"✅ 连接测试完成: {config_status}")
                
                result = {
                    "status": "success",
                    "message": "MCP连接正常！",
                    "config": config_status,
                    "timestamp": current_time
                }
                
                return json.dumps(result, ensure_ascii=False, indent=2)
                
            except Exception as e:
                error_msg = f"连接测试失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return error_msg
        
        @self.mcp.tool()
        async def generate_ai_media_by_content(
            content: str,
            media_type: str = "image",
            style: str = "小红书真实生活风",
            custom_prompt: str = "",
            image_count: int = 1,
            image_size: str = "1024x1536",
            video_size: str = "720x1280",
            video_seconds: int = 8,
            image_model: str = "",
            video_model: str = "",
        ) -> str:
            """
            根据正文自动生成高质量图片或视频，并返回可直接发布的本地路径。

            Args:
                content (str): 笔记正文
                media_type (str): 媒体类型，image 或 video
                style (str): 视觉风格描述
                custom_prompt (str): 自定义提示词（可选，会覆盖默认提示词模板）
                image_count (int): 图片数量（仅image模式生效，建议1-4）
                image_size (str): 图片尺寸，如 1024x1536
                video_size (str): 视频尺寸，如 720x1280
                video_seconds (int): 视频时长（秒）
                image_model (str): 图片模型（可选，默认读 OPENAI_IMAGE_MODEL）
                video_model (str): 视频模型（可选，默认读 OPENAI_VIDEO_MODEL）

            Returns:
                str: 生成结果JSON（含saved_paths绝对路径）
            """
            logger.info(
                f"🎨 生成AI媒体: media_type={media_type}, image_count={image_count}, video_seconds={video_seconds}"
            )

            try:
                result = await asyncio.to_thread(
                    self.ai_media_generator.generate_from_content,
                    content=content,
                    media_type=media_type,
                    style=style,
                    custom_prompt=custom_prompt,
                    image_count=image_count,
                    image_size=image_size,
                    video_size=video_size,
                    video_seconds=video_seconds,
                    image_model=image_model or None,
                    video_model=video_model or None,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                error_msg = f"AI媒体生成失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return json.dumps(
                    {
                        "success": False,
                        "message": error_msg,
                        "suggestion": "请检查 OPENAI_API_KEY、模型名、提示词和网络连接",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def smart_publish_note(title: str, content: str, images=None, videos=None, 
                                   topics=None, location: str = "",
                                   auto_generate_media: bool = False,
                                   media_type: str = "image",
                                   media_style: str = "小红书真实生活风",
                                   media_prompt: str = "",
                                   image_count: int = 1,
                                   image_size: str = "1024x1536",
                                   video_size: str = "720x1280",
                                   video_seconds: int = 8,
                                   image_model: str = "",
                                   video_model: str = "") -> str:
            """
            发布小红书笔记（支持多种输入格式）
            
            这是主要的笔记发布工具，支持更灵活的参数输入，可以处理来自不同平台的各种数据格式。
            
            Args:
                title (str): 笔记标题
                content (str): 笔记内容  
                images: 图片，支持格式：
                       - 本地路径："image.jpg" 或 ["/path/to/image.jpg"]
                       - 网络地址："https://example.com/image.jpg"
                       - 混合数组：["local.jpg", "https://example.com/img.jpg"]
                       - 逗号分隔字符串："a.jpg,b.jpg,c.jpg"
                videos: 视频路径（目前仅支持本地文件）
                topics: 话题，支持字符串或数组格式
                location (str, optional): 位置信息
                auto_generate_media (bool): 当未提供images/videos时，是否根据正文自动生成媒体
                media_type (str): 自动生成类型，image 或 video
                media_style (str): 自动生成的视觉风格
                media_prompt (str): 自动生成提示词（可选）
                image_count (int): 自动生成图片数量（image模式）
                image_size (str): 自动生成图片尺寸
                video_size (str): 自动生成视频尺寸
                video_seconds (int): 自动生成视频时长（秒）
                image_model (str): 自动生成图片模型（可选）
                video_model (str): 自动生成视频模型（可选）
            
            Returns:
                str: 任务ID和状态信息
                
            示例:
                # 使用网络图片
                smart_publish_note(
                    title="美食分享",
                    content="今天的美食",
                    images=["https://example.com/food.jpg"]
                )
                
            """
            logger.info(f"🚀 启动发布任务: 标题='{title}'")
            logger.debug(
                "📋 参数详情: "
                f"images={images}, videos={videos}, topics={topics}, "
                f"auto_generate_media={auto_generate_media}, media_type={media_type}"
            )
            
            try:
                generated_media_result = None
                if auto_generate_media and not images and not videos:
                    logger.info("🎨 未提供媒体文件，开始根据正文自动生成媒体")
                    generated_media_result = await asyncio.to_thread(
                        self.ai_media_generator.generate_from_content,
                        content=content,
                        media_type=media_type,
                        style=media_style,
                        custom_prompt=media_prompt,
                        image_count=image_count,
                        image_size=image_size,
                        video_size=video_size,
                        video_seconds=video_seconds,
                        image_model=image_model or None,
                        video_model=video_model or None,
                    )

                    generated_paths = generated_media_result.get("saved_paths", [])
                    if not generated_paths:
                        raise ValueError("自动生成媒体失败：未返回可用文件路径")

                    if (media_type or "image").strip().lower() == "video":
                        videos = generated_paths[:1]
                        logger.info(f"✅ 自动生成视频成功: {videos[0]}")
                    else:
                        images = generated_paths
                        logger.info(f"✅ 自动生成图片成功: {len(images)} 张")

                # 使用异步智能创建方法
                note = await XHSNote.async_smart_create(
                    title=title,
                    content=content,
                    topics=topics,
                    location=location,
                    images=images,
                    videos=videos
                )
                
                # 记录解析结果
                logger.info(f"✅ 智能解析结果: 图片{len(note.images) if note.images else 0}张, 视频{len(note.videos) if note.videos else 0}个, 话题{len(note.topics) if note.topics else 0}个")
                
                # 创建异步任务
                task_id = self.task_manager.create_task(note)
                
                # 启动后台任务
                async_task = asyncio.create_task(self._execute_publish_task(task_id))
                self.task_manager.running_tasks[task_id] = async_task
                
                result = {
                    "success": True,
                    "task_id": task_id,
                    "message": f"发布任务已启动，任务ID: {task_id}",
                    "next_step": f"请使用 check_task_status('{task_id}') 查看进度",
                    "parsing_result": {
                        "images_parsed": note.images if note.images else [],
                        "videos_parsed": note.videos if note.videos else [],
                        "topics_parsed": note.topics if note.topics else [],
                        "images_count": len(note.images) if note.images else 0,
                        "videos_count": len(note.videos) if note.videos else 0,
                        "topics_count": len(note.topics) if note.topics else 0,
                        "content_type": "图文" if note.images else "视频" if note.videos else "纯文本",
                    },
                    "auto_generated_media": generated_media_result if generated_media_result else None,
                }
                
                return json.dumps(result, ensure_ascii=False, indent=2)
                
            except Exception as e:
                error_msg = f"发布任务启动失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return json.dumps({
                    "success": False,
                    "message": error_msg,
                    "suggestion": "请检查输入格式，确保图片/视频路径正确；若开启自动生成请检查OPENAI_API_KEY与模型配置"
                }, ensure_ascii=False, indent=2)
        
        @self.mcp.tool()
        async def check_task_status(task_id: str) -> str:
            """
            检查发布任务状态
            
            Args:
                task_id (str): 任务ID
            
            Returns:
                str: 任务状态信息
            """
            logger.info(f"📊 检查任务状态: {task_id}")
            
            task = self.task_manager.get_task(task_id)
            if not task:
                return json.dumps({
                    "success": False,
                    "message": f"任务 {task_id} 不存在"
                }, ensure_ascii=False, indent=2)
            
            # 计算运行时间
            elapsed_time = 0
            if task.start_time:
                elapsed_time = int(time.time() - task.start_time)
            
            result = {
                "success": True,
                "task_id": task_id,
                "status": task.status,
                "progress": task.progress,
                "message": task.message,
                "elapsed_seconds": elapsed_time,
                "is_completed": task.status in ["completed", "failed"]
            }
            
            # 如果任务完成，包含结果
            if task.result:
                result["result"] = task.result
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        @self.mcp.tool()
        async def get_task_result(task_id: str) -> str:
            """
            获取已完成任务的结果
            
            Args:
                task_id (str): 任务ID
            
            Returns:
                str: 任务结果信息
            """
            logger.info(f"📋 获取任务结果: {task_id}")
            
            task = self.task_manager.get_task(task_id)
            if not task:
                return json.dumps({
                    "success": False,
                    "message": f"任务 {task_id} 不存在"
                }, ensure_ascii=False, indent=2)
            
            if task.status not in ["completed", "failed"]:
                return json.dumps({
                    "success": False,
                    "message": f"任务 {task_id} 尚未完成，当前状态: {task.status}",
                    "current_status": task.status,
                    "progress": task.progress
                }, ensure_ascii=False, indent=2)
            
            # 返回完整结果
            result = {
                "success": task.status == "completed",
                "task_id": task_id,
                "status": task.status,
                "message": task.message,
                "execution_time": int(task.end_time - task.start_time) if task.end_time and task.start_time else 0
            }
            
            if task.result:
                result["publish_result"] = task.result
            
            return json.dumps(result, ensure_ascii=False, indent=2)
        
        @self.mcp.tool()
        async def login_xiaohongshu(force_relogin: bool = False, quick_mode: bool = False) -> str:
            """
            智能登录小红书
            
            当用户说"登录小红书"时调用此工具。提供MCP专用的智能流程，无需用户交互确认。
            
            Args:
                force_relogin: 是否强制重新登录，即使当前状态有效
                quick_mode: 快速模式，降低验证要求以避免超时
                
            Returns:
                登录结果的JSON字符串
            """
            logger.info(f"🚀 MCP工具调用：智能小红书 (force_relogin={force_relogin}, quick_mode={quick_mode})")
            
            try:
                # 如果是快速模式，先检查是否已有cookies
                if quick_mode:
                    cookies_file = Path(self.config.cookies_file)
                    if cookies_file.exists():
                        logger.info("⚡ 快速模式：发现已有cookies，跳过登录")
                        return json.dumps({
                            "success": True,
                            "message": "✅ 快速模式：检测到已有cookies，跳过登录流程",
                            "action": "quick_skip",
                            "status": "valid",
                            "mode": "mcp_quick"
                        }, ensure_ascii=False, indent=2)
                
                # 使用MCP专用的智能模式
                result = await self.auth_server.smart_login(
                    interactive=False,
                    mcp_mode=True,
                    force_relogin=force_relogin,
                )
                
                # 格式化返回消息
                if result.get("success", False):
                    action = result.get("action", "unknown")
                    if action == "mcp_auto_login":
                        message = f"✅ {result['message']}\n🤖 MCP智能登录已完成，cookies已保存"
                    elif action == "skipped":
                        message = f"✅ {result['message']}\n💡 当前登录状态有效"
                    else:
                        message = f"✅ {result['message']}"
                else:
                    message = f"❌ {result['message']}\n🔧 请检查浏览器或网络连接"
                
                logger.info(f"✅ MCP自动登录结果: {result.get('action', 'unknown')}")
                return json.dumps({
                    "success": result.get("success", False),
                    "message": message,
                    "action": result.get("action", "unknown"),
                    "status": result.get("status", "unknown"),
                    "mode": "mcp_auto"
                }, ensure_ascii=False, indent=2)
                
            except Exception as e:
                error_msg = f"MCP自动登录执行失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return json.dumps({
                    "success": False,
                    "message": f"❌ {error_msg}",
                    "error": str(e),
                    "mode": "mcp_auto",
                    "suggestion": "可以尝试快速模式：login_xiaohongshu(quick_mode=True)"
                }, ensure_ascii=False, indent=2)
        
        @self.mcp.tool()
        async def relogin_xiaohongshu_account(
            creator_timeout_seconds: int = 240,
            web_timeout_seconds: int = 240,
        ) -> str:
            """
            重新登录并切换账号（双阶段）：
            1. 打开创作者中心登录页，不使用本地 cookies 登录
            2. 等待用户手动完成创作者中心登录
            3. 打开小红书官网登录页，不使用本地 cookies 登录
            4. 等待用户手动完成官网登录
            5. 合并并保存两侧 cookies 到本地

            适用场景：
            - “重新登录一下账号”
            - “我要切换小红书账号”
            - “更换账号并更新 cookies”
            """
            logger.info(
                "🔄 MCP工具调用：relogin_xiaohongshu_account("
                f"creator_timeout_seconds={creator_timeout_seconds}, "
                f"web_timeout_seconds={web_timeout_seconds})"
            )

            try:
                result = await asyncio.to_thread(
                    self.xhs_client.cookie_manager.relogin_for_account_switch,
                    creator_timeout_seconds,
                    web_timeout_seconds,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                error_msg = f"切号重登执行失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return json.dumps(
                    {
                        "success": False,
                        "message": error_msg,
                        "error": str(e),
                        "suggestion": "请检查浏览器是否可启动，并重试 relogin_xiaohongshu_account。",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def get_creator_data_analysis(allow_live_collection: bool = False) -> str:
            """
            获取并分析“我自己的创作者中心”数据（我的账号/我的内容/我的粉丝）。

            重要:
            - 该工具仅用于“我自己的创作者中心”数据。
            - 不用于分析其他公开账号；分析其他账号请使用 search_and_analyze_accounts。
            - 默认只读本地缓存，不会自动触发实时采集和登录流程。

            Args:
                allow_live_collection: 当本地无缓存时，是否允许进行一次实时采集（可能访问创作者中心页面）。

            Returns:
                str: 创作者数据分析结果 JSON
            """
            logger.info(
                f"📊 获取创作者数据用于分析 (allow_live_collection={allow_live_collection})"
            )

            try:
                cookies = self.xhs_client.cookie_manager.load_cookies()
                if not cookies:
                    return json.dumps(
                        {
                            "success": False,
                            "message": "未找到创作者中心 cookies，无法读取我的创作者数据。",
                            "suggestion": "如果要分析别的账号，请使用 search_and_analyze_accounts(keyword)。",
                        },
                        ensure_ascii=False,
                        indent=2,
                    )

                csv_storage = storage_manager.get_csv_storage()

                data_source = "cache"
                dashboard_data = await csv_storage.get_latest_data("dashboard", limit=100)
                content_data = await csv_storage.get_latest_data(
                    "content_analysis", limit=100
                )
                fans_data = await csv_storage.get_latest_data("fans", limit=100)

                cache_empty = not dashboard_data and not content_data and not fans_data
                if cache_empty:
                    if not allow_live_collection:
                        return json.dumps(
                            {
                                "success": False,
                                "message": "本地没有可分析的创作者缓存数据。",
                                "next_action": "如需实时采集，请调用 get_creator_data_analysis(allow_live_collection=True)。",
                                "for_other_accounts": "如要分析其他账号，请调用 search_and_analyze_accounts(keyword)。",
                            },
                            ensure_ascii=False,
                            indent=2,
                        )

                    auth_status = await self.auth_server.check_auth_status(force_check=True)
                    if auth_status.status.value != "valid":
                        return json.dumps(
                            {
                                "success": False,
                                "message": "当前创作者登录状态无效，已阻止实时采集，避免卡在登录页面。",
                                "auth_status": auth_status.status.value,
                                "auth_message": auth_status.message,
                                "suggestion": "先执行 login_xiaohongshu 后重试。",
                            },
                            ensure_ascii=False,
                            indent=2,
                        )

                    logger.info("📡 本地无缓存，开始一次实时采集创作者数据...")
                    try:
                        collect_result = await asyncio.wait_for(
                            self.xhs_client.collect_creator_data(),
                            timeout=120,
                        )
                    except asyncio.TimeoutError:
                        return json.dumps(
                            {
                                "success": False,
                                "message": "实时采集超时（120秒），已中止，避免长时间卡住。",
                                "suggestion": "确认创作者中心已登录后重试，或先使用缓存分析。",
                            },
                            ensure_ascii=False,
                            indent=2,
                        )

                    if not collect_result.get("success", False):
                        return json.dumps(
                            {
                                "success": False,
                                "message": "本地无缓存且实时采集失败。",
                                "collect_error": collect_result.get("error", "unknown"),
                                "suggestion": "请确认创作者中心登录状态正常后重试。",
                            },
                            ensure_ascii=False,
                            indent=2,
                        )

                    data_source = "live_collection"
                    dashboard_data = await csv_storage.get_latest_data("dashboard", limit=100)
                    content_data = await csv_storage.get_latest_data(
                        "content_analysis", limit=100
                    )
                    fans_data = await csv_storage.get_latest_data("fans", limit=100)

                storage_info = storage_manager.get_storage_info()

                result = {
                    "success": True,
                    "message": "创作者数据获取成功，可用于分析。",
                    "data_source": data_source,
                    "data_summary": {
                        "dashboard_records": len(dashboard_data),
                        "content_records": len(content_data),
                        "fans_records": len(fans_data),
                        "storage_info": storage_info,
                    },
                    "dashboard_data": dashboard_data,
                    "content_analysis_data": content_data,
                    "fans_data": fans_data,
                    "analysis_tips": {
                        "scope": "仅为我的创作者中心数据，不是公开全站数据。",
                        "other_accounts": "分析其他账号请使用 search_and_analyze_accounts。",
                    },
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                }

                return json.dumps(result, ensure_ascii=False, indent=2)

            except Exception as e:
                error_msg = f"获取创作者数据失败: {str(e)}"
                logger.error(f"❌ {error_msg}")
                return json.dumps(
                    {
                        "success": False,
                        "message": error_msg,
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def search_and_analyze_accounts(keyword: str, limit: int = 3) -> str:
            """
            搜索并分析小红书公开账号数据（主页搜索 + 批量主页分析）

            适用场景:
            - “查看某个账号/博主的数据”
            - “分析开店的小哲这类公开账号”
            - “对标账号分析”
            该工具走公开页面，不依赖创作者中心数据采集。

            Args:
                keyword: 关键词（昵称/账号线索）
                limit: 最多分析账号数量，范围1-10

            Returns:
                str: 结构化JSON分析结果
            """
            logger.info(f"🔎 MCP工具调用：search_and_analyze_accounts(keyword={keyword}, limit={limit})")
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.search_and_analyze_accounts,
                    keyword,
                    limit,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ search_and_analyze_accounts 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": f"search_and_analyze_accounts 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def analyze_note_detail(note_url: str) -> str:
            """
            分析某一条小红书笔记的详细数据（点赞/评论/收藏/分享/发布时间等）。

            Args:
                note_url: 笔记链接，支持 /explore/xxx 或 /user/profile/{uid}/{note_id} 格式

            Returns:
                str: 结构化JSON详情
            """
            logger.info(f"🧾 MCP工具调用：analyze_note_detail(note_url={note_url})")
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.analyze_note_detail,
                    note_url,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ analyze_note_detail 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "note_url": note_url,
                        "message": f"analyze_note_detail 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def like_note(note_url: str) -> str:
            """
            给指定小红书笔记点赞。
            Args:
                note_url: 笔记链接，支持 /explore/{note_id} 或 /user/profile/{uid}/{note_id}

            Returns:
                str: 结构化JSON结果
            """
            logger.info(f"👍 MCP工具调用：like_note(note_url={note_url})")
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.like_note,
                    note_url,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ like_note 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "note_url": note_url,
                        "message": f"like_note 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def comment_note(note_url: str, comment: str, auto_like: bool = False) -> str:
            """
            给指定小红书笔记发表评论。
            Args:
                note_url: 笔记链接
                comment: 评论内容
                auto_like: 评论前是否自动点赞

            Returns:
                str: 结构化JSON结果
            """
            logger.info(
                f"💬 MCP工具调用：comment_note(note_url={note_url}, auto_like={auto_like})"
            )
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.comment_note,
                    note_url,
                    comment,
                    auto_like,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ comment_note 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "note_url": note_url,
                        "message": f"comment_note 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def analyze_and_comment_note(
            note_url: str,
            auto_like: bool = True,
            comment_style: str = "friendly",
            custom_comment: str = "",
            max_comment_length: int = 60,
        ) -> str:
            """
            先分析目标笔记内容，再自动生成评论并发布；可选先点赞。
            Args:
                note_url: 笔记链接
                auto_like: 评论前是否自动点赞
                comment_style: 自动评论风格，支持 friendly/professional/concise
                custom_comment: 自定义评论，传入后将覆盖自动生成
                max_comment_length: 自动评论最大长度（16-120）

            Returns:
                str: 结构化JSON结果
            """
            logger.info(
                "🤖💬 MCP工具调用：analyze_and_comment_note("
                f"note_url={note_url}, auto_like={auto_like}, comment_style={comment_style})"
            )
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.analyze_and_comment_note,
                    note_url,
                    auto_like,
                    comment_style,
                    custom_comment,
                    max_comment_length,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ analyze_and_comment_note 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "note_url": note_url,
                        "message": f"analyze_and_comment_note 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def analyze_account_note_detail(
            keyword: str,
            account_rank: int = 1,
            note_index: int = 1,
            prefer_note_type: str = "video",
            max_scan: int = 8,
        ) -> str:
            """
            先按关键词找到账号，再分析该账号某条笔记的详细数据。

            典型场景：
            - “分析开店的小哲第一个视频数据”
            - “看这个博主第2条笔记的点赞评论”

            Args:
                keyword: 账号关键词
                account_rank: 搜索结果中的账号序号（从1开始）
                note_index: 账号主页中的笔记序号（从1开始）
                prefer_note_type: 期望笔记类型，可选 video/image/空
                max_scan: 从 note_index 开始最多向后扫描多少条，避免首条不可访问导致失败

            Returns:
                str: 结构化JSON详情
            """
            logger.info(
                "🧾 MCP工具调用：analyze_account_note_detail("
                f"keyword={keyword}, account_rank={account_rank}, note_index={note_index}, "
                f"prefer_note_type={prefer_note_type}, max_scan={max_scan})"
            )
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.analyze_account_note_detail,
                    keyword,
                    account_rank,
                    note_index,
                    prefer_note_type,
                    max_scan,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ analyze_account_note_detail 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": f"analyze_account_note_detail 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def get_hot_topics_snapshot(keyword: str = "热点", limit: int = 15) -> str:
            """
            获取热点话题快照（基于搜索结果页实时抓取）

            Args:
                keyword: 热点种子关键词
                limit: 返回话题数量，范围1-50

            Returns:
                str: 热点话题JSON快照
            """
            logger.info(f"📈 MCP工具调用：get_hot_topics_snapshot(keyword={keyword}, limit={limit})")
            try:
                result = await asyncio.to_thread(
                    self.public_analyzer.get_hot_topics_snapshot,
                    keyword,
                    limit,
                )
                return json.dumps(result, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"❌ get_hot_topics_snapshot 执行失败: {e}")
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": f"get_hot_topics_snapshot 执行失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

        @self.mcp.tool()
        async def generate_hot_topics_image(
            keyword: str = "热点",
            limit: int = 15,
            style: str = "小红书热点封面，视觉冲击力强，信息清晰",
            custom_prompt: str = "",
            image_size: str = "1024x1536",
            fallback_template: bool = True,
        ) -> str:
            """
            一键完成：抓取热点 + 生成配图。

            默认优先使用AI模型出图；若未配置API Key或AI出图失败，可回退到本地模板图。

            Args:
                keyword: 热点关键词
                limit: 抓取话题数量，范围1-50
                style: AI出图风格
                custom_prompt: 自定义提示词（可选）
                image_size: AI图片尺寸
                fallback_template: AI失败时是否回退本地模板图

            Returns:
                str: 结果JSON，包含图片绝对路径
            """
            logger.info(
                f"🖼️ MCP工具调用：generate_hot_topics_image(keyword={keyword}, limit={limit}, fallback_template={fallback_template})"
            )

            try:
                snapshot = await asyncio.to_thread(
                    self.public_analyzer.get_hot_topics_snapshot,
                    keyword,
                    limit,
                )
            except Exception as e:
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": f"抓取热点失败: {str(e)}",
                    },
                    ensure_ascii=False,
                    indent=2,
                )

            if not snapshot.get("success"):
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": "热点抓取失败",
                        "snapshot": snapshot,
                    },
                    ensure_ascii=False,
                    indent=2,
                )

            hot_topics = snapshot.get("hot_topics", [])
            content_seed = self._build_hot_topics_content(keyword, hot_topics)
            effective_prompt = (
                custom_prompt.strip()
                if custom_prompt and custom_prompt.strip()
                else (
                    "请基于热点内容做一张可直接发小红书的高点击封面图，"
                    "主标题突出、视觉层级清晰、移动端阅读友好。"
                )
            )

            ai_error = None
            try:
                media_result = await asyncio.to_thread(
                    self.ai_media_generator.generate_from_content,
                    content=content_seed,
                    media_type="image",
                    style=style,
                    custom_prompt=effective_prompt,
                    image_count=1,
                    image_size=image_size,
                )
                return json.dumps(
                    {
                        "success": True,
                        "keyword": keyword,
                        "snapshot_at": snapshot.get("snapshot_at"),
                        "hot_topics_used": hot_topics[:8],
                        "generation_mode": "ai",
                        "image_path": media_result.get("saved_paths", [None])[0],
                        "media_result": media_result,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            except Exception as e:
                ai_error = str(e)
                logger.warning(f"⚠️ AI热点出图失败: {ai_error}")

            if not fallback_template:
                suggestion = None
                if ai_error and "billing_hard_limit_reached" in ai_error:
                    suggestion = "OpenAI账户额度已达上限，请先充值/提高预算后重试。"
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": "AI热点出图失败，且已禁用模板兜底",
                        "ai_error": ai_error,
                        "suggestion": suggestion,
                    },
                    ensure_ascii=False,
                    indent=2,
                )

            try:
                template_path = await asyncio.to_thread(
                    self._generate_hotspot_template_image,
                    keyword,
                    hot_topics,
                )
                return json.dumps(
                    {
                        "success": True,
                        "keyword": keyword,
                        "snapshot_at": snapshot.get("snapshot_at"),
                        "hot_topics_used": hot_topics[:8],
                        "generation_mode": "template_fallback",
                        "image_path": template_path,
                        "ai_error": ai_error,
                        "message": "AI不可用，已自动回退为本地模板出图",
                        "suggestion": "若想使用AI高质量出图，请检查OpenAI账户余额/预算、模型可用性及API参数。",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            except Exception as e:
                return json.dumps(
                    {
                        "success": False,
                        "keyword": keyword,
                        "message": f"热点图生成失败: {str(e)}",
                        "ai_error": ai_error,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
        
    
    async def _execute_publish_task(self, task_id: str) -> None:
        """
        执行发布任务的后台逻辑
        
        Args:
            task_id: 任务ID
        """
        task = self.task_manager.get_task(task_id)
        if not task:
            logger.error(f"❌ 任务 {task_id} 不存在")
            return
        
        try:
            # 阶段0：快速验证登录状态（仅检查cookies存在性）
            self.task_manager.update_task(task_id, status="validating", progress=5, message="正在快速验证登录状态...")
            
            try:
                # 只检查cookies文件是否存在，避免重复的详细验证
                cookies_file = Path(self.config.cookies_file)
                if not cookies_file.exists():
                    self.task_manager.update_task(
                        task_id, 
                        status="failed", 
                        progress=0, 
                        message="❌ 未找到登录cookies，请先登录小红书",
                        result={
                            "success": False,
                            "error_type": "auth_required",
                            "user_action_required": "需要登录小红书",
                            "suggested_command": "请对AI说：'登录小红书'"
                        }
                    )
                    logger.warning(f"⚠️ 任务 {task_id} 因缺少cookies而停止")
                    return
                
                # 快速验证通过，继续发布流程
                self.task_manager.update_task(task_id, status="initializing", progress=10, message="✅ 登录状态验证通过，正在初始化浏览器...")
                
            except Exception as e:
                logger.error(f"❌ 登录状态验证出错: {e}")
                self.task_manager.update_task(
                    task_id, 
                    status="failed", 
                    progress=0, 
                    message=f"❌ 登录状态验证出错: {str(e)}",
                    result={
                        "success": False,
                        "error_type": "validation_error",
                        "error": str(e),
                        "suggested_action": "请重新登录小红书后重试"
                    }
                )
                return
            
            # 阶段1：初始化浏览器
            # 创建新的客户端实例，避免并发冲突
            client = XHSClient(self.config)
            
            # 阶段2：上传文件
            if task.note.images or task.note.videos:
                self.task_manager.update_task(task_id, status="uploading", progress=20, message="正在上传文件...")
                
                # 执行发布过程
                result = await client.publish_note(task.note)
                
                if result.success:
                    self.task_manager.update_task(
                        task_id, 
                        status="completed", 
                        progress=100, 
                        message="发布成功！",
                        result=result.to_dict()
                    )
                else:
                    self.task_manager.update_task(
                        task_id, 
                        status="failed", 
                        progress=0, 
                        message=f"发布失败: {result.message}",
                        result=result.to_dict()
                    )
            else:
                # 没有文件的快速发布
                self.task_manager.update_task(task_id, status="publishing", progress=60, message="正在发布笔记...")
                
                result = await client.publish_note(task.note)
                
                if result.success:
                    self.task_manager.update_task(
                        task_id, 
                        status="completed", 
                        progress=100, 
                        message="发布成功！",
                        result=result.to_dict()
                    )
                else:
                    self.task_manager.update_task(
                        task_id, 
                        status="failed", 
                        progress=0, 
                        message=f"发布失败: {result.message}",
                        result=result.to_dict()
                    )
                
        except Exception as e:
            error_msg = f"任务执行失败: {str(e)}"
            logger.error(f"❌ 任务 {task_id} 执行失败: {e}")
            self.task_manager.update_task(
                task_id, 
                status="failed", 
                progress=0, 
                message=error_msg,
                result={"success": False, "message": error_msg}
            )
        finally:
            # 清理运行任务记录
            if task_id in self.task_manager.running_tasks:
                del self.task_manager.running_tasks[task_id]

    def _setup_resources(self) -> None:
        """设置MCP资源"""
        
        @self.mcp.resource("xhs://config")
        def get_xhs_config() -> str:
            """获取小红书MCP服务器配置信息"""
            config_info = self.config.to_dict()
            config_info["server_status"] = "running"
            return json.dumps(config_info, ensure_ascii=False, indent=2)
        
        @self.mcp.resource("xhs://help")
        def get_xhs_help() -> str:
            """获取小红书MCP服务器使用帮助"""
            help_text = """
# 小红书MCP服务器使用帮助

## 可用工具

### 1. test_connection
- 功能: 测试MCP连接
- 参数: 无

### 2. smart_publish_note
- 功能: 发布小红书笔记（支持本地路径、网络图片、自动生成媒体）
- 参数:
  - title: 笔记标题
  - content: 笔记内容
  - images: 图片路径（逗号分隔多个路径）
  - videos: 视频路径（逗号分隔多个路径）
  - topics: 话题（字符串或数组）
  - location: 位置信息
  - auto_generate_media: 未提供媒体时是否根据正文自动生成
  - media_type: 自动生成类型（image 或 video）
  - media_style: 自动生成视觉风格
  - media_prompt: 自动生成提示词（可选）

### 3. generate_ai_media_by_content
- 功能: 根据正文直接生成高质量图片或视频，并返回本地绝对路径
- 参数:
  - content: 正文内容
  - media_type: image/video
  - style: 风格描述
  - custom_prompt: 自定义提示词（可选）
  - image_count/image_size: 图片参数
  - video_seconds/video_size: 视频参数
  - image_model/video_model: 模型名（可选）

### 4. check_task_status
- 功能: 检查发布任务状态
- 参数:
  - task_id: 任务ID

### 5. get_task_result
- 功能: 获取已完成任务的结果
- 参数:
  - task_id: 任务ID

### 6. login_xiaohongshu
- 功能: 智能登录小红书

### 7. get_creator_data_analysis
- 功能: 获取并分析“我的创作者中心”数据

### 8. search_and_analyze_accounts
- 功能: 搜索并分析公开账号数据

### 9. analyze_note_detail
- 功能: 按笔记链接分析详细数据（点赞/评论/收藏/分享/发布时间等）
- 参数:
  - note_url: 笔记链接（支持 /explore/ 或 /user/profile/{uid}/{note_id}）

### 10. analyze_account_note_detail
- 功能: 按账号关键词 + 序号分析某条笔记详情
- 参数:
  - keyword: 账号关键词
  - account_rank: 第几个账号
  - note_index: 第几条笔记
  - prefer_note_type: video/image/空
  - max_scan: 向后扫描条数（处理前几条不可访问场景）

### 11. get_hot_topics_snapshot
- 功能: 获取热点话题快照

### 12. generate_hot_topics_image
- 功能: 一键抓热点并生成配图（AI优先，失败可模板兜底）
- 参数:
  - keyword: 热点关键词
  - limit: 抓取数量
  - style: 出图风格
  - custom_prompt: 自定义提示词（可选）
  - image_size: 图片尺寸
  - fallback_template: AI失败时是否模板兜底

## 可用资源

- xhs://config - 查看服务器配置
- xhs://help - 查看此帮助信息

## 环境变量

- CHROME_PATH: Chrome浏览器路径
- WEBDRIVER_CHROME_DRIVER: ChromeDriver路径
- COOKIES_FILE: Cookies文件路径
- OPENAI_API_KEY: AI图片/视频生成密钥
- OPENAI_BASE_URL: AI接口地址（默认 https://api.openai.com/v1）
- OPENAI_IMAGE_MODEL: 默认图片模型（默认 gpt-image-1）
- OPENAI_VIDEO_MODEL: 默认视频模型（默认 sora-2）
- AI_MEDIA_OUTPUT_DIR: 自动生成媒体保存目录
"""
            return help_text
    
    def _setup_prompts(self) -> None:
        """设置MCP提示词"""
        
        @self.mcp.prompt()
        def xiaohongshu_content_creation(topic: str, style: str = "生活分享") -> str:
            """
            小红书内容创作助手
            
            Args:
                topic: 内容主题
                style: 写作风格（生活分享、美妆护肤、美食探店、旅行攻略等）
            
            Returns:
                内容创作提示词
            """
            prompt = f"""
你是一位拥有百万粉丝的小红书资深创作者，擅长捕捉热点、制造共鸣，并精通小红书特有的“网感”表达。
请帮我创作一篇关于“{topic}”的小红书笔记，整体风格定位为“{style}”。

### 核心要求：
1. **爆款标题（提供3个选项）**：
   - 必须包含吸睛的Emoji，善用“救命”、“谁懂啊”、“封神”、“绝绝子”等情绪化词汇或利益点。
   - 针对不同逻辑：一个好奇钩子型，一个干货直给型，一个情感共鸣型。

2. **正文内容（小红书排版规范）**：
   - **首句抓人**：第一句话就要抓住用户注意力，建立场景感。
   - **分段明确**：多使用短句，多换行，避免大段文字。
   - **丰富表情**：在每段开头、结尾或关键动词处插入契合语境的Emoji（如 ✨, 💡, ✅, ⚠️, 🥐, 🌈 等），让视觉感更活泼。
   - **人设口吻**：语气要亲切、自然，像是在跟好朋友聊天（如使用“宝子们”、“姐妹们”、“亲测好用”等），拒绝干巴巴的说明书式表达。
   - **干货输出**：内容要有实操性或高度共鸣，给读者一个点赞收藏的理由。

3. **互动设计**：
   - 结尾必须包含一个引导互动的提问，激发用户在评论区留言。

4. **精选标签**：
   - 整理 5-10 个精准标签，包含：#主题关键词 #小红书成长笔记 #我的私藏好物 #生活碎片 等，并在最后添加一个独特的小众标签。

5. **字数建议**：
   - 精简有力，控制在 300-600 字之间。

### 请按以下格式输出：

【爆款标题】
1. [标题选项1]
2. [标题选项2]
3. [标题选项3]

【正文】
[在这里按照上述排版规范写正文内容，注意Emoji的使用和分段]

【标签】
[在这里列出标签，以#开头]

【互动指南】
[建议的评论区第一条回复模板，以及回复话术建议]
"""
            return prompt
    
    def _setup_signal_handlers(self) -> None:
        """设置信号处理器"""
        def signal_handler(signum, frame):
            logger.info("👋 收到停止信号，正在优雅关闭服务器...")
            # 清理资源
            try:
                # 停止数据采集调度器
                if self.scheduler_initialized and data_scheduler.is_running():
                    logger.info("🧹 停止数据采集调度器...")
                    asyncio.run(data_scheduler.stop())
                
                # 清理浏览器实例
                if hasattr(self.xhs_client, 'browser_manager') and self.xhs_client.browser_manager.is_initialized:
                    logger.info("🧹 清理残留的浏览器实例...")
                    self.xhs_client.browser_manager.close_driver()
            except Exception as cleanup_error:
                logger.warning(f"⚠️ 清理资源时出错: {cleanup_error}")
            
            logger.info("✅ 服务器已停止")
            os._exit(0)  # 强制退出避免ASGI错误
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def start_stdio(self) -> None:
        """启动stdio模式的MCP服务器（用于Claude Desktop）"""
        # 设置日志只输出到stderr，避免干扰stdio通信
        import sys
        from ..utils.logger import setup_logger, get_logger

        # Ensure loguru writes to configured absolute log path.
        setup_logger(self.config.log_level, self.config.log_file)
        
        # 重新配置日志，只输出到stderr
        import logging
        root_logger = logging.getLogger()
        root_logger.handlers = []
        
        stderr_handler = logging.StreamHandler(sys.stderr)
        stderr_handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(message)s'))
        root_logger.addHandler(stderr_handler)
        root_logger.setLevel(getattr(logging, self.config.log_level.upper()))
        
        logger.info("🚀 启动MCP服务器（stdio模式）...")
        
        # 验证配置
        validation = self.config.validate_config()
        if not validation["valid"]:
            logger.error("❌ 配置验证失败:")
            for issue in validation["issues"]:
                logger.error(f"   • {issue}")
            return
        
        logger.info("✅ 配置验证通过")

        if not self.config.openai_api_key:
            logger.warning("⚠️ 未配置 OPENAI_API_KEY：AI出图/视频将不可用，热点出图会走模板兜底")
        
        # 工具已在__init__中注册
        logger.info(f"🎯 MCP工具列表:")
        for tool in [
            "test_connection",
            "smart_publish_note",
            "generate_ai_media_by_content",
            "generate_hot_topics_image",
            "analyze_note_detail",
            "like_note",
            "comment_note",
            "analyze_and_comment_note",
            "analyze_account_note_detail",
            "check_task_status",
            "get_task_result",
            "login_xiaohongshu",
            "relogin_xiaohongshu_account",
            "get_creator_data_analysis",
            "search_and_analyze_accounts",
            "get_hot_topics_snapshot",
        ]:
            logger.info(f"   • {tool}")
        
        # 初始化数据采集（如果启用）
        try:
            cookies = self.xhs_client.cookie_manager.load_cookies()
            if cookies and os.getenv('ENABLE_AUTO_COLLECTION', 'false').lower() == 'true':
                logger.info("📊 初始化数据采集功能...")
                # stdio模式下使用无头浏览器
                self.xhs_client.browser_manager.headless = True
                asyncio.run(self._initialize_data_collection())
            else:
                logger.info("ℹ️ 数据采集功能未启用")
        except Exception as e:
            logger.warning(f"⚠️ 数据采集功能初始化失败: {e}")
        
        # 使用stdio transport
        logger.info("🎯 MCP工具已注册，等待客户端连接...")
        self.mcp.run(transport="stdio", show_banner=False)
    
    def start(self) -> None:
        """启动MCP服务器"""
        logger.info("🚀 启动小红书 MCP 服务器...")
        
        # 设置日志级别
        setup_logger(self.config.log_level, self.config.log_file)
        
        # 验证配置
        logger.info("🔍 验证配置...")
        validation = self.config.validate_config()
        
        if not validation["valid"]:
            logger.error("❌ 配置验证失败:")
            for issue in validation["issues"]:
                logger.error(f"   • {issue}")
            logger.error("💡 请检查 .env 文件配置")
            return
        
        logger.info("✅ 配置验证通过")

        if not self.config.openai_api_key:
            logger.warning("⚠️ 未配置 OPENAI_API_KEY：AI出图/视频将不可用，热点出图会走模板兜底")
        
        # 设置信号处理
        self._setup_signal_handlers()
        
        # 获取本机IP地址
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.254.254.254", 80))
            local_ip = s.getsockname()[0]
            s.close()
            logger.info(f"📡 本机IP地址: {local_ip}")
        except Exception:
            local_ip = "未知"
            
        logger.info(f"🚀 启动SSE服务器 (端口{self.config.server_port})")
        logger.info("📡 可通过以下地址访问:")
        logger.info(f"   • http://localhost:{self.config.server_port}/sse (本机)")
        if local_ip != "未知":
            logger.info(f"   • http://{local_ip}:{self.config.server_port}/sse (内网)")
        
        logger.info("🎯 MCP工具列表:")
        logger.info("   • test_connection - 测试MCP连接")
        logger.info("   • smart_publish_note - 发布小红书笔记（支持智能路径解析）")
        logger.info("   • generate_ai_media_by_content - 根据正文生成高质量图片/视频")
        logger.info("   • generate_hot_topics_image - 一键抓热点并生成配图")
        logger.info("   • analyze_note_detail - 按笔记链接分析点赞/评论等详细数据")
        logger.info("   • like_note - 给目标笔记点赞")
        logger.info("   • comment_note - 给目标笔记评论（可选自动点赞）")
        logger.info("   • analyze_and_comment_note - 分析笔记后自动生成评论并发布")
        logger.info("   • analyze_account_note_detail - 按账号+序号分析某条笔记详细数据")
        logger.info("   • check_task_status - 检查发布任务状态")
        logger.info("   • get_task_result - 获取已完成任务的结果")
        logger.info("   • login_xiaohongshu - 智能登录小红书")
        logger.info("   • get_creator_data_analysis - 获取创作者数据用于分析")
        logger.info("   • search_and_analyze_accounts - 搜索并分析公开账号数据")
        logger.info("   • get_hot_topics_snapshot - 获取热点话题快照")
        
        logger.info("🔧 按 Ctrl+C 停止服务器")
        logger.info("💡 终止时的ASGI错误信息是正常现象，可以忽略")
        
        # 初始化数据采集功能（无头模式）
        logger.info("📊 初始化数据采集功能（无头模式）...")
        try:
            asyncio.run(self._initialize_data_collection())
            if self.scheduler_initialized:
                logger.info("✅ 数据采集功能初始化完成（无头模式）")
            else:
                logger.info("ℹ️ 数据采集功能未启用或初始化失败")
        except Exception as e:
            logger.warning(f"⚠️ 数据采集功能初始化失败: {e}")
        
        try:
            # 使用FastMCP内置的run方法，禁用uvicorn的日志以避免干扰MCP通信
            import logging
            logging.getLogger("uvicorn").setLevel(logging.WARNING)
            logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
            
            self.mcp.run(transport="sse", port=self.config.server_port, host=self.config.server_host)
            
        except KeyboardInterrupt:
            logger.info("👋 收到停止信号，正在关闭服务器...")
        except Exception as e:
            logger.error(f"❌ 服务器启动失败: {e}")
            raise
        finally:
            # 清理资源
            try:
                # 停止数据采集调度器
                if self.scheduler_initialized and data_scheduler.is_running():
                    logger.info("🧹 停止数据采集调度器...")
                    asyncio.run(data_scheduler.stop())
                
                # 清理浏览器实例
                if hasattr(self.xhs_client, 'browser_manager') and self.xhs_client.browser_manager.is_initialized:
                    logger.info("🧹 清理残留的浏览器实例...")
                    self.xhs_client.browser_manager.close_driver()
            except Exception as cleanup_error:
                logger.warning(f"⚠️ 清理资源时出错: {cleanup_error}")
            
            logger.info("✅ 服务器已停止")


# 便捷函数
def create_mcp_server(config: XHSConfig) -> MCPServer:
    """
    创建MCP服务器的便捷函数
    
    Args:
        config: 配置管理器实例
        
    Returns:
        MCP服务器实例
    """
    return MCPServer(config)


def main():
    """主函数入口"""
    import sys
    from ..core.config import XHSConfig
    
    config = XHSConfig()
    server = MCPServer(config)
    
    # 检查是否通过stdio启动（Claude Desktop使用）
    if len(sys.argv) > 1 and sys.argv[1] == "--stdio":
        # 使用stdio模式
        server.start_stdio()
    else:
        # 默认使用SSE模式（用于其他客户端）
        server.start()


if __name__ == "__main__":
    main() 

