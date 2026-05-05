"""
单位车辆交通违法处理证明 - 批量生成工具

使用方法:
1. pip install python-docx
2. 准备数据文件 data.xlsx 或 data.csv
3. python generate_proof.py
"""

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import pandas as pd
from pathlib import Path
from datetime import datetime


# ====================== 配置区域 ======================

# 输出目录
OUTPUT_DIR = Path("生成的证明文件")
OUTPUT_DIR.mkdir(exist_ok=True)

# ====================== 模板样式 ======================

TITLE_STYLE = {
    'font_name': '黑体',
    'font_size': 22,
    'bold': True,
    'align': WD_ALIGN_PARAGRAPH.CENTER
}

HEADER_STYLE = {
    'font_name': '仿宋_GB2312',
    'font_size': 16,
    'bold': True,
    'align': WD_ALIGN_PARAGRAPH.LEFT
}

CONTENT_STYLE = {
    'font_name': '仿宋_GB2312',
    'font_size': 16,
    'align': WD_ALIGN_PARAGRAPH.LEFT
}

UNDERLINE_LENGTH = {
    'short': 15,      # 姓名等短字段
    'medium': 20,     # 身份证号
    'long': 25        # 车牌号
}


def create_proof_document(
    employee_name: str,
    id_number: str,
    phone: str,
    vehicle_number: str,
    start_date: str,
    end_date: str,
    unit_name: str = "绵阳",
    police_unit: str = "绵阳市公安局交警直属二大队"
) -> Document:
    """
    创建交通违法处理证明文档

    Args:
        employee_name: 员工姓名
        id_number: 身份证号码
        phone: 联系电话
        vehicle_number: 单位车辆车牌号
        start_date: 开始日期 (格式: YYYY-MM)
        end_date: 结束日期 (格式: YYYY-MM)
        unit_name: 单位名称
        police_unit: 交警单位名称
    """
    doc = Document()

    # 设置页面边距
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1.5)
        section.bottom_margin = Inches(1.5)
        section.left_margin = Inches(1.5)
        section.right_margin = Inches(1.5)

    # 1. 地区标题
    p = doc.add_paragraph()
    run = p.add_run(unit_name)
    run.font.name = TITLE_STYLE['font_name']
    run.font.size = Pt(TITLE_STYLE['font_size'])
    run.font.bold = TITLE_STYLE['bold']
    run.font.color.rgb = RGBColor(0, 0, 0)
    p.alignment = TITLE_STYLE['align']

    # 2. 证明标题
    p = doc.add_paragraph()
    run = p.add_run("单位车辆交通违法处理证明")
    run.font.name = TITLE_STYLE['font_name']
    run.font.size = Pt(TITLE_STYLE['font_size'])
    run.font.bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 空行
    doc.add_paragraph()

    # 3. 称呼
    p = doc.add_paragraph()
    run = p.add_run(f"{police_unit}：")
    run.font.name = HEADER_STYLE['font_name']
    run.font.size = Pt(HEADER_STYLE['font_size'])
    run.font.bold = True

    # 4. 正文内容
    # 第一段：员工信息
    p = doc.add_paragraph()
    p.add_run("    我单位员工姓名：")
    add_underline(p, employee_name, UNDERLINE_LENGTH['short'])
    p.add_run("，身份证号码：")
    add_underline(p, id_number, UNDERLINE_LENGTH['medium'])
    p.add_run("，联系电话：")
    add_underline(p, phone, UNDERLINE_LENGTH['short'])
    set_paragraph_style(p, CONTENT_STYLE)

    # 第二段：车辆信息
    p = doc.add_paragraph()
    p.add_run("    单位车辆：")
    add_underline(p, vehicle_number, UNDERLINE_LENGTH['long'])
    p.add_run("，现前来办理驾驶该车")
    set_paragraph_style(p, CONTENT_STYLE)

    # 第三段：时间信息
    p = doc.add_paragraph()
    p.add_run("    ")
    add_underline(p, start_date, UNDERLINE_LENGTH['short'])
    p.add_run("至")
    add_underline(p, end_date, UNDERLINE_LENGTH['short'])
    p.add_run("期间的交通违法。")
    set_paragraph_style(p, CONTENT_STYLE)

    # 5. 结尾
    p = doc.add_paragraph()
    run = p.add_run("特此证明")
    run.font.name = CONTENT_STYLE['font_name']
    run.font.size = Pt(CONTENT_STYLE['font_size'])
    run.font.bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 空行
    doc.add_paragraph()
    doc.add_paragraph()

    # 6. 单位名称和日期
    p = doc.add_paragraph()
    p.add_run(f"                {unit_name}单位（盖章）")
    set_paragraph_style(p, CONTENT_STYLE)

    p = doc.add_paragraph()
    current_date = datetime.now().strftime("%Y年%m月%d日")
    p.add_run(f"                {current_date}")
    set_paragraph_style(p, CONTENT_STYLE)

    return doc


def add_underline(paragraph, text: str, length: int):
    """添加带下划线的文本"""
    run = paragraph.add_run(text)
    run.font.underline = True


def set_paragraph_style(paragraph, style_dict: dict):
    """设置段落样式"""
    for run in paragraph.runs:
        run.font.name = style_dict['font_name']
        run.font.size = Pt(style_dict['font_size'])
    paragraph.alignment = style_dict.get('align', WD_ALIGN_PARAGRAPH.LEFT)


# ====================== 批量生成功能 ======================

def batch_generate_from_excel(file_path: str):
    """从 Excel 文件批量生成证明"""
    df = pd.read_excel(file_path)

    required_columns = ['员工姓名', '身份证号', '联系电话', '车牌号', '开始日期', '结束日期']
    for col in required_columns:
        if col not in df.columns:
            raise ValueError(f"Excel 文件缺少必需列: {col}")

    for idx, row in df.iterrows():
        doc = create_proof_document(
            employee_name=str(row['员工姓名']),
            id_number=str(row['身份证号']),
            phone=str(row['联系电话']),
            vehicle_number=str(row['车牌号']),
            start_date=str(row['开始日期']),
            end_date=str(row['结束日期']),
            unit_name=row.get('单位名称', '绵阳'),
            police_unit=row.get('交警单位', '绵阳市公安局交警直属二大队')
        )

        filename = f"{row['员工姓名']}_{row['车牌号']}_交通违法处理证明.docx"
        output_path = OUTPUT_DIR / filename
        doc.save(output_path)
        print(f"✓ 已生成: {filename}")

    print(f"\n共生成 {len(df)} 份证明文件，保存在: {OUTPUT_DIR.absolute()}")


def generate_sample_excel():
    """生成示例 Excel 数据文件"""
    sample_data = {
        '员工姓名': ['张三', '李四', '王五'],
        '身份证号': ['510702199001011234', '510702199002022345', '510702199003033456'],
        '联系电话': ['13800138000', '13900139000', '13700137000'],
        '车牌号': ['川B12345', '川B67890', '川B11111'],
        '开始日期': ['2024-01', '2024-03', '2024-06'],
        '结束日期': ['2024-12', '2024-12', '2024-12'],
        '单位名称': ['绵阳', '绵阳', '绵阳'],
        '交警单位': ['绵阳市公安局交警直属二大队', '绵阳市公安局交警直属二大队', '绵阳市公安局交警直属二大队']
    }

    df = pd.DataFrame(sample_data)
    df.to_excel('数据模板.xlsx', index=False)
    print("✓ 已生成数据模板: 数据模板.xlsx")
    print("  请编辑该文件后，运行: python generate_proof.py 数据模板.xlsx")


# ====================== 主程序 ======================

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # 从命令行指定的文件批量生成
        batch_generate_from_excel(sys.argv[1])
    else:
        # 单个示例
        print("=== 生成示例证明 ===")
        doc = create_proof_document(
            employee_name="张三",
            id_number="510702199001011234",
            phone="13800138000",
            vehicle_number="川B12345",
            start_date="2024-01",
            end_date="2024-12"
        )
        output_path = OUTPUT_DIR / "示例证明_张三.docx"
        doc.save(output_path)
        print(f"✓ 已生成示例: {output_path.absolute()}")

        print("\n=== 批量生成 ===")
        print("如需批量生成，请先运行以下命令生成数据模板：")
        print("  python generate_proof.py --template")
        print("\n然后编辑生成的 Excel 文件，再运行：")
        print("  python generate_proof.py 数据模板.xlsx")

    if '--template' in sys.argv:
        generate_sample_excel()
