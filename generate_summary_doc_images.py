import re
import base64
import requests
import os
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

HTML_PATH = 'summary_diagrams.html'
MD_PATH = '概要设计说明书.md'
EXPORT_DOC = '企业风控平台数据采集子系统-概要设计说明书-含图片.docx'

with open(HTML_PATH, 'r', encoding='utf-8') as f:
    html = f.read()

diagram_pattern = re.compile(r'<div class="diagram">.*?<div class="title">(.*?)</div>.*?<div class="mermaid">(.*?)</div>.*?</div>', re.S)
diagrams = diagram_pattern.findall(html)
print(f'找到 {len(diagrams)} 图表定义')
image_paths = []
for idx, (_, code) in enumerate(diagrams, start=1):
    code = code.strip()
    encoded = base64.urlsafe_b64encode(code.encode('utf-8')).decode('ascii').rstrip('=')
    urls = [f'https://mermaid.ink/png/{encoded}', f'https://mermaid.ink/img/{encoded}']
    image_path = f'diagram_{idx}.png'
    success = False
    for url in urls:
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200 and resp.headers.get('Content-Type', '').startswith('image'):
                with open(image_path, 'wb') as img_file:
                    img_file.write(resp.content)
                print(f'保存图片: {image_path} ({url})')
                image_paths.append(image_path)
                success = True
                break
            else:
                print(f'请求 {url} 返回 {resp.status_code}')
        except Exception as exc:
            print(f'请求 {url} 失败: {exc}')
    if not success:
        print(f'无法渲染第 {idx} 张图，留空占位')
        image_paths.append(None)

if any(path is None for path in image_paths):
    print('部分图表生成失败，请手动从 summary_diagrams.html 截图后插入。')

doc = Document()
title = doc.add_heading('企业风控平台数据采集子系统 — 概要设计说明书', 0)
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle = doc.add_heading('基于 Enterprise Crawler System', 1)
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_paragraph('图表请参考 summary_diagrams.html，文档中已尝试自动嵌入可用图片。')

with open(MD_PATH, 'r', encoding='utf-8') as f:
    lines = f.readlines()

figure_index = 0
in_mermaid = False
for raw in lines:
    line = raw.strip()
    if not line and not in_mermaid:
        continue
    if line.startswith('```mermaid'):
        in_mermaid = True
        continue
    if in_mermaid:
        if line.startswith('```'):
            in_mermaid = False
        continue
    if line.startswith('### '):
        doc.add_heading(line[4:], level=2)
    elif line.startswith('#### '):
        doc.add_heading(line[5:], level=3)
    elif line.startswith('##### '):
        doc.add_heading(line[6:], level=4)
    elif line.startswith('###### '):
        doc.add_heading(line[7:], level=5)
    elif line.startswith('图'):
        doc.add_paragraph(line, style='Heading 6')
        if figure_index < len(image_paths) and image_paths[figure_index]:
            doc.add_picture(image_paths[figure_index], width=Inches(6))
        figure_index += 1
    elif line.startswith('- '):
        doc.add_paragraph(line[2:], style='List Bullet')
    elif line.startswith('* '):
        doc.add_paragraph(line[2:], style='List Bullet')
    elif line.startswith('| '):
        doc.add_paragraph(line)
    else:
        if line:
            para = doc.add_paragraph(line)
            para.paragraph_format.line_spacing = 1.5

if not os.path.exists(EXPORT_DOC):
    doc.save(EXPORT_DOC)
else:
    doc.save(EXPORT_DOC)
print('生成文档：', EXPORT_DOC)
