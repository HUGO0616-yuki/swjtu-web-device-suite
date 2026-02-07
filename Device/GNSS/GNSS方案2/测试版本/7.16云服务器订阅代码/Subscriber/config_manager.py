"""
NTRIP配置管理器 - 用于管理ntrip_config.ini配置文件
提供添加、删除、修改配置的功能，并支持在GUI中嵌入使用
"""
import os
import configparser
import logging
from typing import Dict, Any, List, Optional, Tuple
import tkinter as tk
from tkinter import ttk, messagebox

class ConfigManager:
    """NTRIP配置管理器类"""
    
    def __init__(self, config_path: str = "ntrip_config.ini"):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径，默认为ntrip_config.ini
        """
        # 设置日志
        self.logger = logging.getLogger("config_manager")
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
        
        # 配置文件路径
        if not os.path.isabs(config_path):
            self.config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), config_path)
        else:
            self.config_path = config_path
            
        self.logger.info(f"配置文件路径: {self.config_path}")
        
        # 加载配置
        self.config = self._load_config()
        
    def _load_config(self) -> configparser.ConfigParser:
        """加载配置文件"""
        # 检查配置文件是否存在，不存在则创建默认配置
        if not os.path.exists(self.config_path):
            self.logger.info(f"配置文件 {self.config_path} 不存在，创建默认配置")
            self._create_default_config()
        
        # 加载配置
        config = configparser.ConfigParser()
        config.read(self.config_path, encoding='utf-8')
        
        return config
    
    def _create_default_config(self) -> None:
        """创建默认配置文件"""
        config = configparser.ConfigParser()
        
        # 全局配置
        config['GLOBAL'] = {
            'check_interval': '30',  # 状态检查间隔（秒）
            'auto_restart': 'true',  # 是否自动重启
            'data_dir': 'data'       # 数据根目录
        }
        
        # 默认三个NTRIP订阅者配置
        for i in range(1, 4):
            section = f'NTRIP{i}'
            config[section] = {
                'enabled': 'true',
                'module_name': 'ntrip',
                'broker': '8.137.34.245',
                'port': '1883',
                'topic': f'GPS/Ntrip/{i}',
                'username': f'Ntrip{i}' if i > 1 else 'Basestation',
                'password': 'root123.',
                'buffer_size': '1000',
                'flush_interval': '5',
                'batch_size': '100',
                'queue_size': '5000'
            }
        
        # 写入配置文件
        with open(self.config_path, 'w', encoding='utf-8') as f:
            config.write(f)
        
        self.logger.info(f"默认配置文件已创建: {self.config_path}")
    
    def save_config(self) -> bool:
        """保存配置到文件"""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                self.config.write(f)
            self.logger.info(f"配置已保存到: {self.config_path}")
            return True
        except Exception as e:
            self.logger.error(f"保存配置时出错: {str(e)}")
            return False
    
    def reload_config(self) -> None:
        """重新加载配置"""
        self.config = self._load_config()
        self.logger.info("配置已重新加载")
    
    def get_global_config(self) -> Dict[str, Any]:
        """获取全局配置"""
        if 'GLOBAL' not in self.config:
            self.logger.warning("配置中没有GLOBAL部分，返回默认值")
            return {
                'check_interval': 30,
                'auto_restart': True,
                'data_dir': 'data'
            }
        
        return {
            'check_interval': self.config.getint('GLOBAL', 'check_interval', fallback=30),
            'auto_restart': self.config.getboolean('GLOBAL', 'auto_restart', fallback=True),
            'data_dir': self.config.get('GLOBAL', 'data_dir', fallback='data')
        }
    
    def set_global_config(self, config_dict: Dict[str, Any]) -> bool:
        """设置全局配置"""
        try:
            if 'GLOBAL' not in self.config:
                self.config.add_section('GLOBAL')
                
            for key, value in config_dict.items():
                self.config.set('GLOBAL', key, str(value))
                
            self.logger.info("全局配置已更新")
            return True
        except Exception as e:
            self.logger.error(f"设置全局配置时出错: {str(e)}")
            return False
    
    def get_subscriber_ids(self) -> List[str]:
        """获取所有订阅者ID"""
        subscriber_ids = []
        for section in self.config.sections():
            if section != 'GLOBAL':  # 排除全局配置
                subscriber_id = section  # 使用完整的section名称作为ID
                subscriber_ids.append(subscriber_id)
                
        return sorted(subscriber_ids)
    
    def get_subscriber_config(self, subscriber_id: str) -> Optional[Dict[str, Any]]:
        """获取指定订阅者的配置"""
        # 如果subscriber_id已经包含前缀，则直接使用
        section = subscriber_id if subscriber_id in self.config else f'NTRIP{subscriber_id}'
        if section not in self.config:
            self.logger.warning(f"配置中没有 {section} 部分")
            return None
        
        # 获取该部分的所有配置项
        config_dict = {}
        for key, value in self.config[section].items():
            # 转换特定类型
            if key == 'enabled':
                config_dict[key] = self.config.getboolean(section, key, fallback=True)
            elif key in ['port', 'buffer_size', 'flush_interval', 'batch_size', 'queue_size']:
                config_dict[key] = self.config.getint(section, key, fallback=0)
            else:
                config_dict[key] = value
                
        return config_dict
    
    def add_subscriber_config(self, subscriber_id: str, config_dict: Dict[str, Any]) -> bool:
        """添加新的订阅者配置"""
        # 如果subscriber_id不包含前缀，则添加前缀
        section = subscriber_id if subscriber_id.upper().startswith('NTRIP') or subscriber_id.upper().startswith('ROVER') or subscriber_id.upper().startswith('BASE') else f'NTRIP{subscriber_id}'
        
        # 检查是否已存在
        if section in self.config:
            self.logger.warning(f"配置中已存在 {section} 部分")
            return False
        
        try:
            # 添加新部分
            self.config.add_section(section)
            
            # 设置配置项
            for key, value in config_dict.items():
                self.config.set(section, key, str(value))
                
            self.logger.info(f"已添加订阅者配置: {section}")
            return True
        except Exception as e:
            self.logger.error(f"添加订阅者配置时出错: {str(e)}")
            return False
    
    def update_subscriber_config(self, subscriber_id: str, config_dict: Dict[str, Any]) -> bool:
        """更新订阅者配置"""
        # 如果subscriber_id已经包含前缀，则直接使用
        section = subscriber_id if subscriber_id in self.config else f'NTRIP{subscriber_id}'
        
        # 检查是否存在
        if section not in self.config:
            self.logger.warning(f"配置中不存在 {section} 部分")
            return False
        
        try:
            # 更新配置项
            for key, value in config_dict.items():
                self.config.set(section, key, str(value))
                
            self.logger.info(f"已更新订阅者配置: {section}")
            return True
        except Exception as e:
            self.logger.error(f"更新订阅者配置时出错: {str(e)}")
            return False
    
    def delete_subscriber_config(self, subscriber_id: str) -> bool:
        """删除订阅者配置"""
        # 如果subscriber_id已经包含前缀，则直接使用
        section = subscriber_id if subscriber_id in self.config else f'NTRIP{subscriber_id}'
        
        # 检查是否存在
        if section not in self.config:
            self.logger.warning(f"配置中不存在 {section} 部分")
            return False
        
        try:
            # 删除部分
            self.config.remove_section(section)
            
            self.logger.info(f"已删除订阅者配置: {section}")
            return True
        except Exception as e:
            self.logger.error(f"删除订阅者配置时出错: {str(e)}")
            return False
    
    def get_default_subscriber_config(self, subscriber_id: str) -> Dict[str, Any]:
        """获取默认订阅者配置"""
        # 提取ID的类型前缀和数字部分
        import re
        match = re.match(r'^([A-Za-z]+)(\d+)$', subscriber_id)
        if match:
            prefix = match.group(1).upper()
            number = match.group(2)
            topic = f'GPS/{prefix}/{number}'
            username = f'{prefix}{number}'
        else:
            # 如果没有匹配到格式，使用默认值
            topic = f'GPS/Ntrip/{subscriber_id}'
            username = f'Ntrip{subscriber_id}'
            
        return {
            'enabled': 'true',
            'module_name': 'ntrip',  # 我们始终使用ntrip作为模块名
            'broker': '8.137.34.245',
            'port': '1883',
            'topic': topic,
            'username': username,
            'password': 'root123.',
            'buffer_size': '1000',
            'flush_interval': '5',
            'batch_size': '100',
            'queue_size': '5000'
        }


class ConfigManagerGUI:
    """配置管理器GUI类，可嵌入到其他窗口"""
    
    def __init__(self, parent: tk.Widget, config_manager: ConfigManager = None, on_config_change=None):
        """
        初始化配置管理器GUI
        
        Args:
            parent: 父窗口
            config_manager: 配置管理器实例，如果为None则创建新实例
            on_config_change: 配置变更回调函数
        """
        self.parent = parent
        self.config_manager = config_manager or ConfigManager()
        self.on_config_change = on_config_change
        
        # 创建GUI组件
        self._create_widgets()
        
        # 加载配置
        self._load_subscriber_list()
        
    def _create_widgets(self):
        """创建GUI组件"""
        # 主框架
        self.main_frame = ttk.Frame(self.parent, padding="10")
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 左侧 - 垂直布局
        self.left_frame = ttk.Frame(self.main_frame)
        self.left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        # 订阅者列表框架
        list_frame = ttk.LabelFrame(self.left_frame, text="订阅者列表")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # 订阅者列表容器
        list_container = ttk.Frame(list_frame)
        list_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 订阅者列表
        self.subscriber_listbox = tk.Listbox(list_container, width=25, height=15)
        self.subscriber_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.subscriber_listbox.bind('<<ListboxSelect>>', self._on_subscriber_select)
        
        # 滚动条
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL, command=self.subscriber_listbox.yview)
        self.subscriber_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 按钮框架 - 放在订阅者列表下方
        btn_frame = ttk.Frame(self.left_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(btn_frame, text="添加", command=self._add_subscriber, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="删除", command=self._delete_subscriber, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="刷新", command=self._load_subscriber_list, width=8).pack(side=tk.LEFT, padx=2)
        
        # 全局配置框架 - 放在按钮框架下方
        self.global_frame = ttk.LabelFrame(self.left_frame, text="全局配置")
        self.global_frame.pack(fill=tk.X, pady=5)
        
        # 全局配置字段
        self.global_vars = {}
        global_fields = [
            ("check_interval", "检查间隔(秒)"),
            ("auto_restart", "自动重启"),
            ("data_dir", "数据目录")
        ]
        
        global_inner_frame = ttk.Frame(self.global_frame, padding=5)
        global_inner_frame.pack(fill=tk.X)
        
        for i, (field, label) in enumerate(global_fields):
            ttk.Label(global_inner_frame, text=f"{label}:").grid(row=i, column=0, sticky=tk.W, padx=5, pady=2)
            
            if field == "auto_restart":
                var = tk.BooleanVar()
                entry = ttk.Checkbutton(global_inner_frame, variable=var)
            else:
                var = tk.StringVar()
                entry = ttk.Entry(global_inner_frame, textvariable=var)
                
            entry.grid(row=i, column=1, sticky=tk.EW, padx=5, pady=2)
            self.global_vars[field] = var
        
        global_inner_frame.columnconfigure(1, weight=1)
        
        ttk.Button(global_inner_frame, text="保存全局配置", 
                   command=self._save_global_config).grid(row=len(global_fields), column=0, columnspan=2, sticky=tk.E, padx=5, pady=5)
        
        # 右侧 - 配置详情
        self.right_frame = ttk.LabelFrame(self.main_frame, text="配置详情")
        self.right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        
        # 配置表单
        self.form_frame = ttk.Frame(self.right_frame, padding=10)
        self.form_frame.pack(fill=tk.BOTH, expand=True)
        
        # 创建表单字段
        self.form_entries = {}
        self.form_vars = {}
        
        fields = [
            ("enabled", "启用", "checkbutton"),
            ("module_name", "模块名称", "entry"),
            ("broker", "MQTT服务器", "entry"),
            ("port", "MQTT端口", "entry"),
            ("topic", "MQTT主题", "entry"),
            ("username", "用户名", "entry"),
            ("password", "密码", "entry"),
            ("buffer_size", "缓冲区大小", "entry"),
            ("flush_interval", "刷新间隔", "entry"),
            ("batch_size", "批处理大小", "entry"),
            ("queue_size", "队列大小", "entry")
        ]
        
        for i, (field, label, field_type) in enumerate(fields):
            ttk.Label(self.form_frame, text=f"{label}:").grid(row=i, column=0, sticky=tk.W, pady=2)
            
            if field_type == "checkbutton":
                var = tk.BooleanVar()
                entry = ttk.Checkbutton(self.form_frame, variable=var)
                entry.grid(row=i, column=1, sticky=tk.W, pady=2)
                self.form_vars[field] = var
                self.form_entries[field] = entry
            else:
                var = tk.StringVar()
                entry = ttk.Entry(self.form_frame, textvariable=var)
                entry.grid(row=i, column=1, sticky=tk.EW, pady=2)
                self.form_vars[field] = var
                self.form_entries[field] = entry
        
        self.form_frame.columnconfigure(1, weight=1)
        
        # 按钮框架
        form_btn_frame = ttk.Frame(self.right_frame, padding=5)
        form_btn_frame.pack(side=tk.BOTTOM, fill=tk.X)
        
        ttk.Button(form_btn_frame, text="保存", command=self._save_config).pack(side=tk.RIGHT, padx=5)
        
        # 加载全局配置
        self._load_global_config()
    
    def _load_subscriber_list(self):
        """加载订阅者列表"""
        # 清空列表
        self.subscriber_listbox.delete(0, tk.END)
        
        # 获取订阅者ID并排序
        subscriber_ids = self.config_manager.get_subscriber_ids()
        
        # 添加到列表
        for subscriber_id in subscriber_ids:
            self.subscriber_listbox.insert(tk.END, subscriber_id)
    
    def _load_global_config(self):
        """加载全局配置"""
        global_config = self.config_manager.get_global_config()
        
        for key, var in self.global_vars.items():
            if key == "auto_restart":
                var.set(global_config.get(key, False))
            else:
                var.set(str(global_config.get(key, "")))
    
    def _on_subscriber_select(self, event):
        """订阅者选择事件处理"""
        # 获取选中项
        selection = self.subscriber_listbox.curselection()
        if not selection:
            return
            
        # 获取选中的订阅者
        subscriber_id = self.subscriber_listbox.get(selection[0])
        
        # 加载配置
        self._load_subscriber_config(subscriber_id)
    
    def _load_subscriber_config(self, subscriber_id: str):
        """加载订阅者配置"""
        # 获取配置
        config = self.config_manager.get_subscriber_config(subscriber_id)
        if not config:
            messagebox.showerror("错误", f"无法加载订阅者 {subscriber_id} 的配置")
            return
        
        # 设置表单值
        for key, var in self.form_vars.items():
            if key in config:
                if key == "enabled":
                    var.set(config[key])
                else:
                    var.set(str(config[key]))
            else:
                if key == "enabled":
                    var.set(False)
                else:
                    var.set("")
        
        # 更新表单标题
        self.right_frame.configure(text=f"配置详情 - {subscriber_id}")
        
        # 保存当前编辑的订阅者ID
        self.current_subscriber_id = subscriber_id
    
    def _save_config(self):
        """保存配置"""
        # 检查是否有选中的订阅者
        if not hasattr(self, 'current_subscriber_id'):
            messagebox.showerror("错误", "请先选择一个订阅者")
            return
        
        # 收集表单数据
        config_dict = {}
        for key, var in self.form_vars.items():
            if key == "enabled":
                config_dict[key] = "true" if var.get() else "false"
            else:
                config_dict[key] = var.get()
        
        # 更新配置
        if self.config_manager.update_subscriber_config(self.current_subscriber_id, config_dict):
            # 保存到文件
            if self.config_manager.save_config():
                messagebox.showinfo("成功", f"订阅者 {self.current_subscriber_id} 配置已保存")
            else:
                messagebox.showerror("错误", "保存配置文件失败")
        else:
            messagebox.showerror("错误", f"更新订阅者 {self.current_subscriber_id} 配置失败")
    
    def _save_global_config(self):
        """保存全局配置"""
        # 收集表单数据
        config_dict = {}
        for key, var in self.global_vars.items():
            if key == "auto_restart":
                config_dict[key] = "true" if var.get() else "false"
            else:
                config_dict[key] = var.get()
        
        # 更新配置
        if self.config_manager.set_global_config(config_dict):
            # 保存到文件
            if self.config_manager.save_config():
                messagebox.showinfo("成功", "全局配置已保存")
            else:
                messagebox.showerror("错误", "保存配置文件失败")
        else:
            messagebox.showerror("错误", "更新全局配置失败")
    
    def _add_subscriber(self):
        """添加新订阅者"""
        # 创建输入对话框
        dialog = tk.Toplevel(self.parent)
        dialog.title("添加新订阅者")
        dialog.geometry("400x200")
        dialog.resizable(False, False)
        dialog.transient(self.parent)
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
            if subscriber_id in self.subscriber_listbox.get(0, tk.END):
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
                            self._load_subscriber_config(subscriber_id)
                            break
                    
                    # 调用配置变更回调
                    if self.on_config_change:
                        self.on_config_change()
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
        
        # 删除配置
        if self.config_manager.delete_subscriber_config(subscriber_id):
            # 保存到文件
            if self.config_manager.save_config():
                messagebox.showinfo("成功", f"订阅者 {subscriber_id} 已删除")
                # 刷新列表
                self._load_subscriber_list()
                # 清空表单
                for var in self.form_vars.values():
                    if isinstance(var, tk.BooleanVar):
                        var.set(False)
                    else:
                        var.set("")
                # 更新表单标题
                self.right_frame.configure(text="配置详情")
                # 删除当前编辑的订阅者ID
                if hasattr(self, 'current_subscriber_id'):
                    delattr(self, 'current_subscriber_id')
                    
                # 调用配置变更回调
                if self.on_config_change:
                    self.on_config_change()
            else:
                messagebox.showerror("错误", "保存配置文件失败")
        else:
            messagebox.showerror("错误", f"删除订阅者 {subscriber_id} 失败")


# 测试代码
if __name__ == "__main__":
    # 创建主窗口
    root = tk.Tk()
    root.title("NTRIP配置管理器")
    root.geometry("800x600")
    
    # 创建配置管理器
    config_manager = ConfigManager()
    
    # 创建GUI
    gui = ConfigManagerGUI(root, config_manager)
    
    # 运行主循环
    root.mainloop()
