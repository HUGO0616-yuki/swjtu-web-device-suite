import os
import sys
from cx_Freeze import setup, Executable

# 依赖项
build_exe_options = {
    "packages": ["PyQt5", "pyqtgraph", "numpy", "json", "datetime", "threading"],
    "excludes": [],
    "include_files": [
        # 包含当前目录下的map.html
        ("map.html", "map.html"),
        # 包含配置文件
        ("ntrip_config.ini", "ntrip_config.ini"),
    ],
    "include_msvcr": True,
}

# 主执行文件
base = None
if sys.platform == "win32":
    base = "Win32GUI"  # 使用Windows GUI

executables = [
    Executable(
        "new_gui.py",
        base=base,
        target_name="GNSS数据监控系统.exe",
        icon="icon.ico",  # 如果有图标的话
    )
]

setup(
    name="GNSS数据监控系统",
    version="1.0",
    description="GNSS数据监控系统",
    options={"build_exe": build_exe_options},
    executables=executables,
)