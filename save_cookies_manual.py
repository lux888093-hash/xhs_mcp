#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
手动保存小红书Cookies
从浏览器开发者工具复制cookies并保存
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import XHSConfig

print("\n" + "="*70)
print("小红书Cookie手动保存工具")
print("="*70)

print("\n>> 方法1：从浏览器复制Cookies")
print("-"*70)
print("1. 在已登录小红书的浏览器中按 F12 打开开发者工具")
print("2. 点击 Application (应用) 标签")
print("3. 左侧找到 Cookies -> https://www.xiaohongshu.com")
print("4. 复制所有cookie的名称和值")
print("5. 按照下面的格式粘贴到 cookies.txt 文件中：")
print("\n   格式示例：")
print("   a1=19c9d86fc8bof4ebsygr;")
print("   web_session=xxx;")
print("   webId=xxx;")
print("\n" + "="*70)

print("\n>> 方法2：直接使用Cookie文件导入")
print("-"*70)
print("如果您的浏览器可以导出cookies为JSON格式：")
print("1. 将cookies保存为 xhs_cookies.json")
print("2. 放到当前目录下")
print("3. 运行此脚本自动转换")

print("\n" + "="*70)
print("\n>> 正在检查是否有 xhs_cookies.json 文件...")

config = XHSConfig()
cookies_file = config.cookies_file

if Path(cookies_file).exists():
    print(f">> ✅ 找到cookies文件: {cookies_file}")

    with open(cookies_file, 'r', encoding='utf-8') as f:
        cookies = json.load(f)

    print(f">> ✅ Cookies已加载，共 {len(cookies)} 个")

    # 显示关键cookies
    print("\n>> 关键Cookies信息：")
    important_cookies = ['web_session', 'a1', 'webId', 'x-user-id-creator.xiaohongshu.com']
    for cookie in cookies:
        if cookie.get('name') in important_cookies:
            value = cookie.get('value', '')
            value_preview = value[:30] + '...' if len(value) > 30 else value
            print(f"   ✓ {cookie.get('name')}: {value_preview}")

    print("\n>> ✅ Cookies文件已就绪！")
    print("\n下次使用以下命令可以直接登录：")
    print("   python open_xiaohongshu_search.py")

else:
    print(f">> ⚠️ 未找到cookies文件: {cookies_file}")
    print("\n请使用以下方法之一获取cookies：")
    print("\n方法1：运行自动保存脚本（推荐）")
    print("   python save_xiaohongshu_web_cookies.py")
    print("\n方法2：手动从浏览器复制")
    print("   1. 打开已登录小红书的Chrome浏览器")
    print("   2. 按F12打开开发者工具")
    print("   3. Application -> Cookies -> https://www.xiaohongshu.com")
    print("   4. 找到以下关键cookies的值：")
    print("      - a1")
    print("      - web_session")
    print("      - webId")
    print("   5. 手动创建cookies文件或运行自动脚本")

print("\n" + "="*70 + "\n")
