"""
NTRIP订阅系统GUI - 集成配置管理和数据订阅监控
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import sys
import threading
import time
import logging
import subprocess
import json
from datetime import datetime

# 尝试导入matplotlib (可选，用于图表显示)
try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import matplotlib
    matplotlib.use("TkAgg")
    
    # 配置中文字体支持
    if sys.platform.startswith('win'):
        # Windows系统
        font_path = 'C:/Windows/Fonts/msyh.ttc'  # 微软雅黑字体路径
        if os.path.exists(font_path):
            from matplotlib import font_manager
            font_prop = font_manager.FontProperties(fname=font_path)
            matplotlib.rcParams['font.family'] = font_prop.get_name()
        else:
            # 使用其他备选方案
            matplotlib.rcParams['font.sans-serif'] = ['SimHei']  # 黑体
    elif sys.platform.startswith('darwin'):
        # macOS系统
        matplotlib.rcParams['font.sans-serif'] = ['Heiti TC']  # 黑体-繁
    else:
        # Linux系统
        matplotlib.rcParams['font.sans-serif'] = ['WenQuanYi Micro Hei']  # 文泉驿微米黑
    
    matplotlib.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

# 导入配置管理器
from config_manager import ConfigManager

# 导入核心功能
import ntrip_subscriber
from multi_writer import multi_writer

# 设置日志
logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
if not os.path.exists(logs_dir):
    os.makedirs(logs_dir, exist_ok=True)

# 创建日志记录器
def setup_logger(name, log_dir, level=logging.INFO):
    """设置日志记录器"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    if not logger.handlers:
        # 日志文件路径
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = os.path.join(log_dir, f'{name}_{timestamp}.log')
        
        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        
        # 格式化器
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # 添加处理器
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
    return logger

logger = setup_logger("ntrip_gui", logs_dir)

class NtripGUI:
    """NTRIP订阅系统GUI类"""
    
    def __init__(self, root):
        """
        初始化GUI
        
        Args:
            root: 根窗口
        """
        self.root = root
        self.root.title("NTRIP订阅系统")
        self.root.geometry("1000x700")
        
        # 确保数据目录存在
        self.project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_dir = os.path.join(self.project_root, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        logger.info(f"数据目录: {self.data_dir}")
        
        # 设置multi_writer的数据根目录
        result = multi_writer.set_data_root_dir(self.data_dir)
        if result:
            logger.info(f"已设置multi_writer的数据根目录: {self.data_dir}")
        else:
            logger.error(f"设置multi_writer的数据根目录失败: {self.data_dir}")
        
        # 创建配置管理器
        self.config_manager = ConfigManager()
        
        # 状态变量
        self.status_var = tk.StringVar(value="就绪")
        self.running_subscribers = {}  # 存储正在运行的订阅者
        
        # 创建菜单
        self._create_menu()
        
        # 创建主界面
        self._create_main_ui()
        
        # 设置关闭窗口处理
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        
        # 加载配置
        self._load_config()
        
        logger.info("NTRIP订阅系统GUI已启动")
    
    def _create_menu(self):
        """创建菜单"""
        menubar = tk.Menu(self.root)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="加载配置", command=self._load_config)
        file_menu.add_command(label="保存配置", command=self._save_config)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._on_closing)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        # 操作菜单
        action_menu = tk.Menu(menubar, tearoff=0)
        action_menu.add_command(label="启动全部", command=self._start_all)
        action_menu.add_command(label="停止全部", command=self._stop_all)
        action_menu.add_separator()
        action_menu.add_command(label="环境配置", command=self._config_environment)
        menubar.add_cascade(label="操作", menu=action_menu)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="关于", command=self._show_about)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        self.root.config(menu=menubar)
    
    def _create_main_ui(self):
        """创建主界面"""
        # 创建主分割窗口
        self.main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 左侧面板 - 订阅者列表和控制
        self.left_frame = ttk.Frame(self.main_paned, width=300)
        self.main_paned.add(self.left_frame, weight=1)
        
        # 右侧面板 - 选项卡和详细信息
        self.right_frame = ttk.Frame(self.main_paned)
        self.main_paned.add(self.right_frame, weight=3)
        
        # 创建左侧界面
        self._create_left_ui()
        
        # 创建右侧选项卡
        self.notebook = ttk.Notebook(self.right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        
        # 创建监控选项卡
        self.monitor_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.monitor_tab, text="监控")
        self._create_monitor_ui()
        
        # 创建配置选项卡
        self.config_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.config_tab, text="配置管理")
        self._create_config_ui()
        
        # 创建环境选项卡
        self.env_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.env_tab, text="环境")
        self._create_env_ui()
        
        # 创建数据预览选项卡
        self.data_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.data_tab, text="数据预览")
        self._create_data_preview_ui()
        
        # 状态栏
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
    def _create_left_ui(self):
        """创建左侧界面"""
        # 使用垂直布局
        main_frame = ttk.Frame(self.left_frame)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=2, pady=5)
        
        # 顶部 - 订阅者列表框架
        list_frame = ttk.LabelFrame(main_frame, text="订阅者列表")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=2, pady=5)
        
        # 订阅者列表
        list_container = ttk.Frame(list_frame)
        list_container.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        
        self.subscriber_listbox = tk.Listbox(list_container, height=15, width=30)
        self.subscriber_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.subscriber_listbox.bind('<<ListboxSelect>>', self._on_subscriber_select)
        
        # 滚动条
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=self.subscriber_listbox.yview)
        self.subscriber_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 加载订阅者列表
        self._load_subscriber_list()
        
        # 订阅者列表按钮
        list_btn_frame = ttk.Frame(list_frame)
        list_btn_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=2, pady=2)
        
        ttk.Button(list_btn_frame, text="添加", command=self._add_subscriber, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(list_btn_frame, text="删除", command=self._delete_subscriber, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(list_btn_frame, text="刷新", command=self._refresh_subscriber_list, width=8).pack(side=tk.LEFT, padx=2)
        
        # 中部 - 操作区域
        op_area = ttk.Frame(main_frame)
        op_area.pack(fill=tk.X, padx=2, pady=5)
        
        # 左侧 - 单个订阅者操作
        op_frame = ttk.LabelFrame(op_area, text="订阅者操作")
        op_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)
        
        # ID选择
        id_frame = ttk.Frame(op_frame)
        id_frame.pack(fill=tk.X, padx=2, pady=2)
        
        ttk.Label(id_frame, text="ID:").pack(side=tk.LEFT)
        self.id_var = tk.StringVar()
        self.id_combo = ttk.Combobox(id_frame, textvariable=self.id_var, width=10)
        self.id_combo.pack(side=tk.LEFT, padx=5)
        
        # 更新ID列表
        self._update_id_combo()
        
        # 操作按钮
        btn_frame = ttk.Frame(op_frame)
        btn_frame.pack(fill=tk.X, padx=2, pady=2)
        
        ttk.Button(btn_frame, text="启动", command=self._start_single, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="停止", command=self._stop_single, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="查看详情", command=self._show_details, width=8).pack(side=tk.LEFT, padx=2)
        
        # 右侧 - 全局操作
        global_frame = ttk.LabelFrame(op_area, text="全局操作")
        global_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=2)
        
        ttk.Button(global_frame, text="启动全部", command=self._start_all, width=10).pack(fill=tk.X, padx=2, pady=2)
        ttk.Button(global_frame, text="停止全部", command=self._stop_all, width=10).pack(fill=tk.X, padx=2, pady=2)
        ttk.Button(global_frame, text="刷新状态", command=self._refresh_status, width=10).pack(fill=tk.X, padx=2, pady=2)
        
        # 底部 - 简易日志查看
        log_frame = ttk.LabelFrame(main_frame, text="最新日志")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=2, pady=5)
        
        self.quick_log = tk.Text(log_frame, height=10, wrap=tk.WORD)
        self.quick_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        log_scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.quick_log.yview)
        self.quick_log.configure(yscrollcommand=log_scrollbar.set)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 启动日志更新
        self._start_log_updater()
    
    def _create_monitor_ui(self):
        """创建监控界面"""
        # 使用网格布局
        self.monitor_tab.columnconfigure(0, weight=1)
        self.monitor_tab.rowconfigure(0, weight=1)
        
        # 状态显示区域
        status_frame = ttk.LabelFrame(self.monitor_tab, text="订阅者状态")
        status_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        status_frame.columnconfigure(0, weight=1)
        status_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview显示状态
        columns = ("ID", "状态", "MQTT连接", "数据量", "错误数", "缓冲区大小", "最后数据时间", "主题", "数据目录")
        self.status_tree = ttk.Treeview(status_frame, columns=columns, show="headings")
        
        # 设置列宽和标题
        col_widths = {
            "ID": 50, "状态": 60, "MQTT连接": 70, "数据量": 60, 
            "错误数": 60, "缓冲区大小": 80, "最后数据时间": 130, 
            "主题": 120, "数据目录": 150
        }
        
        for col in columns:
            self.status_tree.heading(col, text=col)
            self.status_tree.column(col, width=col_widths.get(col, 100), anchor=tk.CENTER)
            
        self.status_tree.grid(row=0, column=0, sticky="nsew")
        
        # 添加滚动条
        y_scrollbar = ttk.Scrollbar(status_frame, orient=tk.VERTICAL, command=self.status_tree.yview)
        self.status_tree.configure(yscroll=y_scrollbar.set)
        y_scrollbar.grid(row=0, column=1, sticky="ns")
        
        x_scrollbar = ttk.Scrollbar(status_frame, orient=tk.HORIZONTAL, command=self.status_tree.xview)
        self.status_tree.configure(xscroll=x_scrollbar.set)
        x_scrollbar.grid(row=1, column=0, sticky="ew")
        
        # 控制按钮框架
        control_frame = ttk.Frame(self.monitor_tab)
        control_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=5)
        
        # 左侧按钮
        left_btn_frame = ttk.Frame(control_frame)
        left_btn_frame.pack(side=tk.LEFT)
        
        ttk.Button(left_btn_frame, text="刷新状态", 
                   command=self._refresh_status).pack(side=tk.LEFT, padx=2)
        
        # 右侧信息
        info_frame = ttk.Frame(control_frame)
        info_frame.pack(side=tk.RIGHT)
        
        self.data_dir_var = tk.StringVar(value="数据目录: 未设置")
        ttk.Label(info_frame, textvariable=self.data_dir_var).pack(side=tk.RIGHT, padx=5)
        
        # 启动状态更新定时器
        self._start_status_updater()
    
    def _create_config_ui(self):
        """创建配置界面"""
        # 使用配置管理器的GUI
        from config_manager import ConfigManagerGUI
        self.config_gui = ConfigManagerGUI(
            self.config_tab, 
            self.config_manager,
            on_config_change=self._on_config_change
        )
        
    def _on_config_change(self):
        """配置变更回调"""
        # 重新加载订阅者列表
        self._load_subscriber_list()
        # 更新所有下拉框
        self._update_id_combo()
        # 刷新状态显示
        self._refresh_status()
        # 更新状态栏
        self.status_var.set("配置已更新")
    
    def _create_log_ui(self):
        """创建日志界面"""
        # 日志选择框架
        select_frame = ttk.Frame(self.log_tab, padding="10")
        select_frame.pack(fill=tk.X)
        
        ttk.Label(select_frame, text="选择日志:").pack(side=tk.LEFT)
        
        self.log_var = tk.StringVar(value="ntrip_gui")
        log_combo = ttk.Combobox(select_frame, textvariable=self.log_var, 
                                 values=["ntrip_gui", "ntrip_subscriber"])
        log_combo.pack(side=tk.LEFT, padx=5)
        log_combo.bind("<<ComboboxSelected>>", self._load_log)
        
        # 添加订阅者日志
        def update_log_list():
            ids = self.config_manager.get_subscriber_ids()
            log_values = ["ntrip_gui", "ntrip_subscriber"]
            for id in ids:
                log_values.append(f"ntrip{id}")
            log_combo['values'] = log_values
        
        update_log_list()
        
        ttk.Button(select_frame, text="刷新", 
                   command=self._load_log).pack(side=tk.LEFT, padx=5)
        ttk.Button(select_frame, text="清除", 
                   command=lambda: self.log_text.delete(1.0, tk.END)).pack(side=tk.LEFT, padx=5)
        
        # 日志显示区域
        log_frame = ttk.Frame(self.log_tab, padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = tk.Text(log_frame, wrap=tk.WORD)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 滚动条
        log_scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 加载初始日志
        self._load_log()
    
    def _create_env_ui(self):
        """创建环境配置界面"""
        # 使用网格布局
        self.env_tab.columnconfigure(0, weight=1)
        self.env_tab.rowconfigure(0, weight=1)
        
        # 环境配置框架
        env_frame = ttk.LabelFrame(self.env_tab, text="环境配置")
        env_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        env_frame.columnconfigure(1, weight=1)
        
        # Python解释器
        ttk.Label(env_frame, text="Python解释器:").grid(row=0, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.python_var = tk.StringVar(value=sys.executable)
        python_entry = ttk.Entry(env_frame, textvariable=self.python_var)
        python_entry.grid(row=0, column=1, sticky=tk.EW, pady=5, padx=5)
        
        ttk.Button(env_frame, text="浏览", 
                   command=lambda: self._browse_file(self.python_var)).grid(row=0, column=2, padx=5)
        
        # 工作目录
        ttk.Label(env_frame, text="工作目录:").grid(row=1, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.work_dir_var = tk.StringVar(value=os.path.dirname(os.path.abspath(__file__)))
        work_dir_entry = ttk.Entry(env_frame, textvariable=self.work_dir_var)
        work_dir_entry.grid(row=1, column=1, sticky=tk.EW, pady=5, padx=5)
        
        ttk.Button(env_frame, text="浏览", 
                   command=lambda: self._browse_directory(self.work_dir_var)).grid(row=1, column=2, padx=5)
        
        # 配置文件
        ttk.Label(env_frame, text="配置文件:").grid(row=2, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.config_file_var = tk.StringVar(value="ntrip_config.ini")
        config_file_entry = ttk.Entry(env_frame, textvariable=self.config_file_var)
        config_file_entry.grid(row=2, column=1, sticky=tk.EW, pady=5, padx=5)
        
        ttk.Button(env_frame, text="浏览", 
                   command=lambda: self._browse_file(self.config_file_var)).grid(row=2, column=2, padx=5)
        
        # 数据存储目录
        ttk.Label(env_frame, text="数据存储目录:").grid(row=3, column=0, sticky=tk.W, pady=5, padx=5)
        
        # 默认数据目录 - 使用项目根目录下的data目录
        default_data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
        self.data_dir_var = tk.StringVar(value=default_data_dir)
        data_dir_entry = ttk.Entry(env_frame, textvariable=self.data_dir_var)
        data_dir_entry.grid(row=3, column=1, sticky=tk.EW, pady=5, padx=5)
        
        ttk.Button(env_frame, text="浏览", 
                   command=lambda: self._browse_directory(self.data_dir_var)).grid(row=3, column=2, padx=5)
        
        # 日志级别
        ttk.Label(env_frame, text="日志级别:").grid(row=4, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.log_level_var = tk.StringVar(value="INFO")
        log_level_combo = ttk.Combobox(env_frame, textvariable=self.log_level_var, 
                                      values=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        log_level_combo.grid(row=4, column=1, sticky=tk.W, pady=5, padx=5)
        
        # 保存按钮
        btn_frame = ttk.Frame(env_frame)
        btn_frame.grid(row=5, column=0, columnspan=3, sticky=tk.E, pady=10)
        
        ttk.Button(btn_frame, text="保存环境配置", 
                   command=self._save_env_config).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="应用", 
                   command=self._apply_env_config).pack(side=tk.RIGHT, padx=5)
    
    def _browse_file(self, var):
        """浏览文件"""
        filename = filedialog.askopenfilename()
        if filename:
            var.set(filename)
    
    def _browse_directory(self, var):
        """浏览目录"""
        directory = filedialog.askdirectory()
        if directory:
            var.set(directory)
            
            # 如果是数据目录变量，立即应用
            if var == self.data_dir_var:
                # 设置multi_writer的数据根目录
                result = multi_writer.set_data_root_dir(directory)
                if result:
                    self.status_var.set(f"已应用数据目录: {directory}")
                    logger.info(f"已设置multi_writer的数据根目录: {directory}")
                else:
                    error_msg = f"设置数据目录失败: {directory}"
                    self.status_var.set(error_msg)
                    logger.error(error_msg)
                    messagebox.showerror("错误", error_msg)
    
    def _create_data_preview_ui(self):
        """创建增强版数据预览界面"""
        # 使用网格布局
        self.data_tab.columnconfigure(0, weight=1)
        self.data_tab.rowconfigure(0, weight=1)
        self.data_tab.rowconfigure(1, weight=1)  # 增加图形化区域的行
        
        # =========================== 上半部分 - 数据预览和详情 ===========================
        top_frame = ttk.Frame(self.data_tab)
        top_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # 创建水平分隔窗口
        top_paned = ttk.PanedWindow(top_frame, orient=tk.HORIZONTAL)
        top_paned.pack(fill=tk.BOTH, expand=True)
        
        # 1. 左侧 - 数据记录模块
        data_record_frame = ttk.LabelFrame(top_paned, text="数据记录")
        top_paned.add(data_record_frame, weight=1)
        
        # 数据记录内容
        record_content = ttk.Frame(data_record_frame, padding=10)
        record_content.pack(fill=tk.BOTH, expand=True)
        
        # 执行对象
        ttk.Label(record_content, text="执行对象:").grid(row=0, column=0, sticky="w", pady=5)
        self.data_subscriber_var = tk.StringVar()
        data_sub_combo = ttk.Combobox(record_content, textvariable=self.data_subscriber_var, width=15)
        data_sub_combo.grid(row=0, column=1, sticky="w", padx=5, pady=5)
        data_sub_combo['values'] = self.config_manager.get_subscriber_ids()
        if data_sub_combo['values']:
            data_sub_combo.current(0)
        
        # 存储路径
        ttk.Label(record_content, text="存储路径:").grid(row=1, column=0, sticky="w", pady=5)
        self.data_path_display = ttk.Label(record_content, text="D:/GNSS/Data/")
        self.data_path_display.grid(row=1, column=1, sticky="w", pady=5)
        
        # 运行时间
        ttk.Label(record_content, text="运行时间:").grid(row=2, column=0, sticky="w", pady=5)
        self.runtime_display = ttk.Label(record_content, text="00:00:00")
        self.runtime_display.grid(row=2, column=1, sticky="w", pady=5)
        
        # 卫星数
        ttk.Label(record_content, text="卫星数量:").grid(row=3, column=0, sticky="w", pady=5)
        self.satellite_display = ttk.Label(record_content, text="0")
        self.satellite_display.grid(row=3, column=1, sticky="w", pady=5)
        
        # 定位状态
        ttk.Label(record_content, text="定位状态:").grid(row=4, column=0, sticky="w", pady=5)
        self.position_status_display = ttk.Label(record_content, text="未连接")
        self.position_status_display.grid(row=4, column=1, sticky="w", pady=5)
        
        # 2. 中间 - 原始数据交互模块
        raw_data_frame = ttk.LabelFrame(top_paned, text="原始数据交互")
        top_paned.add(raw_data_frame, weight=2)
        
        # 创建原始数据显示区域
        self.raw_data_display = tk.Text(raw_data_frame, wrap=tk.WORD, font=("Consolas", 10))
        self.raw_data_display.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 添加滚动条
        raw_data_scroll = ttk.Scrollbar(self.raw_data_display, orient=tk.VERTICAL, command=self.raw_data_display.yview)
        self.raw_data_display.configure(yscrollcommand=raw_data_scroll.set)
        raw_data_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 底部按钮
        raw_data_buttons = ttk.Frame(raw_data_frame)
        raw_data_buttons.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(raw_data_buttons, text="全通道发送", 
                  command=lambda: self._send_raw_data()).pack(side=tk.LEFT, padx=5)
        ttk.Button(raw_data_buttons, text="新建行", 
                  command=lambda: self._new_line_raw_data()).pack(side=tk.LEFT, padx=5)
        
        # 3. 右侧 - 地图跟踪模块
        map_frame = ttk.LabelFrame(top_paned, text="地图跟踪")
        top_paned.add(map_frame, weight=2)
        
        # 地图显示区域
        self.map_display = ttk.Label(map_frame, text="地图加载中...", anchor="center", 
                                   background="#f0f0f0")
        self.map_display.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 底部位置信息
        map_info_frame = ttk.Frame(map_frame)
        map_info_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(map_info_frame, text="当前位置:").pack(side=tk.LEFT)
        self.map_position = ttk.Label(map_info_frame, text="未定位")
        self.map_position.pack(side=tk.LEFT, padx=5)
        
        # =========================== 下半部分 - 图形化 ===========================
        chart_frame = ttk.LabelFrame(self.data_tab, text="图形化")
        chart_frame.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        
        # 创建图形显示
        if MATPLOTLIB_AVAILABLE:
            # 创建图形
            self.figure = Figure(figsize=(5, 4), dpi=100)
            
            # 创建主轴(左侧Y轴)用于经纬度
            self.ax1 = self.figure.add_subplot(111)
            
            # 创建第二个Y轴(右侧)用于高度
            self.ax2 = self.ax1.twinx()
            
            # 设置标签
            self.ax1.set_xlabel('时间')
            self.ax1.set_ylabel('经纬度(°)')
            self.ax2.set_ylabel('高度(m)')
            
            # 设置标题和网格
            self.figure.suptitle('GNSS数据趋势图')
            self.ax1.grid(True, alpha=0.3)
            
            # 初始化曲线 - 经纬度在左侧轴，高度在右侧轴
            self.longitude_line, = self.ax1.plot([], [], 'b-', label='经度')
            self.latitude_line, = self.ax1.plot([], [], 'g-', label='纬度')
            self.altitude_line, = self.ax2.plot([], [], 'r-', label='高度')
            
            # 合并图例 - 将两个轴的图例合并显示
            lines = [self.longitude_line, self.latitude_line, self.altitude_line]
            labels = ['经度', '纬度', '高度']
            self.ax1.legend(lines, labels, loc='upper right')
            
            # 设置颜色，使Y轴标签颜色与对应线条颜色匹配
            self.ax1.yaxis.label.set_color('blue')  # 左侧轴标签为蓝色(对应经纬度)
            self.ax2.yaxis.label.set_color('red')   # 右侧轴标签为红色(对应高度)
            
            # 创建画布
            self.canvas = FigureCanvasTkAgg(self.figure, master=chart_frame)
            self.canvas.draw()
            self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
            
            # 初始化数据
            self.chart_data = {
                'times': [],
                'longitude': [],
                'latitude': [],
                'altitude': []
            }
        else:
            # 如果无法导入matplotlib，使用简单的提示信息
            ttk.Label(chart_frame, text="请安装matplotlib库以启用图形显示功能").pack(pady=20)
        
        # 控制框架
        control_frame = ttk.Frame(self.data_tab)
        control_frame.grid(row=2, column=0, sticky="ew", padx=5, pady=5)
        
        # 更新订阅者选择绑定
        data_sub_combo.bind("<<ComboboxSelected>>", self._on_data_subscriber_change)
        
        # 刷新按钮
        ttk.Button(control_frame, text="刷新数据", 
                  command=self._refresh_data_preview).pack(side=tk.LEFT, padx=5)
        
        # 自动刷新选项
        self.auto_refresh_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="自动刷新", 
                      variable=self.auto_refresh_var).pack(side=tk.LEFT, padx=5)
        
        # 文件浏览按钮
        ttk.Button(control_frame, text="浏览文件", 
                  command=self._browse_data_files).pack(side=tk.LEFT, padx=5)
        
        # 启动数据更新
        self._start_enhanced_data_updater()
    
    def _start_log_updater(self):
        """启动日志更新器"""
        # 创建日志队列
        self.log_queue = []
        self.max_log_lines = 100  # 最多显示100行日志
        
        # 创建日志处理器
        class QueueHandler(logging.Handler):
            def __init__(self, queue):
                super().__init__()
                self.queue = queue
                
            def emit(self, record):
                try:
                    msg = self.format(record)
                    self.queue.append(msg)
                    # 保持队列大小
                    while len(self.queue) > 100:
                        self.queue.pop(0)
                except Exception:
                    self.handleError(record)
        
        # 添加处理器到根日志记录器
        root_logger = logging.getLogger()
        self.queue_handler = QueueHandler(self.log_queue)
        self.queue_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        root_logger.addHandler(self.queue_handler)
        
        # 定期更新日志显示
        def update_log():
            if self.log_queue:
                # 清空日志
                self.quick_log.delete(1.0, tk.END)
                # 显示最新的日志
                for msg in self.log_queue[-30:]:  # 只显示最新的30行
                    self.quick_log.insert(tk.END, msg + "\n")
                # 滚动到底部
                self.quick_log.see(tk.END)
            # 每秒更新一次
            self.root.after(1000, update_log)
        
        # 启动更新
        update_log()
    
    def _start_data_preview_updater(self):
        """启动原始数据预览更新器(保留旧方法以兼容)"""
        # 调用新的增强型数据更新器
        self._start_enhanced_data_updater()
        
    def _start_enhanced_data_updater(self):
        """启动增强的数据更新器"""
        # 存储最近数据
        self.recent_data_points = []
        
        # 定义更新函数
        def update_data_view():
            if hasattr(self, 'auto_refresh_var') and not self.auto_refresh_var.get():
                self.root.after(2000, update_data_view)
                return
                
            try:
                # 获取选中的订阅者ID
                subscriber_id = self.data_subscriber_var.get()
                if not subscriber_id or subscriber_id not in self.running_subscribers:
                    self.root.after(2000, update_data_view)
                    return
                    
                # 获取订阅者
                subscriber = self.running_subscribers[subscriber_id]
                
                # 更新数据记录区信息
                if hasattr(subscriber, 'get_status'):
                    status = subscriber.get_status()
                    
                    # 更新运行时间 - 只显示格式化后的时间，不计算
                    if 'last_data_time' in status:
                        # 提取时间部分，如果格式为"2025-09-26 21:51:48"
                        if ' ' in status['last_data_time']:
                            self.runtime_display.config(text=status['last_data_time'].split(' ')[1])
                    
                    # 更新卫星数
                    if 'data_count' in status:
                        self.satellite_display.config(text=str(status['data_count']))
                    
                    # 更新定位状态
                    if 'fix_quality' in status:
                        fix_quality = status.get('fix_quality')
                        if fix_quality == 4:
                            status_text = "RTK-FIX"
                            self.position_status_display.config(text=status_text, foreground="green")
                        elif fix_quality == 3:
                            status_text = "RTK-FLOAT"
                            self.position_status_display.config(text=status_text, foreground="orange")
                        else:
                            status_text = "单点定位"
                            self.position_status_display.config(text=status_text, foreground="black")
                    
                    # 更新数据路径
                    if 'data_dir' in status:
                        self.data_path_display.config(text=status['data_dir'])
                
                # 更新原始数据显示
                if hasattr(subscriber, 'recent_data') and subscriber.recent_data:
                    # 获取最新数据
                    latest_data = subscriber.recent_data[-1]
                    
                    # 添加到文本框 - 只保留最新的数据
                    self.raw_data_display.delete(1.0, tk.END)
                    self.raw_data_display.insert(tk.END, f"最新数据 ({datetime.now().strftime('%H:%M:%S')}):\n")
                    self.raw_data_display.insert(tk.END, json.dumps(latest_data, indent=2, ensure_ascii=False))
                    
                    # 更新地图位置显示
                    if 'latitude' in latest_data and 'longitude' in latest_data:
                        lat = latest_data['latitude']
                        lng = latest_data['longitude']
                        self.map_position.config(text=f"{lat:.7f}, {lng:.7f}")
                    
                    # 更新图表数据
                    if MATPLOTLIB_AVAILABLE and hasattr(self, 'chart_data'):
                        # 添加数据点
                        current_time = datetime.now().strftime('%H:%M:%S')
                        self.chart_data['times'].append(current_time)
                        self.chart_data['latitude'].append(latest_data.get('latitude', 0))
                        self.chart_data['longitude'].append(latest_data.get('longitude', 0))
                        self.chart_data['altitude'].append(latest_data.get('altitude', 0))
                        
                        # 限制数据点数量
                        max_points = 30  # 显示最近30个点
                        if len(self.chart_data['times']) > max_points:
                            self.chart_data['times'] = self.chart_data['times'][-max_points:]
                            self.chart_data['latitude'] = self.chart_data['latitude'][-max_points:]
                            self.chart_data['longitude'] = self.chart_data['longitude'][-max_points:]
                            self.chart_data['altitude'] = self.chart_data['altitude'][-max_points:]
                        
                    # 更新图表
                    if hasattr(self, 'longitude_line') and hasattr(self, 'latitude_line') and hasattr(self, 'altitude_line'):
                        x_range = range(len(self.chart_data['times']))
                        
                        # 更新曲线数据 - 经纬度在左侧轴，高度在右侧轴
                        self.longitude_line.set_data(x_range, self.chart_data['longitude'])
                        self.latitude_line.set_data(x_range, self.chart_data['latitude'])
                        self.altitude_line.set_data(x_range, self.chart_data['altitude'])
                        
                        # 调整轴范围
                        if len(x_range) > 0:
                            # X轴范围
                            self.ax1.set_xlim(0, max(x_range))
                            
                            # 左侧Y轴(经纬度)范围
                            geo_data = self.chart_data['longitude'] + self.chart_data['latitude']
                            if geo_data:
                                geo_min = min(geo_data)
                                geo_max = max(geo_data)
                                geo_margin = (geo_max - geo_min) * 0.1 if geo_max > geo_min else 0.1
                                self.ax1.set_ylim(geo_min - geo_margin, geo_max + geo_margin)
                            
                            # 右侧Y轴(高度)范围
                            alt_data = self.chart_data['altitude']
                            if alt_data:
                                alt_min = min(alt_data)
                                alt_max = max(alt_data)
                                alt_margin = (alt_max - alt_min) * 0.1 if alt_max > alt_min else 0.1
                                self.ax2.set_ylim(alt_min - alt_margin, alt_max + alt_margin)
                        
                        # 设置X轴标签
                        if len(self.chart_data['times']) > 0:
                            # 仅显示部分标签，避免拥挤
                            step = max(1, len(self.chart_data['times']) // 5)
                            self.ax1.set_xticks(list(range(0, len(self.chart_data['times']), step)))
                            self.ax1.set_xticklabels([self.chart_data['times'][i] for i in range(0, len(self.chart_data['times']), step)])
                        
                        # 重绘图表
                        self.figure.canvas.draw_idle()
            
            except Exception as e:
                logger.error(f"更新数据视图出错: {str(e)}")
            
            # 每2秒更新一次
            self.root.after(2000, update_data_view)
        
        # 启动更新
        update_data_view()
    
    def _on_data_subscriber_change(self, event):
        """处理数据预览中订阅者选择变更"""
        # 清空图表数据
        if MATPLOTLIB_AVAILABLE and hasattr(self, 'chart_data'):
            self.chart_data = {
                'times': [],
                'longitude': [],
                'latitude': [],
                'altitude': []
            }
        
        # 清空原始数据显示
        if hasattr(self, 'raw_data_display'):
            self.raw_data_display.delete(1.0, tk.END)
        
        # 重置状态显示
        if hasattr(self, 'runtime_display'):
            self.runtime_display.config(text="00:00:00")
        if hasattr(self, 'satellite_display'):
            self.satellite_display.config(text="0")
        if hasattr(self, 'position_status_display'):
            self.position_status_display.config(text="未连接", foreground="black")
        if hasattr(self, 'map_position'):
            self.map_position.config(text="未定位")
    
    def _send_raw_data(self):
        """发送原始数据功能"""
        messagebox.showinfo("功能提示", "此功能用于发送数据到设备，当前版本尚未实现")
    
    def _new_line_raw_data(self):
        """在原始数据显示中创建新行"""
        if hasattr(self, 'raw_data_display'):
            self.raw_data_display.insert(tk.END, "\n")
            self.raw_data_display.see(tk.END)
    
    def _refresh_data_preview(self):
        """刷新数据预览"""
        try:
            # 获取选中的订阅者
            subscriber_id = self.preview_id_var.get()
            if not subscriber_id:
                messagebox.showinfo("提示", "请先选择一个订阅者")
                return
                
            # 优先从multi_writer获取当前文件
            latest_file = multi_writer.get_current_file(subscriber_id)
            
            # 如果multi_writer没有文件，则从文件系统查找
            if not latest_file:
                # 检查是否有数据文件
                data_dir = multi_writer.get_data_dir(subscriber_id)
                if not data_dir:
                    data_dir = os.path.join(self.data_dir_var.get(), subscriber_id)
                
                if not os.path.exists(data_dir):
                    messagebox.showinfo("提示", f"数据目录不存在: {data_dir}")
                    return
                    
                # 查找最新的CSV文件
                csv_files = []
                for root, dirs, files in os.walk(data_dir):
                    for file in files:
                        if file.endswith('.csv'):
                            csv_files.append(os.path.join(root, file))
                
                if not csv_files:
                    messagebox.showinfo("提示", "没有找到CSV文件")
                    return
                    
                # 按修改时间排序，获取最新的文件
                csv_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                latest_file = csv_files[0]
                
            # 显示写入统计信息
            stats = multi_writer.get_stats()
            if subscriber_id in stats:
                stat = stats[subscriber_id]
                self.status_var.set(f"写入统计: 成功={stat['write_count']}, 失败={stat['error_count']}")
                logger.info(f"订阅者 {subscriber_id} 写入统计: 成功={stat['write_count']}, 失败={stat['error_count']}")
            
            # 读取CSV文件
            import csv
            with open(latest_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                
            # 清空树
            for i in self.data_tree.get_children():
                self.data_tree.delete(i)
                
            # 添加数据，最多显示20行
            for row in rows[-20:]:
                self.data_tree.insert("", tk.END, values=(
                    row.get('timestamp', ''),
                    row.get('longitude', ''),
                    row.get('latitude', ''),
                    row.get('altitude', ''),
                    row.get('num_sat', ''),
                    row.get('fix_quality', '未知'),  # 使用fix_quality作为质量
                    row.get('accuracy', '未知')  # 确保显示精度
                ))
                
            self.status_var.set(f"已加载数据文件: {os.path.basename(latest_file)}")
            
        except Exception as e:
            messagebox.showerror("错误", f"刷新数据预览失败: {str(e)}")
            logger.error(f"刷新数据预览失败: {str(e)}")
    
    def _browse_data_files(self):
        """浏览数据文件"""
        try:
            # 获取选中的订阅者
            subscriber_id = self.preview_id_var.get()
            if not subscriber_id:
                messagebox.showinfo("提示", "请先选择一个订阅者")
                return
                
            # 打开数据目录
            data_dir = os.path.join(self.data_dir_var.get(), subscriber_id)
            if not os.path.exists(data_dir):
                # 尝试创建目录
                try:
                    os.makedirs(data_dir, exist_ok=True)
                except:
                    pass
            
            # 使用系统文件浏览器打开目录
            if os.path.exists(data_dir):
                if sys.platform == 'win32':
                    os.startfile(data_dir)
                elif sys.platform == 'darwin':  # macOS
                    subprocess.run(['open', data_dir])
                else:  # Linux
                    subprocess.run(['xdg-open', data_dir])
            else:
                messagebox.showinfo("提示", f"数据目录不存在: {data_dir}")
                
        except Exception as e:
            messagebox.showerror("错误", f"打开数据目录失败: {str(e)}")
            logger.error(f"打开数据目录失败: {str(e)}")
    
    def _save_env_config(self):
        """保存环境配置"""
        try:
            # 检查Python解释器是否存在
            python_path = self.python_var.get()
            if not os.path.exists(python_path):
                messagebox.showerror("错误", "Python解释器路径不存在")
                return
                
            # 检查工作目录是否存在
            work_dir = self.work_dir_var.get()
            if not os.path.exists(work_dir):
                messagebox.showerror("错误", "工作目录不存在")
                return
                
            # 检查数据目录
            data_dir = self.data_dir_var.get()
            if not os.path.exists(data_dir):
                try:
                    os.makedirs(data_dir, exist_ok=True)
                    self.status_var.set(f"已创建数据目录: {data_dir}")
                except Exception as e:
                    messagebox.showerror("错误", f"创建数据目录失败: {str(e)}")
                    return
            
            # 保存环境配置
            env_config = {
                "python_path": python_path,
                "work_dir": work_dir,
                "config_file": self.config_file_var.get(),
                "data_dir": data_dir,
                "log_level": self.log_level_var.get()
            }
            
            # 保存到文件
            import json
            config_file = os.path.join(work_dir, "env_config.json")
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(env_config, f, indent=4)
                
            # 应用配置
            self._apply_env_config()
                
            messagebox.showinfo("成功", "环境配置已保存")
            self.status_var.set("环境配置已保存")
            
        except Exception as e:
            messagebox.showerror("错误", f"保存环境配置失败: {str(e)}")
            logger.error(f"保存环境配置失败: {str(e)}")
    
    def _apply_env_config(self):
        """应用环境配置"""
        try:
            # 应用数据目录
            data_dir = self.data_dir_var.get()
            if data_dir:
                # 设置multi_writer的数据根目录
                result = multi_writer.set_data_root_dir(data_dir)
                if result:
                    logger.info(f"已设置multi_writer的数据根目录: {data_dir}")
                    self.status_var.set(f"已应用数据目录: {data_dir}")
                else:
                    error_msg = f"设置数据目录失败: {data_dir}"
                    logger.error(error_msg)
                    self.status_var.set(error_msg)
                    messagebox.showerror("错误", error_msg)
                
                # 旧代码兼容部分已删除，file_manager.py已不再使用
                # 数据目录现在完全由multi_writer管理
                logger.info(f"数据目录已更新: {data_dir}")
                
            # 应用日志级别
            log_level_str = self.log_level_var.get()
            log_level = getattr(logging, log_level_str, logging.INFO)
            logging.getLogger().setLevel(log_level)
            logger.setLevel(log_level)
            logger.info(f"已应用日志级别: {log_level_str}")
            
            # 更新UI显示
            self.data_dir_var.set(data_dir)
            
        except Exception as e:
            error_msg = f"应用环境配置失败: {str(e)}"
            messagebox.showerror("错误", error_msg)
            logger.error(error_msg)
            import traceback
            logger.error(traceback.format_exc())
    
    def _load_subscriber_list(self):
        """加载订阅者列表"""
        try:
            # 清空列表
            self.subscriber_listbox.delete(0, tk.END)
            
            # 获取所有订阅者ID
            subscriber_ids = self.config_manager.get_subscriber_ids()
            
            # 添加到列表
            for subscriber_id in subscriber_ids:
                self.subscriber_listbox.insert(tk.END, subscriber_id)
                
            # 更新下拉框
            self._update_id_combo()
                
        except Exception as e:
            logger.error(f"加载订阅者列表出错: {str(e)}")
            
    def _update_id_combo(self):
        """更新ID下拉框"""
        try:
            subscriber_ids = self.config_manager.get_subscriber_ids()
            
            # 更新订阅者操作下拉框
            if hasattr(self, 'id_combo'):
                self.id_combo['values'] = subscriber_ids
                if subscriber_ids:
                    self.id_var.set(subscriber_ids[0])
                else:
                    self.id_var.set("")
                
            # 更新数据预览下拉框
            if hasattr(self, 'preview_id_var'):
                preview_combo = self.data_tab.winfo_children()[1].winfo_children()[1]
                if isinstance(preview_combo, ttk.Combobox):
                    preview_combo['values'] = subscriber_ids
                    self.preview_id_var.set(subscriber_ids[0] if subscriber_ids else "")
                
        except Exception as e:
            logger.error(f"更新ID下拉框出错: {str(e)}")
            
    def _refresh_subscriber_list(self):
        """刷新订阅者列表"""
        # 重新加载配置
        self.config_manager.reload_config()
        # 刷新列表
        self._load_subscriber_list()
        # 更新状态栏
        self.status_var.set("订阅者列表已刷新")
        
    def _add_subscriber(self):
        """添加订阅者"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("添加新订阅者")
        dialog.geometry("400x200")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 创建表单框架
        form_frame = ttk.Frame(dialog, padding="10")
        form_frame.pack(fill=tk.BOTH, expand=True)
        
        # ID类型选择
        ttk.Label(form_frame, text="订阅者类型:").grid(row=0, column=0, sticky=tk.W, pady=5)
        type_var = tk.StringVar(value="NTRIP")
        type_combo = ttk.Combobox(form_frame, textvariable=type_var, values=["NTRIP", "ROVER", "BASE"])
        type_combo.grid(row=0, column=1, sticky=tk.W, pady=5)
        
        # ID编号
        ttk.Label(form_frame, text="订阅者编号:").grid(row=1, column=0, sticky=tk.W, pady=5)
        number_var = tk.StringVar()
        number_entry = ttk.Entry(form_frame, textvariable=number_var, width=10)
        number_entry.grid(row=1, column=1, sticky=tk.W, pady=5)
        
        # 完整ID预览
        ttk.Label(form_frame, text="完整ID:").grid(row=2, column=0, sticky=tk.W, pady=5)
        id_preview_var = tk.StringVar()
        ttk.Entry(form_frame, textvariable=id_preview_var, state="readonly", width=20).grid(row=2, column=1, sticky=tk.W, pady=5)
        
        # 更新ID预览
        def update_preview(*args):
            id_type = type_var.get()
            number = number_var.get().strip()
            if number:
                id_preview_var.set(f"{id_type}{number}")
            else:
                id_preview_var.set("")
        
        type_var.trace_add("write", update_preview)
        number_var.trace_add("write", update_preview)
        
        def confirm():
            id_type = type_var.get()
            number = number_var.get().strip()
            
            # 验证编号
            if not number:
                messagebox.showerror("错误", "请输入订阅者编号")
                return
            
            # 构建完整ID
            subscriber_id = f"{id_type}{number}"
            
            # 检查是否已存在
            if subscriber_id in self.config_manager.get_subscriber_ids():
                messagebox.showerror("错误", f"订阅者 {subscriber_id} 已存在")
                return
            
            # 获取默认配置
            default_config = self.config_manager.get_default_subscriber_config(subscriber_id)
            
            # 添加配置
            if self.config_manager.add_subscriber_config(subscriber_id, default_config):
                # 保存到文件
                if self.config_manager.save_config():
                    messagebox.showinfo("成功", f"订阅者 {subscriber_id} 已添加")
                    # 刷新列表
                    self._load_subscriber_list()
                    # 选中新添加的订阅者
                    for i, item in enumerate(self.subscriber_listbox.get(0, tk.END)):
                        if item == subscriber_id:
                            self.subscriber_listbox.selection_set(i)
                            self.subscriber_listbox.see(i)
                            self._on_subscriber_select(None)
                            break
                else:
                    messagebox.showerror("错误", "保存配置文件失败")
            else:
                messagebox.showerror("错误", f"添加订阅者 {subscriber_id} 失败")
                
            dialog.destroy()
        
        # 按钮框架
        btn_frame = ttk.Frame(dialog, padding="10")
        btn_frame.pack(fill=tk.X)
        
        ttk.Button(btn_frame, text="确定", command=confirm).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
        
        # 居中显示
        dialog.update_idletasks()
        width = dialog.winfo_width()
        height = dialog.winfo_height()
        x = (dialog.winfo_screenwidth() // 2) - (width // 2)
        y = (dialog.winfo_screenheight() // 2) - (height // 2)
        dialog.geometry('{}x{}+{}+{}'.format(width, height, x, y))
        
    def _delete_subscriber(self):
        """删除订阅者"""
        # 获取选中项
        selection = self.subscriber_listbox.curselection()
        if not selection:
            messagebox.showerror("错误", "请先选择一个订阅者")
            return
            
        # 获取选中的订阅者
        subscriber_id = self.subscriber_listbox.get(selection[0])
        
        # 确认删除
        if not messagebox.askyesno("确认", f"确定要删除订阅者 {subscriber_id} 吗？"):
            return
        
        # 检查是否正在运行
        if subscriber_id in self.running_subscribers:
            messagebox.showerror("错误", f"订阅者 {subscriber_id} 正在运行，请先停止")
            return
        
        # 删除配置
        if self.config_manager.delete_subscriber_config(subscriber_id):
            # 保存到文件
            if self.config_manager.save_config():
                messagebox.showinfo("成功", f"订阅者 {subscriber_id} 已删除")
                # 刷新列表
                self._load_subscriber_list()
            else:
                messagebox.showerror("错误", "保存配置文件失败")
        else:
            messagebox.showerror("错误", f"删除订阅者 {subscriber_id} 失败")
    
    def _load_config(self):
        """加载配置"""
        try:
            self.config_manager.reload_config()
            self.status_var.set("配置已加载")
            
            # 更新界面
            self._load_subscriber_list()
            self._refresh_status()
            
        except Exception as e:
            messagebox.showerror("错误", f"加载配置失败: {str(e)}")
            logger.error(f"加载配置失败: {str(e)}")
    
    def _save_config(self):
        """保存配置"""
        try:
            self.config_manager.save_config()
            messagebox.showinfo("成功", "配置已保存")
            self.status_var.set("配置已保存")
            
        except Exception as e:
            messagebox.showerror("错误", f"保存配置失败: {str(e)}")
            logger.error(f"保存配置失败: {str(e)}")
    
    def _start_all(self):
        """启动所有订阅者"""
        try:
            # 获取所有订阅者ID
            subscriber_ids = self.config_manager.get_subscriber_ids()
            
            # 启动每个订阅者
            for subscriber_id in subscriber_ids:
                self._start_subscriber(subscriber_id)
                
            self.status_var.set(f"已启动 {len(subscriber_ids)} 个订阅者")
            
        except Exception as e:
            messagebox.showerror("错误", f"启动订阅者失败: {str(e)}")
            logger.error(f"启动订阅者失败: {str(e)}")
    
    def _stop_all(self):
        """停止所有订阅者"""
        try:
            # 停止每个订阅者
            for subscriber_id in list(self.running_subscribers.keys()):
                self._stop_subscriber(subscriber_id)
                
            self.status_var.set("所有订阅者已停止")
            
        except Exception as e:
            messagebox.showerror("错误", f"停止订阅者失败: {str(e)}")
            logger.error(f"停止订阅者失败: {str(e)}")
    
    def _start_single(self):
        """启动单个订阅者"""
        subscriber_id = self.id_var.get()
        if not subscriber_id:
            messagebox.showerror("错误", "请选择订阅者ID")
            return
            
        self._start_subscriber(subscriber_id)
    
    def _stop_single(self):
        """停止单个订阅者"""
        subscriber_id = self.id_var.get()
        if not subscriber_id:
            messagebox.showerror("错误", "请选择订阅者ID")
            return
            
        self._stop_subscriber(subscriber_id)
    
    def _start_subscriber(self, subscriber_id):
        """启动订阅者"""
        try:
            # 检查是否已在运行
            if subscriber_id in self.running_subscribers:
                messagebox.showinfo("提示", f"订阅者 {subscriber_id} 已在运行")
                return
                
            # 获取配置
            config = self.config_manager.get_subscriber_config(subscriber_id)
            if not config:
                messagebox.showerror("错误", f"找不到订阅者 {subscriber_id} 的配置")
                return
                
            # 启动订阅者
            subscriber = ntrip_subscriber.NtripSubscriber(subscriber_id, config)
            success = subscriber.start()
            
            if success:
                self.running_subscribers[subscriber_id] = subscriber
                self.status_var.set(f"订阅者 {subscriber_id} 已启动")
                logger.info(f"订阅者 {subscriber_id} 已启动")
            else:
                messagebox.showerror("错误", f"启动订阅者 {subscriber_id} 失败")
                
        except Exception as e:
            messagebox.showerror("错误", f"启动订阅者 {subscriber_id} 失败: {str(e)}")
            logger.error(f"启动订阅者 {subscriber_id} 失败: {str(e)}")
    
    def _stop_subscriber(self, subscriber_id):
        """停止订阅者"""
        try:
            # 检查是否在运行
            if subscriber_id not in self.running_subscribers:
                messagebox.showinfo("提示", f"订阅者 {subscriber_id} 未运行")
                return
                
            # 停止订阅者
            subscriber = self.running_subscribers[subscriber_id]
            subscriber.stop()
            
            # 从运行列表中移除
            del self.running_subscribers[subscriber_id]
            
            self.status_var.set(f"订阅者 {subscriber_id} 已停止")
            logger.info(f"订阅者 {subscriber_id} 已停止")
            
        except Exception as e:
            messagebox.showerror("错误", f"停止订阅者 {subscriber_id} 失败: {str(e)}")
            logger.error(f"停止订阅者 {subscriber_id} 失败: {str(e)}")
    
    def _refresh_status(self):
        """刷新状态显示"""
        try:
            # 清空树
            for i in self.status_tree.get_children():
                self.status_tree.delete(i)
                
            # 更新状态
            for subscriber_id, subscriber in self.running_subscribers.items():
                try:
                    status = subscriber.get_status()
                    self.status_tree.insert("", tk.END, values=(
                        subscriber_id,
                        "运行中" if status['running'] else "已停止",
                        "已连接" if status['mqtt_connected'] else "未连接",
                        status['data_count'],
                        status['error_count'],
                        status['buffer_size'],
                        status['last_data_time'],
                        status['topic'],
                        status.get('data_dir', "未设置")
                    ))
                except Exception as e:
                    logger.error(f"更新状态出错: {str(e)}")
                    
            self.status_var.set(f"当前有 {len(self.running_subscribers)} 个订阅者在运行")
            
            # 检查是否有数据文件生成
            try:
                data_dir = self.data_dir_var.get()
                if os.path.exists(data_dir):
                    # 查找所有CSV文件
                    csv_count = 0
                    for root, dirs, files in os.walk(data_dir):
                        for file in files:
                            if file.endswith('.csv'):
                                csv_count += 1
                    
                    if csv_count > 0:
                        self.status_var.set(f"当前有 {len(self.running_subscribers)} 个订阅者在运行，已生成 {csv_count} 个CSV文件")
            except Exception as e:
                logger.error(f"检查数据文件出错: {str(e)}")
            
        except Exception as e:
            logger.error(f"刷新状态出错: {str(e)}")
    
    def _start_status_updater(self):
        """启动状态更新定时器"""
        def updater():
            while True:
                try:
                    # 在主线程中更新UI
                    self.root.after(0, self._refresh_status)
                    time.sleep(1)  # 每秒更新一次
                except Exception as e:
                    logger.error(f"状态更新线程出错: {str(e)}")
                    time.sleep(5)  # 出错后等待5秒
                    
        # 启动更新线程
        threading.Thread(target=updater, daemon=True).start()
    
    def _show_details(self):
        """显示订阅者详情"""
        subscriber_id = self.id_var.get()
        if not subscriber_id:
            messagebox.showerror("错误", "请选择订阅者ID")
            return
            
        # 检查是否在运行
        if subscriber_id not in self.running_subscribers:
            messagebox.showinfo("提示", f"订阅者 {subscriber_id} 未运行")
            return
            
        # 获取状态
        subscriber = self.running_subscribers[subscriber_id]
        status = subscriber.get_status()
        
        # 显示详情
        details = f"订阅者ID: {subscriber_id}\n"
        details += f"状态: {'运行中' if status['running'] else '已停止'}\n"
        details += f"MQTT连接: {'已连接' if status['mqtt_connected'] else '未连接'}\n"
        details += f"数据量: {status['data_count']}\n"
        details += f"错误数: {status['error_count']}\n"
        details += f"缓冲区大小: {status['buffer_size']}\n"
        details += f"最后数据时间: {status['last_data_time']}\n"
        details += f"主题: {status['topic']}\n"
        
        messagebox.showinfo(f"订阅者 {subscriber_id} 详情", details)
    
    def _load_log(self, event=None):
        """加载日志"""
        try:
            log_name = self.log_var.get()
            
            # 清空日志文本
            self.log_text.delete(1.0, tk.END)
            
            # 查找最新的日志文件
            log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
            log_files = [f for f in os.listdir(log_dir) if f.startswith(log_name) and f.endswith('.log')]
            
            if log_files:
                # 按修改时间排序
                log_files.sort(key=lambda x: os.path.getmtime(os.path.join(log_dir, x)), reverse=True)
                latest_log = os.path.join(log_dir, log_files[0])
                
                # 读取日志文件
                with open(latest_log, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                    self.log_text.insert(tk.END, log_content)
                    
                # 滚动到底部
                self.log_text.see(tk.END)
                
                self.status_var.set(f"已加载日志: {latest_log}")
            else:
                self.log_text.insert(tk.END, f"找不到 {log_name} 的日志文件")
                
        except Exception as e:
            self.log_text.insert(tk.END, f"加载日志出错: {str(e)}")
            logger.error(f"加载日志出错: {str(e)}")
    
    def _config_environment(self):
        """配置环境"""
        # 切换到环境选项卡
        self.notebook.select(self.env_tab)
    
    def _show_about(self):
        """显示关于对话框"""
        messagebox.showinfo("关于", "NTRIP订阅系统\n版本: 1.0.0\n作者: GNSS团队")
    
    def _on_subscriber_select(self, event):
        """订阅者列表选择事件"""
        try:
            # 获取选中的索引
            selection = self.subscriber_listbox.curselection()
            if not selection:
                return
                
            # 获取选中的订阅者ID
            subscriber_id = self.subscriber_listbox.get(selection[0])
            
            # 更新ID变量
            self.id_var.set(subscriber_id)
            
            # 如果在运行，显示状态
            if subscriber_id in self.running_subscribers:
                subscriber = self.running_subscribers[subscriber_id]
                status = subscriber.get_status()
                
                # 更新状态栏
                self.status_var.set(f"已选择订阅者: {subscriber_id}, 状态: {'运行中' if status['running'] else '已停止'}")
            else:
                self.status_var.set(f"已选择订阅者: {subscriber_id}, 状态: 未运行")
                
        except Exception as e:
            logger.error(f"选择订阅者出错: {str(e)}")
    
    def _on_closing(self):
        """关闭窗口处理"""
        if messagebox.askokcancel("退出", "确定要退出吗？"):
            # 停止所有订阅者
            self._stop_all()
            
            # 销毁窗口
            self.root.destroy()


def main():
    """主函数"""
    try:
        # 创建根窗口
        root = tk.Tk()
        
        # 创建应用程序
        app = NtripGUI(root)
        
        # 运行主循环
        root.mainloop()
        
    except Exception as e:
        logger.error(f"程序运行出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        
        # 显示错误对话框
        if 'root' in locals() and root:
            messagebox.showerror("错误", f"程序运行出错: {str(e)}")
        
    return 0


if __name__ == "__main__":
    sys.exit(main())