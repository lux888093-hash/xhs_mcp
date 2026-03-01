#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实时热点搜索与小红书推文发布工具
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig
from src.xiaohongshu.client import XHSClient
from src.xiaohongshu.models import XHSNote
from src.utils.logger import setup_logger, get_logger
import webbrowser
import requests
from datetime import datetime

logger = get_logger(__name__)


# 模拟的实时热点话题（实际应用中可以通过API获取）
HOT_TOPICS_2026_02_27 = [
    {
        "title": "AI技术革命",
        "description": "人工智能正在改变各行各业，从医疗到教育，AI赋能一切",
        "tags": ["人工智能", "科技前沿", "AI应用"],
        "engagement": "高"
    },
    {
        "title": "春日穿搭分享",
        "description": "2026年春季流行趋势，舒适与时尚并存",
        "tags": ["穿搭分享", "春季时尚", "日常穿搭"],
        "engagement": "中"
    },
    {
        "title": "健康生活新方式",
        "description": "现代人如何在工作与生活中找到平衡点",
        "tags": ["健康生活", "工作生活平衡", "养生"],
        "engagement": "高"
    },
    {
        "title": "数字游民指南",
        "description": "远程工作新趋势，边旅行边工作成为可能",
        "tags": ["数字游民", "远程办公", "自由职业"],
        "engagement": "中"
    },
    {
        "title": "可持续生活",
        "description": "环保意识觉醒，低碳生活从点滴做起",
        "tags": ["环保", "可持续生活", "低碳"],
        "engagement": "高"
    }
]


def get_hot_topics():
    """
    获取实时热点话题

    Returns:
        list: 热点话题列表
    """
    print("\n" + "="*60)
    print(">> 实时热点话题榜单 (2026-02-27)")
    print("="*60)

    for idx, topic in enumerate(HOT_TOPICS_2026_02_27, 1):
        print(f"\n[{idx}] {topic['title']}")
        print(f"    描述: {topic['description']}")
        print(f"    话题: {', '.join(topic['tags'])}")
        print(f"    热度: {topic['engagement']}")

    print("\n" + "="*60)
    return HOT_TOPICS_2026_02_27


def select_hot_topic():
    """
    交互式选择热点话题

    Returns:
        dict: 选中的话题
    """
    topics = get_hot_topics()

    while True:
        try:
            choice = input(f"\n请选择要发布的话题 (1-{len(topics)}) 或输入 'q' 退出: ").strip()

            if choice.lower() == 'q':
                print(">> 已取消发布")
                return None

            idx = int(choice) - 1
            if 0 <= idx < len(topics):
                selected = topics[idx]
                print(f"\n>> 已选择: {selected['title']}")
                return selected
            else:
                print(f">> 请输入 1-{len(topics)} 之间的数字")
        except ValueError:
            print(">> 请输入有效的数字")
        except KeyboardInterrupt:
            print("\n>> 已取消发布")
            return None


def generate_note_content(topic):
    """
    基于热点话题生成小红书笔记内容

    Args:
        topic: 话题字典

    Returns:
        tuple: (标题, 内容, 话题标签)
    """
    title = f"{topic['title']}｜{topic['description'][:20]}..."

    content = f"""{topic['description']}

今天来分享关于{topic['title']}的一些想法

核心要点：
1. 紧跟趋势，保持学习
2. 结合自身情况找到适合的方式
3. 持续实践，不断优化

小贴士：
{topic['description']}

你们对{topic['title']}有什么看法？
欢迎在评论区分享你的经验

#{" #".join(topic['tags'])}

日期: {datetime.now().strftime('%Y年%m月%d日')}
"""

    return title, content, topic['tags']


async def publish_hot_topic_note(topic_index=None):
    """
    发布热点话题笔记

    Args:
        topic_index: 话题索引（None则交互式选择）
    """
    setup_logger()
    logger.info("🚀 启动热点话题发布流程")

    try:
        # 选择话题
        if topic_index is not None:
            if 0 <= topic_index < len(HOT_TOPICS_2026_02_27):
                topic = HOT_TOPICS_2026_02_27[topic_index]
            else:
                logger.error(f"❌ 无效的话题索引: {topic_index}")
                return
        else:
            topic = select_hot_topic()
            if not topic:
                return

        # 生成内容
        title, content, tags = generate_note_content(topic)

        print(f"\n{'='*60}")
        print(">> 笔记预览")
        print(f"{'='*60}")
        print(f"标题: {title}")
        print(f"\n内容:\n{content}")
        print(f"{'='*60}\n")

        # 确认发布
        confirm = input("确认发布这篇笔记吗？(y/n): ").strip().lower()
        if confirm != 'y':
            print(">> 已取消发布")
            return

        # 创建配置和客户端
        config = XHSConfig()
        client = XHSClient(config)

        # 创建笔记对象
        # 检查是否有可用的图片
        image_paths = []

        # 尝试查找temp_images目录中的图片
        temp_images_dir = Path("temp_images")
        if temp_images_dir.exists():
            image_files = list(temp_images_dir.glob("*.jpg")) + list(temp_images_dir.glob("*.png")) + list(temp_images_dir.glob("*.jpeg"))
            if image_files:
                # 使用第一张图片
                image_paths = [str(image_files[0].resolve())]
                logger.info(f"找到图片: {image_paths[0]}")

        note = await XHSNote.async_smart_create(
            title=title,
            content=content,
            topics=tags,
            location="",
            images=image_paths[0] if image_paths else None  # 传入字符串路径
        )

        if not image_paths:
            logger.warning("警告: 未找到图片文件，小红书发布需要至少1张图片")
            logger.info("提示: 可以在temp_images目录中放置图片文件")
        else:
            logger.info(f"将使用图片: {image_paths[0]}")

        logger.info(f"📝 准备发布笔记: {note.title}")

        # 发布笔记
        result = await client.publish_note(note)

        if result.success:
            logger.info(f">> 笔记发布成功!")
            if result.final_url:
                logger.info(f">> 笔记链接: {result.final_url}")
        else:
            logger.error(f">> 笔记发布失败: {result.message}")

        return result

    except Exception as e:
        logger.error(f"💥 发布过程出错: {e}")
        import traceback
        logger.debug(f"详细错误信息: {traceback.format_exc()}")
        return None


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="实时热点搜索与小红书推文发布工具")
    parser.add_argument(
        "--topic",
        type=int,
        choices=range(len(HOT_TOPICS_2026_02_27)),
        metavar="INDEX",
        help="直接指定话题索引 (0-{})".format(len(HOT_TOPICS_2026_02_27) - 1)
    )
    parser.add_argument("--list", action="store_true", help="仅列出热点话题")

    args = parser.parse_args()

    # 仅列出话题
    if args.list:
        get_hot_topics()
        return

    # 发布笔记
    result = asyncio.run(publish_hot_topic_note(args.topic))

    if result:
        print("\n" + "="*60)
        print(">> 发布完成！")
        print("="*60)
        sys.exit(0)
    else:
        print("\n" + "="*60)
        print(">> 发布失败")
        print("="*60)
        sys.exit(1)


if __name__ == "__main__":
    main()
