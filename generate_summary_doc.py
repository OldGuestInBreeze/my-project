import re
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

title = doc.add_heading('企业风控平台数据采集子系统', 0)
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
subtitle = doc.add_heading('概要设计说明书', 1)
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_paragraph('')
doc.add_paragraph('')

doc.add_heading('文档修订记录', level=2)
table = doc.add_table(rows=2, cols=4, style='Table Grid')
for i, text in enumerate(['版本', '日期', '修订人', '修订内容']):
    table.rows[0].cells[i].text = text
for i, text in enumerate(['V1.0', '2026-06-01', '—', '初始版本']):
    table.rows[1].cells[i].text = text

doc.add_page_break()

with open('概要设计说明书.md', 'r', encoding='utf-8') as f:
    content = f.read()

lines = content.split('\n')
in_mermaid = False
table_rows = []

for raw in lines:
    line = raw.strip()
    
    if line.startswith('```mermaid'):
        in_mermaid = True
        continue
    if in_mermaid:
        if line.startswith('```'):
            in_mermaid = False
        continue
    
    if not line:
        continue
    
    if line.startswith('# ') and not line.startswith('## '):
        continue
    elif line.startswith('## '):
        doc.add_heading(line[3:], level=1)
    elif line.startswith('### '):
        doc.add_heading(line[4:], level=2)
    elif line.startswith('#### '):
        doc.add_heading(line[5:], level=3)
    elif line.startswith('##### '):
        doc.add_heading(line[6:], level=4)
    elif line.startswith('###### '):
        doc.add_heading(line[7:], level=5)
    
    elif line.startswith('**图') and line.endswith('**'):
        p = doc.add_paragraph()
        run = p.add_run(line.strip('*'))
        run.bold = True
        run.font.size = Pt(10)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    elif line.startswith('|') and line.endswith('|'):
        cells = [c.strip() for c in line.split('|')[1:-1]]
        if all(c.replace('-', '').replace(' ', '') == '' for c in cells):
            continue
        table_rows.append(cells)
    elif table_rows and not line.startswith('|'):
        if len(table_rows) > 0:
            tbl = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]), style='Table Grid')
            for i, row in enumerate(table_rows):
                for j, cell_text in enumerate(row):
                    if j < len(tbl.rows[i].cells):
                        tbl.rows[i].cells[j].text = cell_text
            doc.add_paragraph('')
        table_rows = []
    
    elif line.startswith('- '):
        doc.add_paragraph(line[2:], style='List Bullet')
    elif line.startswith('◆ '):
        p = doc.add_paragraph()
        run = p.add_run(line)
        run.bold = True
    elif line.startswith('◢ '):
        doc.add_paragraph(line, style='List Bullet')
    
    else:
        if line == '---':
            continue
        p = doc.add_paragraph(line)
        p.paragraph_format.line_spacing = 1.5

if table_rows:
    tbl = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]), style='Table Grid')
    for i, row in enumerate(table_rows):
        for j, cell_text in enumerate(row):
            if j < len(tbl.rows[i].cells):
                tbl.rows[i].cells[j].text = cell_text

filename = '企业风控平台数据采集子系统-概要设计说明书.docx'
doc.save(filename)
print('文档生成：', filename)
