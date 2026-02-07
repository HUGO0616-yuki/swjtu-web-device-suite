import sys
import os
import json
import time
from datetime import datetime
import threading
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                            QLabel, QComboBox, QPushButton, QTextEdit, QTabWidget, 
                            QFrame, QSplitter, QGridLayout, QGroupBox)
from PyQt5.QtCore import Qt, QTimer, pyqtSlot, pyqtSignal, QThread
from PyQt5.QtCore import QUrl  # 添加QUrl导入
from PyQt5.QtGui import QFont
from PyQt5.QtWebEngineWidgets import QWebEngineView
import pyqtgraph as pg

# 导入现有的NTRIP订阅系统模块
from ntrip_subscriber import NtripSubscriber
from multi_writer import multi_writer
from config_manager import ConfigManager

class DataUpdateThread(QThread):
    """数据更新线程，避免阻塞GUI"""
    data_updated = pyqtSignal(dict)
    status_updated = pyqtSignal(dict)
    
    def __init__(self, subscriber_id):
        super().__init__()
        self.subscriber_id = subscriber_id
        self.running = True
    
    def run(self):
        while self.running:
            try:
                # 获取订阅者实例
                from ntrip_subscriber import subscribers
                if self.subscriber_id in subscribers:
                    subscriber = subscribers[self.subscriber_id]
                    
                    # 发射数据更新信号
                    if hasattr(subscriber, 'recent_data') and subscriber.recent_data:
                        self.data_updated.emit(subscriber.recent_data[-1])
                    
                    # 发射状态更新信号
                    status = subscriber.get_status()
                    self.status_updated.emit(status)
            except Exception as e:
                print(f"数据更新线程错误: {str(e)}")
            
            time.sleep(0.5)  # 每0.5秒更新一次
    
    def stop(self):
        self.running = False
        self.wait()

class GNSSMonitorApp(QMainWindow):
    """GNSS数据监控系统主窗口"""
    
    def __init__(self):
        super().__init__()
        
        # 初始化窗口
        self.setWindowTitle("GNSS数据监控系统")
        self.setMinimumSize(1000, 700)
        
        # 初始化配置管理器
        self.config_manager = ConfigManager()
        
        # 初始化状态变量
        self.running_subscribers = {}  # 存储正在运行的订阅者
        self.current_subscriber_id = None  # 当前选中的订阅者ID
        self.update_thread = None  # 数据更新线程
        self.chart_data = {
            'times': [],
            'longitude': [],
            'latitude': [],
            'altitude': []
        }
        
        # 创建界面
        self.create_ui()
        
        # 加载订阅者列表
        self.load_subscribers()
        
        # 启动定时器
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_running_time)
        self.timer.start(1000)  # 每秒更新一次
        
        print("GNSS数据监控系统已启动")
    
    def create_ui(self):
        """创建用户界面"""
        # 创建中央部件和布局
        central_widget = QWidget()
        main_layout = QVBoxLayout(central_widget)
        
        # 创建上部分割窗口（数据记录、原始数据交互、地图跟踪）
        top_splitter = QSplitter(Qt.Horizontal)
        
        # 创建数据记录模块
        self.create_data_record_module(top_splitter)
        
        # 创建原始数据交互模块
        self.create_raw_data_module(top_splitter)
        
        # 创建地图跟踪模块
        self.create_map_module(top_splitter)
        
        # 设置分割比例
        top_splitter.setSizes([200, 400, 400])
        
        # 创建图形化模块
        chart_widget = self.create_chart_module()
        
        # 添加到主布局
        main_layout.addWidget(top_splitter, 3)  # 上部分占3/4
        main_layout.addWidget(chart_widget, 1)  # 下部分占1/4
        
        # 创建底部控制栏
        control_bar = self.create_control_bar()
        main_layout.addWidget(control_bar)
        
        # 设置中央部件
        self.setCentralWidget(central_widget)
    
    def create_data_record_module(self, parent):
        """创建数据记录模块"""
        group_box = QGroupBox("数据记录")
        layout = QGridLayout()
        
        # 执行对象
        layout.addWidget(QLabel("执行对象:"), 0, 0)
        self.subscriber_combo = QComboBox()
        self.subscriber_combo.currentIndexChanged.connect(self.on_subscriber_changed)
        layout.addWidget(self.subscriber_combo, 0, 1)
        
        # 运行时间
        layout.addWidget(QLabel("运行时间:"), 1, 0)
        self.runtime_label = QLabel("00:00:00")
        layout.addWidget(self.runtime_label, 1, 1)
        
        # 存储路径
        layout.addWidget(QLabel("存储路径:"), 2, 0)
        self.data_path_label = QLabel("未设置")
        layout.addWidget(self.data_path_label, 2, 1)
        
        # 卫星数量
        layout.addWidget(QLabel("卫星数量:"), 3, 0)
        self.satellite_count_label = QLabel("0")
        layout.addWidget(self.satellite_count_label, 3, 1)
        
        # 定位状态
        layout.addWidget(QLabel("定位状态:"), 4, 0)
        self.position_status_label = QLabel("未连接")
        layout.addWidget(self.position_status_label, 4, 1)
        
        # 添加按钮
        btn_layout = QHBoxLayout()
        self.start_btn = QPushButton("启动")
        self.start_btn.clicked.connect(self.start_subscriber)
        btn_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("停止")
        self.stop_btn.clicked.connect(self.stop_subscriber)
        btn_layout.addWidget(self.stop_btn)
        
        layout.addLayout(btn_layout, 5, 0, 1, 2)
        
        # 设置间距
        layout.setVerticalSpacing(10)
        layout.setContentsMargins(10, 20, 10, 10)
        
        # 设置布局
        group_box.setLayout(layout)
        parent.addWidget(group_box)
    
    def create_raw_data_module(self, parent):
        """创建原始数据交互模块"""
        group_box = QGroupBox("原始数据交互")
        layout = QVBoxLayout()
        
        # 创建文本显示区域
        self.raw_data_text = QTextEdit()
        self.raw_data_text.setReadOnly(True)
        self.raw_data_text.setFont(QFont("Courier New", 10))  # 使用等宽字体
        layout.addWidget(self.raw_data_text)
        
        # 创建按钮区域
        btn_layout = QHBoxLayout()
        self.send_all_btn = QPushButton("全通道发送")
        btn_layout.addWidget(self.send_all_btn)
        
        self.new_line_btn = QPushButton("新建行")
        btn_layout.addWidget(self.new_line_btn)
        
        layout.addLayout(btn_layout)
        
        # 设置布局
        group_box.setLayout(layout)
        parent.addWidget(group_box)
    
    def create_map_module(self, parent):
        """创建地图跟踪模块"""
        group_box = QGroupBox("地图跟踪")
        layout = QVBoxLayout()
        
        # 创建Web视图来显示百度地图
        self.map_view = QWebEngineView()
        
        # 获取当前文件目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        
        # 百度地图HTML文件路径
        map_html_path = os.path.join(current_dir, "map.html")
        
        # 如果地图HTML文件不存在，创建一个
        if not os.path.exists(map_html_path):
            self.create_map_html(map_html_path)
        
        # 加载地图
        self.map_view.load(QUrl.fromLocalFile(map_html_path))
        layout.addWidget(self.map_view)
        
        # 添加位置信息
        pos_layout = QHBoxLayout()
        pos_layout.addWidget(QLabel("当前位置:"))
        self.position_label = QLabel("未定位")
        pos_layout.addWidget(self.position_label)
        layout.addLayout(pos_layout)
        
        # 设置布局
        group_box.setLayout(layout)
        parent.addWidget(group_box)
    
    def create_map_html(self, file_path):
        """创建百度地图HTML文件"""
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>GNSS轨迹地图</title>
            <style>
                html, body, #map {
                    width: 100%;
                    height: 100%;
                    margin: 0;
                    padding: 0;
                }
            </style>
            <script type="text/javascript" src="https://api.map.baidu.com/api?v=3.0&ak=您的百度地图密钥"></script>
        </head>
        <body>
            <div id="map"></div>
            <script>
                // 初始化地图
                var map = new BMap.Map("map");
                var point = new BMap.Point(114.05, 22.55); // 深圳
                map.centerAndZoom(point, 15);
                map.enableScrollWheelZoom();
                map.addControl(new BMap.NavigationControl());
                map.addControl(new BMap.ScaleControl());
                
                // 添加标记
                var marker = new BMap.Marker(point);
                map.addOverlay(marker);
                
                // 添加轨迹
                var polyline = new BMap.Polyline([], {
                    strokeColor: "#1E88E5",
                    strokeWeight: 4,
                    strokeOpacity: 0.8
                });
                map.addOverlay(polyline);
                
                // 更新位置函数
                function updatePosition(lng, lat) {
                    var newPoint = new BMap.Point(lng, lat);
                    marker.setPosition(newPoint);
                    map.panTo(newPoint);
                    
                    // 更新轨迹
                    var points = polyline.getPath();
                    points.push(newPoint);
                    polyline.setPath(points);
                    
                    // 如果轨迹点太多，删除旧的点
                    if (points.length > 100) {
                        polyline.setPath(points.slice(-100));
                    }
                }
                
                // 暴露给PyQt调用的接口
                window.gnssMap = {
                    updatePosition: updatePosition
                };
            </script>
        </body>
        </html>
        """
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html_content)
    
    def create_chart_module(self):
        """创建图形化模块"""
        group_box = QGroupBox("图形化")
        layout = QVBoxLayout()
        
        # 创建图表区域
        chart_widget = pg.PlotWidget()
        chart_widget.setBackground('w')  # 白色背景
        chart_widget.showGrid(x=True, y=True)
        chart_widget.setLabel('left', '值')
        chart_widget.setLabel('bottom', '时间')
        chart_widget.addLegend()
        
        # 创建三条曲线
        self.longitude_curve = chart_widget.plot(pen={'color': (30, 136, 229), 'width': 2}, name='经度')
        self.latitude_curve = chart_widget.plot(pen={'color': (76, 175, 80), 'width': 2}, name='纬度')
        self.altitude_curve = chart_widget.plot(pen={'color': (244, 67, 54), 'width': 2}, name='高度')
        
        layout.addWidget(chart_widget)
        
        # 设置布局
        group_box.setLayout(layout)
        return group_box
    
    def create_control_bar(self):
        """创建底部控制栏"""
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        layout = QHBoxLayout(frame)
        
        # 接收机标签
        self.device_label = QLabel("接收机1")
        layout.addWidget(self.device_label)
        
        # COM端口
        self.com_combo = QComboBox()
        self.com_combo.addItem("COM12")
        layout.addWidget(self.com_combo)
        
        # 波特率
        self.baud_combo = QComboBox()
        self.baud_combo.addItem("115200")
        layout.addWidget(self.baud_combo)
        
        # 断开按钮
        self.connect_btn = QPushButton("断开")
        self.connect_btn.clicked.connect(self.toggle_connection)
        layout.addWidget(self.connect_btn)
        
        # 温度指示器（简化为颜色块）
        temp_layout = QHBoxLayout()
        self.temp_blue = QFrame()
        self.temp_blue.setFixedSize(30, 30)
        self.temp_blue.setStyleSheet("background-color: #2196F3; border-radius: 4px;")
        temp_layout.addWidget(self.temp_blue)
        
        self.temp_orange = QFrame()
        self.temp_orange.setFixedSize(30, 30)
        self.temp_orange.setStyleSheet("background-color: #FF9800; border-radius: 4px;")
        temp_layout.addWidget(self.temp_orange)
        
        self.temp_red = QFrame()
        self.temp_red.setFixedSize(30, 30)
        self.temp_red.setStyleSheet("background-color: #F44336; border-radius: 4px;")
        temp_layout.addWidget(self.temp_red)
        
        layout.addLayout(temp_layout)
        
        # 轨迹颜色按钮
        self.track_color_btn = QPushButton("轨迹颜色")
        layout.addWidget(self.track_color_btn)
        
        # 设备选择
        self.device_combo = QComboBox()
        self.device_combo.addItem("UM982")
        layout.addWidget(self.device_combo)
        
        # 删除按钮
        self.delete_btn = QPushButton("删除")
        layout.addWidget(self.delete_btn)
        
        # 添加弹性空间
        layout.addStretch(1)
        
        return frame
    
    def load_subscribers(self):
        """加载订阅者列表"""
        # 清空下拉框
        self.subscriber_combo.clear()
        
        # 获取所有订阅者ID
        subscriber_ids = self.config_manager.get_subscriber_ids()
        
        # 添加到下拉框
        for subscriber_id in subscriber_ids:
            self.subscriber_combo.addItem(subscriber_id)
            
        # 默认选择第一个
        if subscriber_ids:
            self.current_subscriber_id = subscriber_ids[0]
            self.update_data_path()
    
    def update_data_path(self):
        """更新数据路径显示"""
        if self.current_subscriber_id:
            data_dir = multi_writer.get_data_dir(self.current_subscriber_id)
            if data_dir:
                self.data_path_label.setText(data_dir)
            else:
                self.data_path_label.setText("未设置")
    
    def on_subscriber_changed(self, index):
        """订阅者选择变更处理"""
        if index >= 0:
            self.current_subscriber_id = self.subscriber_combo.currentText()
            self.update_data_path()
            
            # 更新状态显示
            if self.current_subscriber_id in self.running_subscribers:
                self.start_btn.setEnabled(False)
                self.stop_btn.setEnabled(True)
                
                # 启动数据更新
                self.start_data_update()
            else:
                self.start_btn.setEnabled(True)
                self.stop_btn.setEnabled(False)
                self.position_status_label.setText("未连接")
                self.satellite_count_label.setText("0")
    
    def start_subscriber(self):
        """启动订阅者"""
        if not self.current_subscriber_id:
            return
            
        try:
            # 获取配置
            config = self.config_manager.get_subscriber_config(self.current_subscriber_id)
            if not config:
                print(f"找不到订阅者 {self.current_subscriber_id} 的配置")
                return
                
            # 创建并启动订阅者
            from ntrip_subscriber import NtripSubscriber
            subscriber = NtripSubscriber(self.current_subscriber_id, config)
            success = subscriber.start()
            
            if success:
                # 添加到运行列表
                self.running_subscribers[self.current_subscriber_id] = subscriber
                print(f"订阅者 {self.current_subscriber_id} 已启动")
                
                # 更新按钮状态
                self.start_btn.setEnabled(False)
                self.stop_btn.setEnabled(True)
                
                # 启动数据更新
                self.start_data_update()
            else:
                print(f"启动订阅者 {self.current_subscriber_id} 失败")
        except Exception as e:
            print(f"启动订阅者出错: {str(e)}")
    
    def stop_subscriber(self):
        """停止订阅者"""
        if not self.current_subscriber_id or self.current_subscriber_id not in self.running_subscribers:
            return
            
        try:
            # 停止订阅者
            subscriber = self.running_subscribers[self.current_subscriber_id]
            subscriber.stop()
            
            # 从运行列表中移除
            del self.running_subscribers[self.current_subscriber_id]
            
            # 更新按钮状态
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            
            # 停止数据更新
            self.stop_data_update()
            
            print(f"订阅者 {self.current_subscriber_id} 已停止")
        except Exception as e:
            print(f"停止订阅者出错: {str(e)}")
    
    def start_data_update(self):
        """启动数据更新"""
        # 停止已有的更新线程
        self.stop_data_update()
        
        # 创建新的更新线程
        self.update_thread = DataUpdateThread(self.current_subscriber_id)
        self.update_thread.data_updated.connect(self.update_data_display)
        self.update_thread.status_updated.connect(self.update_status_display)
        self.update_thread.start()
    
    def stop_data_update(self):
        """停止数据更新"""
        if self.update_thread and self.update_thread.isRunning():
            self.update_thread.stop()
            self.update_thread = None
    
    @pyqtSlot(dict)
    def update_data_display(self, data):
        """更新数据显示"""
        try:
            # 更新原始数据显示
            self.raw_data_text.append(json.dumps(data, ensure_ascii=False))
            
            # 保持文本框滚动到底部
            self.raw_data_text.moveCursor(self.raw_data_text.textCursor().End)
            
            # 限制文本框显示的行数
            max_lines = 100
            text = self.raw_data_text.toPlainText()
            lines = text.split("\n")
            if len(lines) > max_lines:
                self.raw_data_text.setPlainText("\n".join(lines[-max_lines:]))
                self.raw_data_text.moveCursor(self.raw_data_text.textCursor().End)
            
            # 更新位置显示
            lat = data.get('latitude', 0)
            lng = data.get('longitude', 0)
            self.position_label.setText(f"{lat:.7f}, {lng:.7f}")
            
            # 更新地图位置
            self.update_map_position(lng, lat)
            
            # 更新图表数据
            self.update_chart_data(data)
            
        except Exception as e:
            print(f"更新数据显示出错: {str(e)}")
    
    @pyqtSlot(dict)
    def update_status_display(self, status):
        """更新状态显示"""
        try:
            # 更新卫星数量
            self.satellite_count_label.setText(str(status.get('data_count', 0)))
            
            # 更新定位状态
            position_status = "未连接"
            if status.get('mqtt_connected', False):
                position_status = "连接"
                if status.get('fix_quality') == 4:
                    position_status = "RTK-FIX"
                elif status.get('fix_quality') == 3:
                    position_status = "RTK-FLOAT"
                elif status.get('fix_quality') == 2:
                    position_status = "DGPS"
                elif status.get('fix_quality') == 1:
                    position_status = "单点定位"
            
            self.position_status_label.setText(position_status)
            
            # 高亮显示RTK-FIX状态
            if position_status == "RTK-FIX":
                self.position_status_label.setStyleSheet("color: green; font-weight: bold;")
            else:
                self.position_status_label.setStyleSheet("")
            
        except Exception as e:
            print(f"更新状态显示出错: {str(e)}")
    
    def update_map_position(self, lng, lat):
        """更新地图位置"""
        try:
            # 使用JavaScript更新地图位置
            script = f"if(window.gnssMap) window.gnssMap.updatePosition({lng}, {lat});"
            self.map_view.page().runJavaScript(script)
        except Exception as e:
            print(f"更新地图位置出错: {str(e)}")
    
    def update_chart_data(self, data):
        """更新图表数据"""
        try:
            # 获取时间、经度、纬度和高度
            timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            lat = data.get('latitude', 0)
            lng = data.get('longitude', 0)
            alt = data.get('altitude', 0)
            
            # 添加新数据点
            self.chart_data['times'].append(len(self.chart_data['times']))
            self.chart_data['latitude'].append(lat)
            self.chart_data['longitude'].append(lng)
            self.chart_data['altitude'].append(alt)
            
            # 限制数据点数量
            max_points = 100
            if len(self.chart_data['times']) > max_points:
                self.chart_data['times'] = self.chart_data['times'][-max_points:]
                self.chart_data['latitude'] = self.chart_data['latitude'][-max_points:]
                self.chart_data['longitude'] = self.chart_data['longitude'][-max_points:]
                self.chart_data['altitude'] = self.chart_data['altitude'][-max_points:]
            
            # 更新曲线
            self.longitude_curve.setData(self.chart_data['times'], self.chart_data['longitude'])
            self.latitude_curve.setData(self.chart_data['times'], self.chart_data['latitude'])
            self.altitude_curve.setData(self.chart_data['times'], self.chart_data['altitude'])
            
        except Exception as e:
            print(f"更新图表数据出错: {str(e)}")
    
    def update_running_time(self):
        """更新运行时间"""
        if self.current_subscriber_id in self.running_subscribers:
            # 解析当前运行时间
            parts = self.runtime_label.text().split(':')
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = int(parts[2])
            
            # 增加一秒
            seconds += 1
            if seconds >= 60:
                seconds = 0
                minutes += 1
                if minutes >= 60:
                    minutes = 0
                    hours += 1
            
            # 格式化并更新显示
            self.runtime_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
    
    def toggle_connection(self):
        """切换连接状态"""
        if self.connect_btn.text() == "连接":
            # 连接逻辑
            self.connect_btn.setText("断开")
        else:
            # 断开逻辑
            self.connect_btn.setText("连接")
    
    def closeEvent(self, event):
        """窗口关闭事件处理"""
        # 停止所有订阅者
        for subscriber_id in list(self.running_subscribers.keys()):
            try:
                subscriber = self.running_subscribers[subscriber_id]
                subscriber.stop()
            except:
                pass
        
        # 停止更新线程
        self.stop_data_update()
        
        # 接受关闭事件
        event.accept()

def main():
    # 创建应用程序
    app = QApplication(sys.argv)
    
    # 设置样式
    app.setStyle('Fusion')
    
    # 创建并显示主窗口
    main_window = GNSSMonitorApp()
    main_window.show()
    
    # 运行应用程序
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()