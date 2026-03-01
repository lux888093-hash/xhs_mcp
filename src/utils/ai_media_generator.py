"""
AI媒体生成模块

基于OpenAI官方图像/视频API，根据正文自动生成高质量配图或视频。
"""

import base64
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from .logger import get_logger

logger = get_logger(__name__)


class AIMediaGenerator:
    """AI媒体生成器（图片 + 视频）"""

    def __init__(self, output_dir: Optional[str] = None):
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.openai_base_url = (
            os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
        )
        self.default_image_model = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1").strip() or "gpt-image-1"
        self.default_video_model = os.getenv("OPENAI_VIDEO_MODEL", "sora-2").strip() or "sora-2"

        configured_output_dir = output_dir or os.getenv(
            "AI_MEDIA_OUTPUT_DIR", "temp_images/ai_generated"
        )
        self.output_dir = Path(configured_output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_from_content(
        self,
        content: str,
        media_type: str = "image",
        style: str = "小红书真实生活风",
        custom_prompt: str = "",
        image_count: int = 1,
        image_size: str = "1024x1536",
        video_size: str = "720x1280",
        video_seconds: int = 8,
        image_model: Optional[str] = None,
        video_model: Optional[str] = None,
        timeout_seconds: int = 420,
    ) -> Dict[str, Any]:
        """
        根据正文生成媒体文件，并返回本地绝对路径。
        """
        self._ensure_api_key()

        normalized_type = (media_type or "image").strip().lower()
        if normalized_type not in {"image", "video"}:
            raise ValueError(f"不支持的media_type: {media_type}，仅支持 image/video")

        prompt = self._build_prompt(
            content=content,
            media_type=normalized_type,
            style=style,
            custom_prompt=custom_prompt,
        )

        if normalized_type == "image":
            return self._generate_images(
                prompt=prompt,
                model=image_model or self.default_image_model,
                image_count=image_count,
                image_size=image_size,
            )

        return self._generate_video(
            prompt=prompt,
            model=video_model or self.default_video_model,
            video_size=video_size,
            video_seconds=video_seconds,
            timeout_seconds=timeout_seconds,
        )

    def _generate_images(
        self,
        prompt: str,
        model: str,
        image_count: int,
        image_size: str,
    ) -> Dict[str, Any]:
        logger.info(f"🖼️ 开始生成图片，模型: {model}, 数量: {image_count}, 尺寸: {image_size}")
        image_count = max(1, min(int(image_count), 4))

        payload = {
            "model": model,
            "prompt": prompt,
            "size": image_size,
            "n": image_count,
        }

        # Prefer the current images endpoint; fall back to generations for older compatibility.
        response = requests.post(
            f"{self.openai_base_url}/images",
            headers=self._headers(json_content=True),
            json=payload,
            timeout=180,
        )
        if response.status_code in {404, 405}:
            logger.warning("图片接口 /images 不可用，回退到 /images/generations")
            response = requests.post(
                f"{self.openai_base_url}/images/generations",
                headers=self._headers(json_content=True),
                json=payload,
                timeout=180,
            )
        self._raise_for_status(response, "图片生成请求失败")

        body = response.json()
        data = body.get("data", [])
        if not data:
            raise ValueError("图片生成返回为空，请调整提示词后重试")

        saved_paths: List[str] = []
        revised_prompts: List[str] = []
        for index, item in enumerate(data):
            if item.get("revised_prompt"):
                revised_prompts.append(item["revised_prompt"])

            if item.get("b64_json"):
                img_bytes = base64.b64decode(item["b64_json"])
                path = self._save_binary(
                    img_bytes,
                    suffix=".png",
                    prefix=f"xhs_ai_image_{index + 1}",
                )
                saved_paths.append(path)
                continue

            if item.get("url"):
                path = self._download_to_local(item["url"], suffix=".png")
                saved_paths.append(path)
                continue

        if not saved_paths:
            raise ValueError("图片生成成功但未拿到可保存内容，请重试")

        logger.info(f"✅ 图片生成完成，共 {len(saved_paths)} 张")
        return {
            "success": True,
            "provider": "openai",
            "media_type": "image",
            "model": model,
            "prompt_used": prompt,
            "revised_prompts": revised_prompts,
            "saved_paths": saved_paths,
            "count": len(saved_paths),
        }

    def _generate_video(
        self,
        prompt: str,
        model: str,
        video_size: str,
        video_seconds: int,
        timeout_seconds: int,
    ) -> Dict[str, Any]:
        logger.info(f"🎬 开始生成视频，模型: {model}, 时长: {video_seconds}s, 尺寸: {video_size}")
        video_seconds = self._normalize_video_seconds(video_seconds)

        create_form_data = {
            "model": (None, model),
            "prompt": (None, prompt),
            "size": (None, video_size),
            "seconds": (None, str(video_seconds)),
        }

        create_response = requests.post(
            f"{self.openai_base_url}/videos",
            headers=self._headers(json_content=False),
            files=create_form_data,
            timeout=120,
        )
        self._raise_for_status(create_response, "视频生成任务创建失败")

        create_body = create_response.json()
        video_id = create_body.get("id")
        if not video_id:
            raise ValueError(f"视频任务创建返回缺少id: {create_body}")

        status_body = self._poll_video_task(video_id, timeout_seconds=timeout_seconds)
        status = (status_body.get("status") or "").lower()
        if status != "completed":
            error_text = status_body.get("error") or status_body.get("last_error") or status
            raise ValueError(f"视频生成未完成: {error_text}")

        # 优先尝试从output字段拿直链，失败则走官方content下载端点
        saved_paths: List[str] = []
        output = status_body.get("output")
        if isinstance(output, list):
            for item in output:
                if isinstance(item, str) and item.startswith("http"):
                    saved_paths.append(self._download_to_local(item, suffix=".mp4"))
                    break
                if isinstance(item, dict) and isinstance(item.get("url"), str):
                    saved_paths.append(self._download_to_local(item["url"], suffix=".mp4"))
                    break
        elif isinstance(output, str) and output.startswith("http"):
            saved_paths.append(self._download_to_local(output, suffix=".mp4"))

        if not saved_paths:
            content_response = requests.get(
                f"{self.openai_base_url}/videos/{video_id}/content",
                headers=self._headers(json_content=False),
                timeout=300,
            )
            self._raise_for_status(content_response, "视频内容下载失败")
            saved_paths.append(
                self._save_binary(
                    content_response.content,
                    suffix=".mp4",
                    prefix="xhs_ai_video",
                )
            )

        logger.info("✅ 视频生成完成")
        return {
            "success": True,
            "provider": "openai",
            "media_type": "video",
            "model": model,
            "prompt_used": prompt,
            "saved_paths": saved_paths,
            "count": len(saved_paths),
            "video_id": video_id,
            "video_seconds": video_seconds,
            "video_size": video_size,
        }

    def _poll_video_task(self, video_id: str, timeout_seconds: int) -> Dict[str, Any]:
        deadline = time.time() + max(60, timeout_seconds)
        poll_interval = 4
        last_body: Dict[str, Any] = {}

        while time.time() < deadline:
            response = requests.get(
                f"{self.openai_base_url}/videos/{video_id}",
                headers=self._headers(json_content=False),
                timeout=60,
            )
            self._raise_for_status(response, "查询视频任务状态失败")
            body = response.json()
            last_body = body

            status = (body.get("status") or "").lower()
            logger.info(f"🎞️ 视频任务状态: {video_id} -> {status}")
            if status in {"completed", "failed", "cancelled"}:
                return body

            time.sleep(poll_interval)

        raise TimeoutError(f"视频生成超时（>{timeout_seconds}s）: {last_body}")

    def _build_prompt(
        self,
        content: str,
        media_type: str,
        style: str,
        custom_prompt: str,
    ) -> str:
        cleaned_content = " ".join((content or "").split()).strip()
        if not cleaned_content:
            raise ValueError("正文内容为空，无法生成媒体")

        if len(cleaned_content) > 1200:
            cleaned_content = cleaned_content[:1200]

        if custom_prompt and custom_prompt.strip():
            return (
                f"{custom_prompt.strip()}\n\n"
                f"Reference post content:\n{cleaned_content}"
            )

        if media_type == "image":
            return (
                "Create a premium Xiaohongshu-ready visual.\n"
                f"Style: {style}\n"
                "Requirements:\n"
                "- Vertical composition for mobile feed\n"
                "- Realistic details, clean subject focus, cinematic lighting\n"
                "- No watermark, no text overlay, no logos\n"
                "- Keep the final image natural and authentic for lifestyle sharing\n\n"
                f"Reference post content:\n{cleaned_content}"
            )

        return (
            "Create a short Xiaohongshu-ready vertical video concept.\n"
            f"Style: {style}\n"
            "Requirements:\n"
            "- Vertical framing for mobile viewing\n"
            "- Smooth camera motion and coherent scene transitions\n"
            "- Realistic lighting, high detail, no watermark and no text overlay\n"
            "- Keep visual narrative aligned with the reference content\n\n"
            f"Reference post content:\n{cleaned_content}"
        )

    def _headers(self, json_content: bool = True) -> Dict[str, str]:
        headers = {"Authorization": f"Bearer {self.openai_api_key}"}
        if json_content:
            headers["Content-Type"] = "application/json"
        return headers

    def _ensure_api_key(self) -> None:
        if not self.openai_api_key:
            raise ValueError("未配置 OPENAI_API_KEY，无法调用AI媒体生成API")

    def _save_binary(self, data: bytes, suffix: str, prefix: str) -> str:
        filename = f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:8]}{suffix}"
        path = self.output_dir / filename
        path.write_bytes(data)
        return str(path.resolve())

    def _download_to_local(self, url: str, suffix: str) -> str:
        response = requests.get(url, timeout=300)
        self._raise_for_status(response, f"下载媒体失败: {url}")
        return self._save_binary(response.content, suffix=suffix, prefix="xhs_ai_media")

    @staticmethod
    def _normalize_video_seconds(video_seconds: int) -> int:
        allowed = [4, 8, 12]
        try:
            target = int(video_seconds)
        except Exception:
            target = 8
        return min(allowed, key=lambda x: abs(x - target))

    @staticmethod
    def _raise_for_status(response: requests.Response, default_message: str) -> None:
        if response.ok:
            return

        try:
            error_body = response.json()
        except Exception:
            error_body = response.text

        raise ValueError(
            f"{default_message} (status={response.status_code}): {error_body}"
        )
