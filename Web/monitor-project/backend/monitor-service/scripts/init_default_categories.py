"""
初始化默认文档分类
"""
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.config import settings

# 创建数据库连接
engine = create_engine(settings.DATABASE_URL, echo=True)

# 默认分类数据
default_categories = [
    {
        'name': '技术文档',
        'code': 'technical',
        'description': '技术规范、设计方案、API文档等技术相关文档',
        'icon': '📖',
        'color': '#409eff',
        'sort_order': 1,
        'parent_id': None
    },
    {
        'name': 'API文档',
        'code': 'api',
        'description': 'API接口文档、数据字典等',
        'icon': '🔌',
        'color': '#f56c6c',
        'sort_order': 1,
        'parent_id': 'technical'  # 技术文档的子分类
    },
    {
        'name': '设计文档',
        'code': 'design',
        'description': 'UI设计、架构设计等',
        'icon': '🎨',
        'color': '#9063bf',
        'sort_order': 2,
        'parent_id': 'technical'  # 技术文档的子分类
    },
    {
        'name': '用户手册',
        'code': 'manual',
        'description': '用户操作手册、使用指南等',
        'icon': '📚',
        'color': '#67c23a',
        'sort_order': 2,
        'parent_id': None
    },
    {
        'name': '维护文档',
        'code': 'maintenance',
        'description': '系统维护、运维手册、故障排除等',
        'icon': '🔧',
        'color': '#e6a23c',
        'sort_order': 3,
        'parent_id': None
    },
    {
        'name': '项目文档',
        'code': 'project',
        'description': '项目计划、需求文档、测试报告等',
        'icon': '📁',
        'color': '#909399',
        'sort_order': 4,
        'parent_id': None
    }
]

def init_categories():
    """初始化文档分类"""
    print("=" * 60)
    print("开始初始化文档分类...")
    print("=" * 60)

    with engine.connect() as conn:
        # 首先检查是否已有分类
        result = conn.execute(text("SELECT COUNT(*) FROM document_categories"))
        count = result.scalar()

        if count > 0:
            print(f"数据库中已有 {count} 个分类，跳过初始化。")
            return

        print("数据库中没有分类，开始插入默认分类...")

        # 创建一个临时字典来存储分类的code到ID的映射
        code_to_id = {}

        # 先插入一级分类（parent_id为None的）
        for category in default_categories:
            if category['parent_id'] is None:
                try:
                    result = conn.execute(text("""
                        INSERT INTO document_categories
                        (name, code, description, icon, color, sort_order, parent_id, created_by, created_at, updated_at)
                        VALUES
                        (:name, :code, :description, :icon, :color, :sort_order, NULL, 1, NOW(), NOW())
                    """), category)

                    # 获取插入的ID
                    category_id = conn.execute(text("SELECT LAST_INSERT_ID()")).scalar()
                    code_to_id[category['code']] = category_id
                    print(f"✅ 创建一级分类: {category['name']} (ID: {category_id})")

                except Exception as e:
                    print(f"❌ 创建分类失败: {category['name']} - {str(e)}")

        # 再插入二级分类（parent_id不为None的）
        for category in default_categories:
            if category['parent_id'] is not None:
                try:
                    # 查找父分类的ID
                    parent_code = category['parent_id']
                    parent_id = code_to_id.get(parent_code)

                    if parent_id is None:
                        print(f"⚠️  跳过分类 {category['name']}：找不到父分类 {parent_code}")
                        continue

                    # 插入子分类
                    result = conn.execute(text("""
                        INSERT INTO document_categories
                        (name, code, description, icon, color, sort_order, parent_id, created_by, created_at, updated_at)
                        VALUES
                        (:name, :code, :description, :icon, :color, :sort_order, :parent_id, 1, NOW(), NOW())
                    """), {
                        **category,
                        'parent_id': parent_id  # 使用实际的父分类ID
                    })

                    category_id = conn.execute(text("SELECT LAST_INSERT_ID()")).scalar()
                    print(f"✅ 创建子分类: {category['name']} (父分类ID: {parent_id})")

                except Exception as e:
                    print(f"❌ 创建子分类失败: {category['name']} - {str(e)}")

        # 确认提交
        conn.commit()

        # 验证插入结果
        result = conn.execute(text("SELECT COUNT(*) FROM document_categories"))
        total = result.scalar()

        print("=" * 60)
        print(f"✅ 初始化完成！共创建 {total} 个文档分类")
        print("=" * 60)

        # 显示所有分类
        result = conn.execute(text("""
            SELECT c.id, c.name, c.code, c.icon, c.color,
                   p.name as parent_name
            FROM document_categories c
            LEFT JOIN document_categories p ON c.parent_id = p.id
            ORDER BY c.sort_order, c.id
        """))

        categories = result.fetchall()
        print("\n当前分类列表：")
        print("-" * 80)
        for cat in categories:
            if cat[5]:  # 有父分类
                print(f"  [{cat[0]}]   └─ {cat[2]} - {cat[1]} {cat[3]}")
            else:
                print(f"  [{cat[0]}] {cat[2]} - {cat[1]} {cat[3]}")
        print("-" * 80)

        print("\n✅ 默认分类初始化成功！现在可以上传文档了。")

if __name__ == '__main__':
    try:
        init_categories()
    except Exception as e:
        print(f"❌ 初始化失败: {str(e)}")
        import traceback
        traceback.print_exc()
