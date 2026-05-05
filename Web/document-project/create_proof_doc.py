"""
生成单位车辆交通违法处理证明 Word 文档
"""
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from datetime import datetime

# 创建文档
doc = Document()

# 设置页面边距
section = doc.sections[0]
section.top_margin = Inches(1.5)
section.bottom_margin = Inches(1.5)
section.left_margin = Inches(1.5)
section.right_margin = Inches(1.5)

# 1. 地区标题
p = doc.add_paragraph()
run = p.add_run("绵阳")
run.font.name = '黑体'
run.font.size = Pt(22)
run.font.bold = True
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 2. 证明标题
p = doc.add_paragraph()
run = p.add_run("单位车辆交通违法处理证明")
run.font.name = '黑体'
run.font.size = Pt(22)
run.font.bold = True
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 空行
doc.add_paragraph()

# 3. 称呼
p = doc.add_paragraph()
run = p.add_run("绵阳市公安局交警直属二大队：")
run.font.name = '仿宋_GB2312'
run.font.size = Pt(16)
run.font.bold = True

# 4. 正文内容 - 员工信息
p = doc.add_paragraph()
p.add_run("    我单位员工姓名：")
run = p.add_run("__________")
run.font.underline = True
p.add_run("，身份证号码：")
run = p.add_run("________________")
run.font.underline = True
p.add_run("，联系电话：")
run = p.add_run("________")
run.font.underline = True
for run in p.runs:
    run.font.name = '仿宋_GB2312'
    run.font.size = Pt(16)

# 5. 车辆信息
p = doc.add_paragraph()
p.add_run("    单位车辆：")
run = p.add_run("________")
run.font.underline = True
p.add_run("，现前来办理驾驶该车")
for run in p.runs:
    run.font.name = '仿宋_GB2312'
    run.font.size = Pt(16)

# 6. 时间信息
p = doc.add_paragraph()
p.add_run("    ")
run = p.add_run("    年    月")
run.font.underline = True
p.add_run("至")
run = p.add_run("    年    月")
run.font.underline = True
p.add_run("期间的交通违法。")
for run in p.runs:
    run.font.name = '仿宋_GB2312'
    run.font.size = Pt(16)

# 7. 结尾
p = doc.add_paragraph()
run = p.add_run("特此证明")
run.font.name = '仿宋_GB2312'
run.font.size = Pt(16)
run.font.bold = True
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 空行
doc.add_paragraph()
doc.add_paragraph()

# 8. 单位名称和日期
p = doc.add_paragraph()
run = p.add_run("                绵阳单位（盖章）")
run.font.name = '仿宋_GB2312'
run.font.size = Pt(16)

p = doc.add_paragraph()
current_date = datetime.now().strftime("%Y年%m月%d日")
run = p.add_run(f"                {current_date}")
run.font.name = '仿宋_GB2312'
run.font.size = Pt(16)

# 保存文档
output_path = "单位车辆交通违法处理证明.docx"
doc.save(output_path)
print(f"[OK] Word document generated: {output_path}")
