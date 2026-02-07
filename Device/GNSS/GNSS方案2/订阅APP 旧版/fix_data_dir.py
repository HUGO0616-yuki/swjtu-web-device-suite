"""
修复数据目录更改错误的辅助脚本
"""
import os
import sys
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("fix_data_dir")

def main():
    """修复gui.py中对file_manager的依赖"""
    try:
        # 获取gui.py文件路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        gui_path = os.path.join(script_dir, "gui.py")
        
        # 检查文件是否存在
        if not os.path.exists(gui_path):
            logger.error(f"找不到gui.py文件: {gui_path}")
            return False
            
        # 读取文件内容
        with open(gui_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # 检查是否包含对file_manager的引用
        if 'import file_manager' in content:
            # 替换引用
            new_content = content.replace(
                '                # 兼容旧代码，修改file_manager.py中的DATA_DIR变量\n                import file_manager\n                file_manager.DATA_DIR = data_dir\n                logger.info(f"已应用数据目录到file_manager: {data_dir}")',
                '                # 旧代码兼容部分已删除，file_manager.py已不再使用\n                # 数据目录现在完全由multi_writer管理\n                logger.info(f"数据目录已更新: {data_dir}")'
            )
            
            # 写入修改后的内容
            with open(gui_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
                
            logger.info(f"成功修复gui.py中的file_manager依赖")
            return True
        else:
            logger.info(f"gui.py文件已经修复，无需再次修改")
            return True
            
    except Exception as e:
        logger.error(f"修复过程中出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False

if __name__ == "__main__":
    print("正在修复数据目录更改错误...")
    result = main()
    if result:
        print("修复成功！现在可以正常更改数据存储目录了。")
    else:
        print("修复失败，请手动修改gui.py文件。")
    input("按Enter键退出...")
