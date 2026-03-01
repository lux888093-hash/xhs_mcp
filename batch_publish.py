#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量发布所有热点话题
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
from datetime import datetime

logger = get_logger(__name__)


# 热点话题数据
HOT_TOPICS = [
    {
        "title": "AI技术革命",
        "description": "人工智能正在改变各行各业，从医疗到教育，AI赋能一切",
        "tags": ["人工智能", "科技前沿", "AI应用"],
        "image": "temp_images/topic1_ai_tech.jpg"
    },
    {
        "title": "春日穿搭分享",
        "description": "2026年春季流行趋势，舒适与时尚并存",
        "tags": ["穿搭分享", "春季时尚", "日常穿搭"],
        "image": "temp_images/topic2_spring_fashion.jpg"
    },
    {
        "title": "健康生活新方式",
        "description": "现代人如何在工作与生活中找到平衡点",
        "tags": ["健康生活", "工作生活平衡", "养生"],
        "image": "temp_images/topic3_healthy_life.jpg"
    },
    {
        "title": "数字游民指南",
        "description": "远程工作新趋势，边旅行边工作成为可能",
        "tags": ["数字游民", "远程办公", "自由职业"],
        "image": "temp_images/topic4_digital_nomad.jpg"
    },
    {
        "title": "可持续生活",
        "description": "环保意识觉醒，低碳生活从点滴做起",
        "tags": ["环保", "可持续生活", "低碳"],
        "image": "temp_images/topic5_sustainable_life.jpg"
    }
]


def generate_note_content(topic):
    """生成笔记内容"""
    title = f"{topic['title']}｜{topic['description'][:15]}..."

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


async def publish_single_topic(client, topic, index):
    """发布单个话题"""
    print(f"\n{'='*60}")
    print(f">>> 开始发布话题 {index + 1}/5: {topic['title']}")
    print(f"{'='*60}")

    try:
        # 生成内容
        title, content, tags = generate_note_content(topic)

        logger.info(f"标题: {title}")
        logger.info(f"图片: {topic['image']}")

        # 检查图片是否存在
        image_path = Path(topic['image'])
        if not image_path.exists():
            logger.error(f"图片不存在: {topic['image']}")
            return False

        # 创建笔记对象
        note = await XHSNote.async_smart_create(
            title=title,
            content=content,
            topics=tags,
            location="",
            images=str(image_path.resolve())
        )

        logger.info(f"准备发布笔记: {note.title}")

        # 发布笔记
        result = await client.publish_note(note)

        if result.success:
            logger.info(f">> 发布成功: {topic['title']}")
            if result.final_url:
                logger.info(f">> 链接: {result.final_url}")
            print(f">>> 成功发布话题 {index + 1}: {topic['title']}\n")
            return True
        else:
            logger.error(f">> 发布失败: {result.message}")
            print(f">>> 发布失败话题 {index + 1}: {topic['title']}\n")
            return False

    except Exception as e:
        logger.error(f"发布过程出错: {e}")
        print(f">>> 发布出错话题 {index + 1}: {e}\n")
        return False


async def batch_publish_all():
    """批量发布所有话题"""
    setup_logger()
    logger.info(">> 开始批量发布所有热点话题")

    print("\n" + "="*60)
    print("批量发布所有热点话题")
    print("="*60)
    print(f"\n准备发布 {len(HOT_TOPICS)} 个话题...\n")

    # 创建配置和客户端
    config = XHSConfig()

    # 统计结果
    success_count = 0
    failed_count = 0
    results = []

    # 依次发布每个话题
    for index, topic in enumerate(HOT_TOPICS):
        # 为每个话题创建新的客户端实例，避免状态冲突
        client = XHSClient(config)

        success = await publish_single_topic(client, topic, index)

        if success:
            success_count += 1
            results.append({"index": index + 1, "title": topic['title'], "status": "成功"})
        else:
            failed_count += 1
            results.append({"index": index + 1, "title": topic['title'], "status": "失败"})

        # 等待一段时间再发布下一个，避免频繁操作
        if index < len(HOT_TOPICS) - 1:
            print(">> 等待5秒后发布下一个话题...\n")
            await asyncio.sleep(5)

    # 打印总结
    print("\n" + "="*60)
    print("批量发布完成")
    print("="*60)
    print(f"\n总计: {len(HOT_TOPICS)} 个话题")
    print(f"成功: {success_count} 个")
    print(f"失败: {failed_count} 个")

    print("\n详细结果:")
    print("-" * 60)
    for result in results:
        status_symbol = "✓" if result['status'] == "成功" else "✗"
        print(f"{status_symbol} 话题 {result['index']}: {result['title']} - {result['status']}")

    print("="*60 + "\n")

    return success_count == len(HOT_TOPICS)


def main():
    """主函数"""
    result = asyncio.run(batch_publish_all())

    if result:
        print(">> 所有话题发布成功！")
        sys.exit(0)
    else:
        print(">> 部分话题发布失败，请查看日志")
        sys.exit(1)


if __name__ == "__main__":
    main()
