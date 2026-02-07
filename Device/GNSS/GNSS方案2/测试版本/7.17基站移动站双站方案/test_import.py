#!/usr/bin/env python
# -*- coding: utf-8 -*-

try:
    import gnss_manager
    print("导入测试成功!")
    print("gnss_manager模块已成功导入")
except ImportError as e:
    print(f"导入失败: {e}")
except SyntaxError as e:
    print(f"语法错误: {e}")
except Exception as e:
    print(f"其他错误: {type(e).__name__}: {e}") 