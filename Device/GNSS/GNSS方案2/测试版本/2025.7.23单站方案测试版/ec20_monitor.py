#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EC20模块状态监视工具
用于监控EC20模块状态、信号强度和网络连接
"""
import time
import logging
import curses
import threading
import argparse
from ec20_setup import EC20Setup

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    filename='ec20_monitor.log',
                    filemode='a')
logger = logging.getLogger("EC20Monitor")

class EC20Monitor:
    def __init__(self, port=None, interval=5):
        """
        初始化EC20监视器
        
        Args:
            port: EC20设备串口，如果为None则自动查找
            interval: 刷新间隔(秒)
        """
        self.ec20 = EC20Setup(port=port)
        self.interval = interval
        self.running = False
        self.stats = {
            "csq": 0,
            "csq_bars": 0,
            "network_type": "未知",
            "operator": "未知",
            "ip_address": "未获取",
            "connection_time": 0,
            "status": "未连接",
            "last_update": 0
        }
        self.lock = threading.Lock()
    
    def connect(self):
        """连接到EC20模块"""
        if self.ec20.connect():
            with self.lock:
                self.stats["status"] = "已连接"
            self.update_all_stats()
            return True
        else:
            with self.lock:
                self.stats["status"] = "连接失败"
            return False
            
    def update_all_stats(self):
        """更新所有状态信息"""
        self.update_signal()
        self.update_network_type()
        self.update_operator()
        self.update_ip()
        with self.lock:
            self.stats["last_update"] = time.time()
            
    def update_signal(self):
        """更新信号强度"""
        if not self.ec20.connected:
            return
            
        success, resp = self.ec20.send_at("AT+CSQ")
        if success and "+CSQ:" in resp:
            try:
                csq_parts = resp.split("+CSQ: ")[1].split(",")
                csq_value = int(csq_parts[0].strip())
                
                # 计算信号格数(0-5格)
                if csq_value == 99:
                    bars = 0
                elif csq_value < 7:
                    bars = 1
                elif csq_value < 14:
                    bars = 2
                elif csq_value < 20:
                    bars = 3
                elif csq_value < 25:
                    bars = 4
                else:
                    bars = 5
                
                with self.lock:
                    self.stats["csq"] = csq_value
                    self.stats["csq_bars"] = bars
            except:
                logger.error(f"解析信号强度失败: {resp}")
    
    def update_network_type(self):
        """更新网络类型"""
        if not self.ec20.connected:
            return
            
        network_types = {
            "0": "无服务",
            "1": "GSM",
            "2": "GPRS",
            "3": "EDGE",
            "4": "WCDMA",
            "5": "HSDPA",
            "6": "HSUPA",
            "7": "HSPA+",
            "8": "LTE",
            "9": "TDS-CDMA",
            "10": "TDS-HSDPA",
            "11": "TDS-HSUPA",
            "12": "TDS-HSPA+",
            "13": "CDMA1X",
            "14": "EVDO",
            "15": "Hybrid"
        }
        
        success, resp = self.ec20.send_at("AT+QNWINFO")
        if success and "+QNWINFO:" in resp:
            try:
                parts = resp.split("+QNWINFO: ")[1].split(",")
                if len(parts) >= 1:
                    raw_type = parts[0].strip('"')
                    with self.lock:
                        self.stats["network_type"] = raw_type
            except:
                logger.error(f"解析网络类型失败: {resp}")
                
        # 尝试使用AT+QCSQ获取更详细的网络信息
        success, resp = self.ec20.send_at("AT+QCSQ")
        if success and "+QCSQ:" in resp:
            try:
                parts = resp.split("+QCSQ: ")[1].split(",")
                if len(parts) >= 1:
                    net_type = parts[0].strip('"')
                    signal_info = ",".join(parts[1:])
                    with self.lock:
                        self.stats["network_type"] = f"{net_type} ({signal_info})"
            except:
                pass
    
    def update_operator(self):
        """更新运营商信息"""
        if not self.ec20.connected:
            return
            
        success, resp = self.ec20.send_at("AT+COPS?")
        if success and "+COPS:" in resp:
            try:
                parts = resp.split("+COPS: ")[1].split(",")
                if len(parts) >= 3:
                    operator = parts[2].strip('"')
                    with self.lock:
                        self.stats["operator"] = operator
            except:
                logger.error(f"解析运营商信息失败: {resp}")
    
    def update_ip(self):
        """更新IP地址"""
        if not self.ec20.connected:
            return
            
        success, resp = self.ec20.send_at("AT+CGPADDR=1")
        if success and "+CGPADDR:" in resp:
            try:
                ip = resp.split("+CGPADDR: 1,")[1].split("\r\n")[0].strip('"')
                if ip:
                    with self.lock:
                        self.stats["ip_address"] = ip
                        if self.stats["connection_time"] == 0:
                            self.stats["connection_time"] = time.time()
            except:
                logger.error(f"解析IP地址失败: {resp}")
    
    def check_data_connection(self):
        """检查数据连接是否正常"""
        if not self.ec20.connected:
            return False
            
        success, resp = self.ec20.send_at("AT+CGATT?")
        if success and "+CGATT: 1" in resp:
            return True
        else:
            return False
    
    def ping_test(self, host="8.8.8.8"):
        """
        执行ping测试
        
        Args:
            host: 要ping的主机
            
        Returns:
            (bool, str): 成功标志和延迟字符串
        """
        if not self.ec20.connected:
            return False, "未连接"
            
        success, resp = self.ec20.send_at(f'AT+QPING=1,"{host}"')
        if not success:
            return False, "ping失败"
            
        # 等待ping响应
        time.sleep(3)
        
        # 读取ping结果
        success, resp = self.ec20.send_at("", check_response=False)
        if "+QPING:" in resp:
            if "+QPING: 0" in resp:
                # 提取时间
                try:
                    parts = resp.split(",")
                    if len(parts) >= 4:
                        delay = parts[3].strip()
                        return True, f"{delay}ms"
                except:
                    pass
                return True, "成功"
            else:
                return False, "无响应"
        else:
            return False, "未知"
        
    def get_connection_uptime(self):
        """
        获取连接持续时间
        
        Returns:
            str: 格式化的持续时间
        """
        with self.lock:
            conn_time = self.stats["connection_time"]
            
        if conn_time == 0:
            return "未连接"
            
        uptime = time.time() - conn_time
        if uptime < 60:
            return f"{int(uptime)}秒"
        elif uptime < 3600:
            return f"{int(uptime / 60)}分钟"
        elif uptime < 86400:
            hours = int(uptime / 3600)
            minutes = int((uptime % 3600) / 60)
            return f"{hours}小时{minutes}分钟"
        else:
            days = int(uptime / 86400)
            hours = int((uptime % 86400) / 3600)
            return f"{days}天{hours}小时"
            
    def monitor_thread(self):
        """监视线程"""
        while self.running:
            try:
                # 更新状态
                self.update_all_stats()
            except Exception as e:
                logger.error(f"更新状态出错: {str(e)}")
            
            # 等待刷新间隔
            time.sleep(self.interval)
    
    def start(self):
        """启动监视"""
        self.running = True
        self.monitor_thread = threading.Thread(target=self.monitor_thread)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
    
    def stop(self):
        """停止监视"""
        self.running = False
        if hasattr(self, 'monitor_thread') and self.monitor_thread.is_alive():
            self.monitor_thread.join(2.0)
        if self.ec20.connected:
            self.ec20.close()
            
    def get_stats(self):
        """
        获取当前状态
        
        Returns:
            dict: 状态信息字典
        """
        with self.lock:
            return self.stats.copy()

def draw_ui(stdscr, monitor):
    """
    绘制用户界面
    
    Args:
        stdscr: curses标准屏幕
        monitor: EC20Monitor实例
    """
    # 清屏并设置颜色
    stdscr.clear()
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_GREEN, -1)
    curses.init_pair(2, curses.COLOR_RED, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_BLUE, -1)
    curses.init_pair(5, curses.COLOR_CYAN, -1)
    
    # 颜色定义
    GREEN = curses.color_pair(1)
    RED = curses.color_pair(2)
    YELLOW = curses.color_pair(3)
    BLUE = curses.color_pair(4)
    CYAN = curses.color_pair(5)
    
    # 隐藏光标
    curses.curs_set(0)
    
    # 设置非阻塞模式
    stdscr.nodelay(1)
    
    # 主循环
    last_ping_time = 0
    ping_result = (False, "未测试")
    ping_host = "8.8.8.8"
    
    while True:
        # 检查按键
        try:
            key = stdscr.getch()
            if key == ord('q'):  # 按q退出
                break
            elif key == ord('p'):  # 按p执行ping
                ping_result = monitor.ping_test(ping_host)
                last_ping_time = time.time()
            elif key == ord('r'):  # 按r刷新
                monitor.update_all_stats()
        except:
            pass
        
        # 获取状态信息
        stats = monitor.get_stats()
        uptime = monitor.get_connection_uptime()
        
        # 获取屏幕尺寸
        max_y, max_x = stdscr.getmaxyx()
        
        # 绘制边框
        stdscr.clear()
        stdscr.border()
        
        # 绘制标题
        title = " EC20 模块状态监视器 "
        stdscr.addstr(0, (max_x - len(title)) // 2, title, BLUE)
        
        # 绘制状态信息
        y_pos = 2
        stdscr.addstr(y_pos, 2, "状态:", CYAN)
        if stats["status"] == "已连接":
            stdscr.addstr(y_pos, 15, stats["status"], GREEN)
        else:
            stdscr.addstr(y_pos, 15, stats["status"], RED)
            
        y_pos += 1
        stdscr.addstr(y_pos, 2, "信号强度:", CYAN)
        if stats["csq"] == 99:
            stdscr.addstr(y_pos, 15, "无信号", RED)
        else:
            signal_str = f"{stats['csq']}/31 "
            stdscr.addstr(y_pos, 15, signal_str)
            
            # 绘制信号格
            bars = stats["csq_bars"]
            if bars == 0:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■□□□□", RED)
            elif bars == 1:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■□□□□", RED)
            elif bars == 2:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■■□□□", YELLOW)
            elif bars == 3:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■■■□□", YELLOW)
            elif bars == 4:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■■■■□", GREEN)
            else:
                stdscr.addstr(y_pos, 15 + len(signal_str), "■■■■■", GREEN)
        
        y_pos += 1
        stdscr.addstr(y_pos, 2, "网络类型:", CYAN)
        stdscr.addstr(y_pos, 15, stats["network_type"])
        
        y_pos += 1
        stdscr.addstr(y_pos, 2, "运营商:", CYAN)
        stdscr.addstr(y_pos, 15, stats["operator"])
        
        y_pos += 1
        stdscr.addstr(y_pos, 2, "IP地址:", CYAN)
        if stats["ip_address"] == "未获取":
            stdscr.addstr(y_pos, 15, stats["ip_address"], RED)
        else:
            stdscr.addstr(y_pos, 15, stats["ip_address"], GREEN)
            
        y_pos += 1
        stdscr.addstr(y_pos, 2, "连接时长:", CYAN)
        stdscr.addstr(y_pos, 15, uptime)
        
        y_pos += 1
        stdscr.addstr(y_pos, 2, "Ping测试:", CYAN)
        if ping_result[0]:
            stdscr.addstr(y_pos, 15, ping_result[1], GREEN)
        else:
            stdscr.addstr(y_pos, 15, ping_result[1], RED)
            
        # 更新时间
        last_update = time.strftime("%H:%M:%S", time.localtime(stats["last_update"]))
        stdscr.addstr(y_pos + 1, 2, f"更新时间: {last_update}")
        
        # 显示底部说明
        footer = " [q] 退出 | [p] Ping测试 | [r] 手动刷新 "
        stdscr.addstr(max_y - 1, (max_x - len(footer)) // 2, footer, YELLOW)
        
        # 刷新屏幕
        stdscr.refresh()
        
        # 等待
        time.sleep(0.1)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="EC20模块状态监视器")
    parser.add_argument("--port", help="EC20设备串口路径(可选)")
    parser.add_argument("--interval", type=int, default=5, help="刷新间隔(秒)")
    args = parser.parse_args()
    
    # 创建监视器
    monitor = EC20Monitor(port=args.port, interval=args.interval)
    
    # 连接到EC20模块
    if not monitor.connect():
        print("无法连接到EC20模块")
        return
        
    try:
        # 启动监视
        monitor.start()
        
        # 启动UI
        curses.wrapper(draw_ui, monitor)
    except KeyboardInterrupt:
        pass
    finally:
        # 停止监视
        monitor.stop()

if __name__ == "__main__":
    main() 