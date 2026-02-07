#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
webShow模块
提供简单的Web界面进行状态监控和配置管理
"""

import os
import json
import time
import logging
import threading
import socket
from typing import Dict, Any, Optional
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.parse
import mimetypes


class DashboardHandler(BaseHTTPRequestHandler):
    """Web界面请求处理器"""
    
    # 静态文件目录
    STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    
    # 状态数据提供函数
    status_provider = None
    
    # 配置更新函数
    config_updater = None
    
    # 命令执行函数
    command_executor = None
    
    # 日志记录器
    logger = None
    
    def log_message(self, format, *args):
        """覆盖日志方法，使用自定义日志记录器"""
        if self.logger:
            self.logger.debug(f"{self.address_string()} - {format % args}")
    
    def do_GET(self):
        """处理GET请求"""
        try:
            # 解析路径
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            # API路由
            if path == "/api/status":
                self._handle_status_api()
            elif path == "/api/config":
                self._handle_config_get()
            elif path.startswith("/api/"):
                self.send_error(404, "API不存在")
            # 静态文件路由
            else:
                self._serve_static_file(path)
                
        except Exception as e:
            if self.logger:
                self.logger.error(f"处理GET请求时出错: {str(e)}")
            self.send_error(500, f"服务器错误: {str(e)}")
    
    def do_POST(self):
        """处理POST请求"""
        try:
            # 解析路径
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            # 读取请求体
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # API路由
            if path == "/api/config":
                self._handle_config_update(post_data)
            elif path == "/api/command":
                self._handle_command(post_data)
            else:
                self.send_error(404, "API不存在")
                
        except Exception as e:
            if self.logger:
                self.logger.error(f"处理POST请求时出错: {str(e)}")
            self.send_error(500, f"服务器错误: {str(e)}")
    
    def _handle_status_api(self):
        """处理状态API请求"""
        if not self.status_provider:
            self.send_error(501, "状态提供器未配置")
            return
        
        try:
            # 获取状态数据
            status_data = self.status_provider()
            
            # 发送JSON响应
            self._send_json_response(status_data)
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"获取状态数据时出错: {str(e)}")
            self.send_error(500, f"获取状态数据时出错: {str(e)}")
    
    def _handle_config_get(self):
        """处理配置获取API请求"""
        if not self.config_updater:
            self.send_error(501, "配置更新器未配置")
            return
        
        try:
            # 获取当前配置
            config_data = self.config_updater(None)
            
            # 发送JSON响应
            self._send_json_response(config_data)
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"获取配置数据时出错: {str(e)}")
            self.send_error(500, f"获取配置数据时出错: {str(e)}")
    
    def _handle_config_update(self, post_data):
        """处理配置更新API请求"""
        if not self.config_updater:
            self.send_error(501, "配置更新器未配置")
            return
        
        try:
            # 解析JSON数据
            config_data = json.loads(post_data)
            
            # 更新配置
            result = self.config_updater(config_data)
            
            # 发送JSON响应
            self._send_json_response({"success": True, "message": "配置已更新", "result": result})
            
        except json.JSONDecodeError:
            self.send_error(400, "无效的JSON数据")
        except Exception as e:
            if self.logger:
                self.logger.error(f"更新配置时出错: {str(e)}")
            self.send_error(500, f"更新配置时出错: {str(e)}")
    
    def _handle_command(self, post_data):
        """处理命令执行API请求"""
        if not self.command_executor:
            self.send_error(501, "命令执行器未配置")
            return
        
        try:
            # 解析JSON数据
            command_data = json.loads(post_data)
            
            # 执行命令
            result = self.command_executor(command_data)
            
            # 发送JSON响应
            self._send_json_response({"success": True, "message": "命令已执行", "result": result})
            
        except json.JSONDecodeError:
            self.send_error(400, "无效的JSON数据")
        except Exception as e:
            if self.logger:
                self.logger.error(f"执行命令时出错: {str(e)}")
            self.send_error(500, f"执行命令时出错: {str(e)}")
    
    def _serve_static_file(self, path):
        """提供静态文件"""
        # 默认提供index.html
        if path == "/":
            path = "/index.html"
        
        # 构建文件路径
        file_path = os.path.join(self.STATIC_DIR, path.lstrip("/"))
        
        # 检查文件是否存在
        if not os.path.exists(file_path) or not os.path.isfile(file_path):
            self.send_error(404, "文件未找到")
            return
        
        try:
            # 确定内容类型
            content_type, _ = mimetypes.guess_type(file_path)
            if not content_type:
                content_type = "application/octet-stream"
            
            # 读取文件内容
            with open(file_path, "rb") as f:
                content = f.read()
            
            # 发送响应
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"提供静态文件时出错: {str(e)}")
            self.send_error(500, f"提供静态文件时出错: {str(e)}")
    
    def _send_json_response(self, data):
        """发送JSON响应"""
        # 将数据转换为JSON
        json_data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        
        # 发送响应
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(json_data)))
        self.end_headers()
        self.wfile.write(json_data)


class WebDashboard:
    """Web仪表盘，提供Web界面进行状态监控和配置管理"""
    
    def __init__(self, host="0.0.0.0", port=8080, logger=None):
        """
        初始化Web仪表盘
        
        参数:
            host: 主机地址
            port: 端口号
            logger: 日志记录器
        """
        self.host = host
        self.port = port
        self.logger = logger or logging.getLogger("web_dashboard")
        
        # 设置处理器的日志记录器
        DashboardHandler.logger = self.logger
        
        # 创建静态文件目录
        os.makedirs(DashboardHandler.STATIC_DIR, exist_ok=True)
        
        # 创建默认的index.html
        self._create_default_index_html()
        
        # HTTP服务器
        self.server = None
        self.server_thread = None
        self.running = False
        
        self.logger.info(f"Web仪表盘初始化完成，监听 {host}:{port}")
    
    def _create_default_index_html(self):
        """创建默认的index.html文件"""
        index_path = os.path.join(DashboardHandler.STATIC_DIR, "index.html")
        
        # 如果文件已存在，不覆盖
        if os.path.exists(index_path):
            return
        
        # 创建一个简单的HTML文件
        html_content = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GNSS移动站监控面板</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        .header {
            background-color: #333;
            color: white;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }
        .card {
            background-color: white;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            padding: 20px;
            margin-bottom: 20px;
        }
        .card h2 {
            margin-top: 0;
            border-bottom: 1px solid #eee;
            padding-bottom: 10px;
        }
        .status-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 20px;
        }
        .status-item {
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 5px;
        }
        .status-label {
            font-weight: bold;
            margin-bottom: 5px;
        }
        .status-value {
            font-family: monospace;
        }
        .status-good {
            color: green;
        }
        .status-warning {
            color: orange;
        }
        .status-error {
            color: red;
        }
        .config-form label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
        }
        .config-form input, .config-form select {
            width: 100%;
            padding: 8px;
            margin-bottom: 15px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .config-form button {
            background-color: #4CAF50;
            color: white;
            padding: 10px 15px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
        }
        .config-form button:hover {
            background-color: #45a049;
        }
        .tab {
            overflow: hidden;
            border: 1px solid #ccc;
            background-color: #f1f1f1;
            border-radius: 5px 5px 0 0;
        }
        .tab button {
            background-color: inherit;
            float: left;
            border: none;
            outline: none;
            cursor: pointer;
            padding: 14px 16px;
            transition: 0.3s;
        }
        .tab button:hover {
            background-color: #ddd;
        }
        .tab button.active {
            background-color: #ccc;
        }
        .tabcontent {
            display: none;
            padding: 20px;
            border: 1px solid #ccc;
            border-top: none;
            border-radius: 0 0 5px 5px;
        }
        #statusTab {
            display: block;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>GNSS移动站监控面板</h1>
        </div>
        
        <div class="tab">
            <button class="tablinks active" onclick="openTab(event, 'statusTab')">状态监控</button>
            <button class="tablinks" onclick="openTab(event, 'configTab')">配置管理</button>
            <button class="tablinks" onclick="openTab(event, 'commandTab')">命令控制</button>
        </div>
        
        <div id="statusTab" class="tabcontent">
            <div class="card">
                <h2>系统状态</h2>
                <div id="systemStatus" class="status-grid"></div>
            </div>
            
            <div class="card">
                <h2>卫星状态</h2>
                <div id="satelliteStatus" class="status-grid"></div>
            </div>
            
            <div class="card">
                <h2>网络状态</h2>
                <div id="networkStatus" class="status-grid"></div>
            </div>
            
            <div class="card">
                <h2>缓冲区状态</h2>
                <div id="bufferStatus" class="status-grid"></div>
            </div>
        </div>
        
        <div id="configTab" class="tabcontent">
            <div class="card">
                <h2>系统配置</h2>
                <form id="configForm" class="config-form">
                    <label for="dataRetentionDays">数据保留天数</label>
                    <input type="number" id="dataRetentionDays" name="dataRetentionDays" min="1" max="365">
                    
                    <label for="csvSplitInterval">CSV文件分割间隔（秒）</label>
                    <input type="number" id="csvSplitInterval" name="csvSplitInterval" min="60" max="86400">
                    
                    <label for="autoCompress">自动压缩旧文件</label>
                    <select id="autoCompress" name="autoCompress">
                        <option value="true">启用</option>
                        <option value="false">禁用</option>
                    </select>
                    
                    <button type="submit">保存配置</button>
                </form>
            </div>
        </div>
        
        <div id="commandTab" class="tabcontent">
            <div class="card">
                <h2>系统命令</h2>
                <div class="config-form">
                    <button onclick="executeCommand('restart')">重启服务</button>
                    <button onclick="executeCommand('reset_rtk')">重置RTK</button>
                    <button onclick="executeCommand('clear_buffer')">清空缓冲区</button>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // 打开选项卡
        function openTab(evt, tabName) {
            var i, tabcontent, tablinks;
            tabcontent = document.getElementsByClassName("tabcontent");
            for (i = 0; i < tabcontent.length; i++) {
                tabcontent[i].style.display = "none";
            }
            tablinks = document.getElementsByClassName("tablinks");
            for (i = 0; i < tablinks.length; i++) {
                tablinks[i].className = tablinks[i].className.replace(" active", "");
            }
            document.getElementById(tabName).style.display = "block";
            evt.currentTarget.className += " active";
        }
        
        // 获取状态数据
        function fetchStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    updateStatusDisplay(data);
                })
                .catch(error => {
                    console.error('获取状态数据时出错:', error);
                });
        }
        
        // 更新状态显示
        function updateStatusDisplay(data) {
            // 系统状态
            const systemStatus = document.getElementById('systemStatus');
            systemStatus.innerHTML = '';
            
            if (data.system) {
                for (const [key, value] of Object.entries(data.system)) {
                    systemStatus.appendChild(createStatusItem(key, value));
                }
            }
            
            // 卫星状态
            const satelliteStatus = document.getElementById('satelliteStatus');
            satelliteStatus.innerHTML = '';
            
            if (data.satellite) {
                for (const [key, value] of Object.entries(data.satellite)) {
                    satelliteStatus.appendChild(createStatusItem(key, value));
                }
            }
            
            // 网络状态
            const networkStatus = document.getElementById('networkStatus');
            networkStatus.innerHTML = '';
            
            if (data.network) {
                for (const [key, value] of Object.entries(data.network)) {
                    networkStatus.appendChild(createStatusItem(key, value));
                }
            }
            
            // 缓冲区状态
            const bufferStatus = document.getElementById('bufferStatus');
            bufferStatus.innerHTML = '';
            
            if (data.buffer) {
                for (const [key, value] of Object.entries(data.buffer)) {
                    bufferStatus.appendChild(createStatusItem(key, value));
                }
            }
        }
        
        // 创建状态项
        function createStatusItem(key, value) {
            const item = document.createElement('div');
            item.className = 'status-item';
            
            const label = document.createElement('div');
            label.className = 'status-label';
            label.textContent = formatLabel(key);
            
            const valueElem = document.createElement('div');
            valueElem.className = 'status-value';
            
            if (typeof value === 'boolean') {
                valueElem.textContent = value ? '是' : '否';
                valueElem.className += value ? ' status-good' : ' status-error';
            } else if (typeof value === 'number') {
                valueElem.textContent = value;
            } else if (typeof value === 'object' && value !== null) {
                valueElem.textContent = JSON.stringify(value);
            } else {
                valueElem.textContent = value;
            }
            
            item.appendChild(label);
            item.appendChild(valueElem);
            
            return item;
        }
        
        // 格式化标签
        function formatLabel(key) {
            return key
                .replace(/_/g, ' ')
                .replace(/\b\w/g, l => l.toUpperCase());
        }
        
        // 获取配置数据
        function fetchConfig() {
            fetch('/api/config')
                .then(response => response.json())
                .then(data => {
                    updateConfigForm(data);
                })
                .catch(error => {
                    console.error('获取配置数据时出错:', error);
                });
        }
        
        // 更新配置表单
        function updateConfigForm(data) {
            document.getElementById('dataRetentionDays').value = data.data_retention_days || 30;
            document.getElementById('csvSplitInterval').value = data.csv_split_interval || 3600;
            document.getElementById('autoCompress').value = (data.auto_compress !== undefined ? data.auto_compress : true).toString();
        }
        
        // 提交配置
        document.getElementById('configForm').addEventListener('submit', function(event) {
            event.preventDefault();
            
            const config = {
                data_retention_days: parseInt(document.getElementById('dataRetentionDays').value),
                csv_split_interval: parseInt(document.getElementById('csvSplitInterval').value),
                auto_compress: document.getElementById('autoCompress').value === 'true'
            };
            
            fetch('/api/config', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(config)
            })
            .then(response => response.json())
            .then(data => {
                alert('配置已更新');
            })
            .catch(error => {
                console.error('更新配置时出错:', error);
                alert('更新配置时出错: ' + error.message);
            });
        });
        
        // 执行命令
        function executeCommand(command) {
            fetch('/api/command', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ command: command })
            })
            .then(response => response.json())
            .then(data => {
                alert('命令已执行: ' + data.message);
            })
            .catch(error => {
                console.error('执行命令时出错:', error);
                alert('执行命令时出错: ' + error.message);
            });
        }
        
        // 定期更新状态
        setInterval(fetchStatus, 5000);
        
        // 初始加载
        fetchStatus();
        fetchConfig();
    </script>
</body>
</html>
"""
        
        # 写入文件
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        
        self.logger.info(f"已创建默认的index.html文件: {index_path}")
    
    def set_status_provider(self, provider):
        """设置状态数据提供函数"""
        DashboardHandler.status_provider = provider
    
    def set_config_updater(self, updater):
        """设置配置更新函数"""
        DashboardHandler.config_updater = updater
    
    def set_command_executor(self, executor):
        """设置命令执行函数"""
        DashboardHandler.command_executor = executor
    
    def start(self):
        """启动Web服务器"""
        if self.running:
            return
        
        try:
            # 创建HTTP服务器
            self.server = HTTPServer((self.host, self.port), DashboardHandler)
            
            # 启动服务器线程
            self.running = True
            self.server_thread = threading.Thread(target=self._server_thread, daemon=True)
            self.server_thread.start()
            
            self.logger.info(f"Web服务器已启动，监听 {self.host}:{self.port}")
            
        except Exception as e:
            self.logger.error(f"启动Web服务器时出错: {str(e)}")
            self.running = False
    
    def _server_thread(self):
        """服务器线程"""
        try:
            self.server.serve_forever()
        except Exception as e:
            if self.running:
                self.logger.error(f"Web服务器运行时出错: {str(e)}")
        finally:
            self.running = False
    
    def stop(self):
        """停止Web服务器"""
        if not self.running:
            return
        
        try:
            # 停止HTTP服务器
            self.running = False
            if self.server:
                self.server.shutdown()
                self.server.server_close()
            
            # 等待服务器线程结束
            if self.server_thread and self.server_thread.is_alive():
                self.server_thread.join(timeout=2)
            
            self.logger.info("Web服务器已停止")
            
        except Exception as e:
            self.logger.error(f"停止Web服务器时出错: {str(e)}")
    
    def is_running(self):
        """检查服务器是否正在运行"""
        return self.running