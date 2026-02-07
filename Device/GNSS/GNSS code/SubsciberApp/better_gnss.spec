# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# 收集所有必要的数据文件
added_files = [
    ('ntrip_config.ini', '.'),
    ('map.html', '.')
]

# 收集matplotlib相关资源
import matplotlib
matplotlib_path = matplotlib.__path__[0]

a = Analysis(
    ['gui.py'],
    pathex=[],
    binaries=[],
    datas=added_files + [(matplotlib_path, 'matplotlib')],
    hiddenimports=[
        # 核心依赖
        'matplotlib.backends.backend_tkagg',
        'matplotlib.backends.backend_agg',
        'matplotlib.backends.backend_qt5agg',
        'matplotlib.backends.backend_qt5',
        'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtWebEngineWidgets',
        'tkinter', 'tkinter.filedialog', 'tkinter.messagebox', 'tkinter.ttk',
        # 数据处理相关
        'numpy.core._methods', 'numpy.lib.format',
        'json', 'csv', 'datetime', 'threading', 'logging', 'subprocess',
        # 项目特定模块
        'config_manager', 'ntrip_subscriber', 'multi_writer', 'simple_file_writer'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GNSS数据监控系统',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # 启用控制台窗口以查看错误信息
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='logo.ico' if os.path.exists('logo.ico') else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GNSS数据监控系统',
)