from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

with open('thesis_cn.md', 'r', encoding='utf-8') as f:
    lines = f.readlines()

doc = Document()
doc.add_heading('多模态行为感知的在线课程异常检测平台', 0)
para = doc.add_paragraph('朱晨 | 2026年6月')
para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

doc.add_heading('摘要', level=1)
doc.add_paragraph('随着在线教育和远程学习的快速扩展，保障教学活动的行为完整性成为必须解决的问题。本文提出一个面向在线课程的多模态异常行为检测平台，采用瀑布式的软件工程生命周期组织方式，涵盖需求分析、系统设计、实现、测试以及部署与运维。平台通过统一的数据采集管道融合多源交互日志，基于LSTM+注意力机制的轻量级神经网络对学习行为序列进行评分，并将异常结果送入可视化告警模块。系统强调可观察性与模块化结构，实验验证了模型在合成数据集上的敏感度与稳定性，并提供了可插拔的告警报告流程，有利于未来扩展多模态传感器与异构数据融合。')

doc.add_heading('关键词', level=1)
doc.add_paragraph('在线学习；异常行为检测；软件工程生命周期；LSTM注意力；可观察性')

def add_section(title, content):
    doc.add_heading(title, level=1)
    doc.add_paragraph(content)

sections = []
current_title = None
current_content = []
for line in lines:
    line = line.strip()
    if line.startswith('# '):
        if current_title:
            sections.append((current_title, ' '.join(current_content)))
        current_title = line[2:]
        current_content = []
    elif line.startswith('## '):
        if current_title:
            sections.append((current_title, ' '.join(current_content)))
        current_title = line[3:]
        current_content = []
    elif line.startswith('### '):
        if current_title:
            sections.append((current_title, ' '.join(current_content)))
        current_title = line[4:]
        current_content = []
    elif line:
        current_content.append(line)
if current_title:
    sections.append((current_title, ' '.join(current_content)))

for title, content in sections:
    if title in ['摘要', '关键词']:
        continue
    doc.add_heading(title, level=1)
    doc.add_paragraph(content)

filename = '多模态行为感知的在线课程异常检测平台.docx'
doc.save(filename)
print('生成 Word 文档：', filename)
