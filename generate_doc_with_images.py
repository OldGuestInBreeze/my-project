import re
import requests
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
import os
import base64

# 读取Markdown文件
with open('软件架构设计说明书.md', 'r', encoding='utf-8') as f:
    content = f.read()

# 提取所有Mermaid代码块
mermaid_pattern = r'```mermaid\n(.*?)\n```'
mermaid_matches = re.findall(mermaid_pattern, content, re.DOTALL)

print(f"找到 {len(mermaid_matches)} 个Mermaid图表")

# 保存Mermaid代码并转换为图片
image_files = []
for i, mermaid_code in enumerate(mermaid_matches):
    mermaid_filename = f'mermaid_{i}.mmd'
    with open(mermaid_filename, 'w', encoding='utf-8') as f:
        f.write(mermaid_code.strip())
    
    # 使用mermaid.ink API转换为SVG
    try:
        encoded = base64.b64encode(mermaid_code.strip().encode('utf-8')).decode('utf-8')
        url = f"https://mermaid.ink/img/{encoded}"
        response = requests.get(url)
        
        if response.status_code == 200:
            svg_filename = f'mermaid_{i}.svg'
            with open(svg_filename, 'wb') as f:
                f.write(response.content)
            image_files.append(svg_filename)
            print(f"生成图片: {svg_filename}")
        else:
            print(f"生成图片失败: {mermaid_filename}")
            image_files.append(None)
    except Exception as e:
        print(f"生成图片异常: {e}")
        image_files.append(None)

# 创建Word文档
doc = Document()

# 设置标题
title = doc.add_heading('软件架构设计说明书', 0)
title.alignment = WD_ALIGN_PARAGRAPH.CENTER

subtitle = doc.add_heading('【企业风控平台数据采集子系统】', 1)
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 分割内容为行
lines = content.split('\n')
image_index = 0

for line in lines:
    line = line.strip()
    if not line:
        continue
    
    # 处理标题
    if line.startswith('### '):
        heading = doc.add_heading(line[4:], level=2)
    elif line.startswith('#### '):
        heading = doc.add_heading(line[5:], level=3)
    elif line.startswith('##### '):
        heading = doc.add_heading(line[6:], level=4)
    elif line.startswith('###### '):
        heading = doc.add_heading(line[7:], level=5)
    # 处理Mermaid代码块开始
    elif line.startswith('```mermaid'):
        # 跳过mermaid块
        continue
    elif line.startswith('```'):
        # 结束代码块
        continue
    elif line.startswith('图'):
        # 图表标题
        p = doc.add_paragraph(line, style='Heading 6')
        # 插入图片
        if image_index < len(image_files) and image_files[image_index]:
            try:
                doc.add_picture(image_files[image_index], width=Inches(6))
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            except Exception as e:
                print(f"插入图片失败: {e}")
        image_index += 1
    elif line.startswith('- '):
        # 列表项
        p = doc.add_paragraph(line[2:], style='List Bullet')
    elif line.startswith('* '):
        # 列表项
        p = doc.add_paragraph(line[2:], style='List Bullet')
    elif re.match(r'^\d+\.', line):
        # 编号列表
        p = doc.add_paragraph(line, style='List Number')
    else:
        # 普通段落
        if line:
            p = doc.add_paragraph(line)
            p.paragraph_format.line_spacing = 1.5

# 保存文档
doc.save('企业风控平台数据采集子系统-软件架构设计说明书-带图片.docx')
print('Word文档生成成功（包含图片）')
