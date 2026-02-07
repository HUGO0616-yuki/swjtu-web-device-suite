# Rover1-TCP数据服务开发列表 (详细版)

本文档根据系统设计图和需求，详细描述了`Rover1`移动站增加TCP数据分发功能的开发任务、实现思路和集成点。

## 核心需求
1.  **数据旁路**：在定位数据存入CSV文件之前，创建一条数据流旁路。
2.  **TCP服务**：通过TCP协议，将处理后的高频（20Hz）定位数据实时发送到指定的网络交换机。
3.  **高精度平滑**：集成`mm-smoothing.py`模块，对定位数据进行平滑处理。
4.  **精度阈值判断**：设置精度阈值（平面3mm，高程5mm），根据阈值选择性输出平滑数据或原始数据，同时保证数据流的连续性。

---

## Phase 1: 核心TCP服务模块开发

**目标**：建立一个独立、稳定、高效的TCP数据发送服务模块 (`TCP-service.py`)。

-   [ ] **1.1. 创建`TCP-service.py`模块**
    -   **描述**：此模块将包含一个`TCPServer`类，负责所有网络相关的操作。
    -   [ ] **1.1.1. `TCPServer`类**
        -   **实现**：使用Python内置的`socketserver`库，继承`socketserver.ThreadingTCPServer`以自动为每个客户端连接创建新线程。
        -   **伪代码**：
            ```python
            # TCP-service.py
            import socketserver
            import threading
            import queue

            class ThreadedTCPRequestHandler(socketserver.BaseRequestHandler):
                def handle(self):
                    # 当一个客户端连接时，此方法被调用
                    self.server.add_client(self.request)
                    try:
                        while self.server.running:
                            # 保持连接，等待心跳或指令
                            pass 
                    finally:
                        self.server.remove_client(self.request)

            class TCPServer(socketserver.ThreadingTCPServer):
                def __init__(self, server_address, logger):
                    super().__init__(server_address, ThreadedTCPRequestHandler)
                    self.clients = set()
                    self.data_queue = queue.Queue(maxsize=100) # 缓冲区大小，例如100条
                    self.logger = logger
                    self.running = False
                    # ...
            ```
    -   [ ] **1.1.2. 连接管理**
        -   **描述**：服务器需要维护一个当前所有已连接客户端的列表，以便广播数据。
        -   **实现**：在`TCPServer`类中创建一个线程安全的`set`来存储客户端`socket`对象。实现`add_client`和`remove_client`方法。
        -   **伪代码**：
            ```python
            # 在 TCPServer 类中
            def add_client(self, client_socket):
                with self.lock:
                    self.clients.add(client_socket)
                self.logger.info(f"客户端 {client_socket.getpeername()} 已连接")

            def remove_client(self, client_socket):
                with self.lock:
                    self.clients.discard(client_socket)
                self.logger.info(f"客户端 {client_socket.getpeername()} 已断开")
            ```
    -   [ ] **1.1.3. 心跳监控 (可选，建议实现)**
        -   **描述**：为了清理意外断开的连接，服务器可以定期发送心跳包。
        -   **实现**：在`TCPServer`中创建一个额外的线程，每隔几秒钟向所有客户端发送一个小的“ping”消息。在发送数据时，如果遇到`BrokenPipeError`，则认为客户端已断开并将其移除。

-   [ ] **1.2. 数据处理与发送**
    -   [ ] **1.2.1. 数据队列/缓冲区**
        -   **描述**：`Rover.py`中的主线程将数据放入此队列，TCP发送线程从此队列取出数据。这是解耦和缓冲的关键。
        -   **实现**：在`TCPServer`的`__init__`中使用`queue.Queue(maxsize=100)`。`maxsize`可以防止在网络阻塞时内存无限增长。
    -   [ ] **1.2.2. 数据序列化**
        -   **描述**：将Python字典形式的`position_data`转换为字节流进行网络传输。JSON是理想的选择。
        -   **实现**：使用`json.dumps(data).encode('utf-8')`。为保证消息的完整性，可以在每条消息后附加一个换行符`\n`作为分隔符。
    -   [ ] **1.2.3. TCP发送线程**
        -   **描述**：这是`TCPServer`的核心工作线程，负责将数据广播给所有客户端。
        -   **实现**：在`TCPServer`中创建一个`threading.Thread`，其`run`方法是一个循环，不断从`self.data_queue`中获取数据并发送。
        -   **伪代码**：
            ```python
            # 在 TCPServer 类中
            def _sender_thread(self):
                while self.running:
                    try:
                        # block=True, timeout=1，这样在没有数据时不会死循环
                        data_batch = [self.data_queue.get(block=True, timeout=1)]
                        # 尝试批量获取更多数据
                        while not self.data_queue.empty():
                            data_batch.append(self.data_queue.get_nowait())
                        
                        if not data_batch:
                            continue
                        
                        serialized_data = json.dumps(data_batch).encode('utf-8') + b'\n'
                        
                        with self.lock:
                            # 遍历客户端并发送
                            for client in list(self.clients):
                                try:
                                    client.sendall(serialized_data)
                                except BrokenPipeError:
                                    self.remove_client(client) # 客户端已断开
                    except queue.Empty:
                        continue # 队列为空，继续等待

            def start(self):
                self.running = True
                self.thread = threading.Thread(target=self._sender_thread, daemon=True)
                self.thread.start()
                self.serve_forever()
            ```
    -   [ ] **1.2.4. 批量发送**
        -   **描述**：为了减少网络小包的数量和系统调用开销，将短时间内（如100ms）的多条数据打包成一个JSON数组一次性发送。
        -   **实现**：已在`_sender_thread`的伪代码中体现。通过循环`self.data_queue.get_nowait()`来实现。

-   [ ] **1.3. 配置管理**
    -   **描述**：将TCP服务的相关参数放入配置文件，方便修改。
    -   **实现**：在`Config_AutoManage.py`中添加一个字典：
        ```python
        TCP_SERVER_CONFIG = {
            "enabled": True,
            "host": "0.0.0.0",  # 监听所有网络接口
            "port": 9999
        }
        ```

---

## Phase 2: 数据流集成与平滑处理

**目标**：在`Rover.py`中无缝集成平滑处理和TCP服务。

-   [ ] **2.1. 集成`mm-smoothing.py`**
    -   **描述**：将平滑模块作为一个数据处理器引入。
    -   [ ] **2.1.1. 在`Rover.py`中导入并初始化**
        -   **位置**：`Rover.py`文件顶部和`RoverStation`类的`__init__`方法中。
        -   **代码**：
            ```python
            from mm-smoothing import MillimeterPrecisionSmoother # 假设的文件名和类名
            
            class RoverStation:
                def __init__(self):
                    # ...
                    self.smoother = MillimeterPrecisionSmoother()
                    # ...
            ```
    -   [ ] **2.1.2. 实现滑动窗口**
        -   **描述**：平滑算法需要历史数据。使用`deque`可以高效地维护一个固定大小的数据窗口。
        -   **实现**：在`__init__`中初始化一个`deque`。
        -   **代码**：
            ```python
            from collections import deque
            
            class RoverStation:
                def __init__(self):
                    # ...
                    self.smoothing_window = deque(maxlen=60) # 存储最近3秒的数据 (20Hz * 3s)
                    # ...
            ```

-   [ ] **2.2. 修改`Rover.py`数据处理逻辑**
    -   **描述**：这是集成的核心，修改`_data_processor`线程的逻辑。
    -   [ ] **2.2.1. 定位数据接出点**
        -   **位置**：在`_data_processor`方法中，当`position_data`被成功解析和创建后，但在`self._save_to_csv(position_data)`被调用之前。
    -   [ ] **2.2.2. & 2.2.3. 调用平滑处理与实现阈值判断**
        -   **描述**：实现“决策替换”逻辑，确保数据流连续性。
        -   **伪代码**：
            ```python
            # 在 _data_processor 循环中
            # ... position_data 已生成 ...

            self.smoothing_window.append(position_data)
            
            final_data_to_output = position_data # 默认输出原始数据
            
            if len(self.smoothing_window) == self.smoothing_window.maxlen:
                # 只有当窗口填满时才开始平滑
                smoothed_result = self.smoother.process(list(self.smoothing_window))
                
                # 假设 smoothed_result 包含精度信息
                plane_accuracy = smoothed_result.get('plane_accuracy_mm')
                height_accuracy = smoothed_result.get('height_accuracy_mm')

                if plane_accuracy is not None and height_accuracy is not None:
                    if plane_accuracy <= 3.0 and height_accuracy <= 5.0:
                        # 精度达标，替换为平滑结果
                        # 注意：要保留原始时间戳！
                        final_data_to_output = {
                            **position_data, # 继承原始数据的所有字段
                            'latitude': smoothed_result['latitude'],
                            'longitude': smoothed_result['longitude'],
                            'altitude': smoothed_result['altitude'],
                            'is_smoothed': True # 添加一个标志位
                        }
                        self.logger.debug("数据已平滑处理")
            
            # ... 接下来将 final_data_to_output 用于存储和发送
            ```
    -   [ ] **2.2.4. 将最终数据分发**
        -   **实现**：将上一步得到的`final_data_to_output`同时发送给CSV和TCP服务。
        -   **代码**：
            ```python
            # 紧接着上面的伪代码
            
            # 1. 发送到TCP服务队列
            if self.tcp_server and self.tcp_server.running:
                self.tcp_server.data_queue.put(final_data_to_output)

            # 2. 保存到CSV文件
            self._save_to_csv(final_data_to_output)
            ```

-   [ ] **2.3. 在`Rover.py`中集成TCP服务**
    -   [ ] **2.3.1. 实例化并启动TCP服务**
        -   **位置**：`__init__`方法的末尾。
        -   **代码**：
            ```python
            from TCP-service import TCPServer
            from Config_AutoManage import TCP_SERVER_CONFIG

            class RoverStation:
                def __init__(self):
                    # ...
                    if TCP_SERVER_CONFIG['enabled']:
                        addr = (TCP_SERVER_CONFIG['host'], TCP_SERVER_CONFIG['port'])
                        self.tcp_server = TCPServer(addr, self.logger)
                        self.server_thread = threading.Thread(target=self.tcp_server.start, daemon=True)
                        self.server_thread.start()
                        self.logger.info(f"TCP服务已在 {addr} 启动")
                    # ...
            ```
    -   [ ] **2.3.2. 优雅关闭**
        -   **位置**：`cleanup`方法中。
        -   **代码**：
            ```python
            def cleanup(self):
                # ...
                if hasattr(self, 'tcp_server') and self.tcp_server:
                    self.tcp_server.shutdown()
                    self.tcp_server.server_close()
                    self.logger.info("TCP服务已关闭")
                # ...
            ```

---

## Phase 3 & 4: 优化、可靠性与测试

-   [ ] **3.1. 性能优化**
    -   **描述**：上述设计中，`_sender_thread`和`ThreadingTCPServer`已将网络IO与主流程分离，是良好的异步实践。平滑计算应足够快，若发现其成为瓶颈，再考虑将其移入单独线程。
-   [ ] **3.2. 可靠性与监控**
    -   **描述**：将TCP服务的状态暴露给Web界面。
    -   **实现**：在`TCPServer`中添加`get_status()`方法，返回客户端数量和队列大小。在`RoverStation`的`_get_status_data`中调用此方法并合并结果。
-   [ ] **4.1. 单元测试**
    -   **描述**：创建一个`test_tcp_client.py`，使用`socket`库连接到`TCPServer`，接收并打印数据，验证数据格式和连续性。
-   [ ] **4.2. 集成测试**
    -   **描述**：运行完整的`Rover.py`程序，同时运行`test_tcp_client.py`。
    -   **验证点**：
        1.  客户端能否稳定接收20Hz的数据流。
        2.  CSV文件中的数据与TCP客户端接收到的数据是否一致。
        3.  在模拟高精度和低精度场景下，数据是否被正确地“决策替换”。
        4.  长时间运行后，内存和CPU占用是否稳定。
