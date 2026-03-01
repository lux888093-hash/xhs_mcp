#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书URL常量定义
统一管理所有小红书相关URL，避免硬编码和错误
"""

class XHSUrls:
    """小红书URL常量"""

    # 主域名
    MAIN = "https://www.xiaohongshu.com"
    CREATOR = "https://creator.xiaohongshu.com"

    # 用户页面
    HOME = "https://www.xiaohongshu.com"  # 会重定向，不推荐使用
    EXPLORE = "https://www.xiaohongshu.com/explore"  # 发现页

    # 创作者中心
    CREATOR_HOME = "https://creator.xiaohongshu.com/new/home"
    CREATOR_LOGIN = "https://creator.xiaohongshu.com/login"  # 创作者登录
    CREATOR_PUBLISH = "https://creator.xiaohongshu.com/publish/publish"  # 发布页面
    CREATOR_PUBLISH_FROM_MENU = "https://creator.xiaohongshu.com/publish/publish?from=menu"

    # 数据中心
    DATA_DASHBOARD = "https://creator.xiaohongshu.com/statistics/data-analysis"  # 账号概览
    DATA_CONTENT = "https://creator.xiaohongshu.com/statistics/content_analysis"  # 内容分析
    DATA_FANS = "https://creator.xiaohongshu.com/statistics/fans"  # 粉丝数据

    # 搜索
    SEARCH = "https://www.xiaohongshu.com/search_result"  # 搜索基础URL
    # 使用方法: f"{XHSUrls.SEARCH}?keyword={keyword}&type={type}"

    # 用户资料
    USER_PROFILE = "https://www.xiaohongshu.com/user/profile"  # 用户主页基础URL
    # 使用方法: f"{XHSUrls.USER_PROFILE}/{user_id}"

    @staticmethod
    def search_url(keyword: str, type: str = "51") -> str:
        """
        生成搜索URL

        Args:
            keyword: 搜索关键词
            type: 搜索类型 (51=用户, 0=综合, 其他待补充)

        Returns:
            完整的搜索URL
        """
        return f"{XHSUrls.SEARCH}?keyword={keyword}&type={type}"

    @staticmethod
    def user_profile_url(user_id: str) -> str:
        """
        生成用户主页URL

        Args:
            user_id: 用户ID

        Returns:
            完整的用户主页URL
        """
        return f"{XHSUrls.USER_PROFILE}/{user_id}"

    @staticmethod
    def get_creator_page(page: str = "home") -> str:
        """
        获取创作者中心特定页面URL

        Args:
            page: 页面名称 (home, publish, dashboard, content, fans)

        Returns:
            对应的URL

        Raises:
            ValueError: 当页面名称无效时
        """
        pages = {
            "home": XHSUrls.CREATOR_HOME,
            "publish": XHSUrls.CREATOR_PUBLISH,
            "dashboard": XHSUrls.DATA_DASHBOARD,
            "content": XHSUrls.DATA_CONTENT,
            "fans": XHSUrls.DATA_FANS
        }

        if page not in pages:
            raise ValueError(f"无效的页面名称: {page}。可用: {list(pages.keys())}")

        return pages[page]


# 使用示例和测试
if __name__ == "__main__":
    print("小红书URL常量测试")
    print("="*50)

    # 测试基本URL
    print(f"创作者中心首页: {XHSUrls.CREATOR_HOME}")
    print(f"发布页面: {XHSUrls.CREATOR_PUBLISH}")
    print(f"数据中心: {XHSUrls.DATA_DASHBOARD}")

    # 测试动态URL
    print(f"\n搜索URL示例:")
    print(f"  搜索用户: {XHSUrls.search_url('开店的小哲')}")
    print(f"  用户主页: {XHSUrls.user_profile_url('786519528')}")

    print(f"\n创作者页面:")
    print(f"  首页: {XHSUrls.get_creator_page('home')}")
    print(f"  发布: {XHSUrls.get_creator_page('publish')}")
    print(f"  数据: {XHSUrls.get_creator_page('dashboard')}")
