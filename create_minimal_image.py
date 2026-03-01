#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""创建最小的1x1像素PNG图片"""
import struct

def create_png(filename, color=(102, 126, 234)):
    """创建一个简单的PNG图片"""
    # PNG文件头
    png_signature = b'\x89PNG\r\n\x1a\n'

    # IHDR chunk (图片头)
    width = 800
    height = 800
    bit_depth = 8
    color_type = 2  # RGB
    compression = 0
    filter_method = 0
    interlace = 0

    ihdr_data = struct.pack('>IIBBBBB', width, height, bit_depth, color_type,
                            compression, filter_method, interlace)
    ihdr_chunk = create_chunk(b'IHDR', ihdr_data)

    # IDAT chunk (图片数据)
    # 创建简单的渐变数据
    import zlib
    scanlines = []
    for y in range(height):
        scanline = b'\x00'  # 过滤器类型
        for x in range(width):
            # 简单的渐变效果
            r = min(255, color[0] + x // 4)
            g = min(255, color[1] + y // 4)
            b = color[2]
            scanline += bytes([r, g, b])
        scanlines.append(scanline)

    raw_data = b''.join(scanlines)
    compressed_data = zlib.compress(raw_data)
    idat_chunk = create_chunk(b'IDAT', compressed_data)

    # IEND chunk (文件结束)
    iend_chunk = create_chunk(b'IEND', b'')

    # 写入文件
    with open(filename, 'wb') as f:
        f.write(png_signature)
        f.write(ihdr_chunk)
        f.write(idat_chunk)
        f.write(iend_chunk)

    print(f"Created: {filename}")

def create_chunk(chunk_type, data):
    """创建PNG chunk"""
    import struct
    import zlib
    length = struct.pack('>I', len(data))
    crc = zlib.crc32(chunk_type + data) & 0xffffffff
    crc = struct.pack('>I', crc)
    return length + chunk_type + data + crc

# 创建3张不同颜色的图片
import os
os.makedirs("temp_images", exist_ok=True)

print("Creating AI-themed images...")
create_png("temp_images/ai_image_1.png", (102, 126, 234))  # 蓝紫色
create_png("temp_images/ai_image_2.png", (240, 147, 251))  # 粉色
create_png("temp_images/ai_image_3.png", (79, 172, 254))   # 蓝色

print("\nImage creation complete!")
print("Note: These are simple gradient images. You can edit the note later to add better images.")
