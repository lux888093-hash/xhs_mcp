#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建简单的AI主题图片（不依赖PIL）
"""

def create_simple_html_images():
    """使用HTML创建图片"""
    html_templates = [
        {
            "filename": "temp_images/ai_image_1.html",
            "title": "🤖 AI助手",
            "color": "#667eea"
        },
        {
            "filename": "temp_images/ai_image_2.html",
            "title": "🚀 AI工具",
            "color": "#f093fb"
        },
        {
            "filename": "temp_images/ai_image_3.html",
            "title": "✨ AI效率",
            "color": "#4facfe"
        }
    ]

    import os
    os.makedirs("temp_images", exist_ok=True)

    for template in html_templates:
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{
            margin: 0;
            padding: 0;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            background: linear-gradient(135deg, {template['color']} 0%, {template['color']}dd 100%);
            font-family: "Microsoft YaHei", Arial, sans-serif;
        }}
        .container {{
            text-align: center;
            color: white;
        }}
        .title {{
            font-size: 120px;
            font-weight: bold;
            margin-bottom: 30px;
            text-shadow: 3px 3px 6px rgba(0,0,0,0.3);
        }}
        .subtitle {{
            font-size: 50px;
            opacity: 0.9;
        }}
        .circle {{
            position: absolute;
            border-radius: 50%;
            background: rgba(255,255,255,0.2);
        }}
    </style>
</head>
<body>
    <div class="circle" style="width: 200px; height: 200px; top: 100px; left: 100px;"></div>
    <div class="circle" style="width: 200px; height: 200px; top: 100px; right: 100px;"></div>
    <div class="circle" style="width: 200px; height: 200px; bottom: 100px; left: 100px;"></div>
    <div class="container">
        <div class="title">{template['title']}</div>
        <div class="subtitle">AI工具分享</div>
    </div>
</body>
</html>
"""
        with open(template['filename'], 'w', encoding='utf-8') as f:
            f.write(html_content)
        print(f"✅ 已创建: {template['filename']}")

    print("\n💡 提示：已创建HTML文件，您可以在浏览器中打开并截图")

if __name__ == "__main__":
    create_simple_html_images()
