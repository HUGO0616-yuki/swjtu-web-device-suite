# RTCM数据捕获与模拟系统使用说明

## 一、系统组成
该系统由两部分组成：
1. RTCM数据捕获脚本 (capture_rtcm_data.py)
2. RTCM模拟发送脚本 (rtcm_simulator.py)

## 二、安装依赖
运行前请确保已安装所需的Python库：
```
pip install paho-mqtt
```

## 三、捕获RTCM数据
当基站正常运行时，运行捕获脚本来保存RTCM数据：

1. 运行脚本：
```
python capture_rtcm_data.py
```

2. 脚本会自动连接到MQTT服务器并订阅基站的RTCM主题
3. 数据将被保存到当前目录下的captured_rtcm文件夹中
4. 按Ctrl+C停止捕获，会显示捕获统计信息

## 四、模拟基站发送RTCM数据
当基站不可用时，使用模拟器脚本发送之前捕获的数据：

1. 基本用法：
```
python rtcm_simulator.py --file 捕获的文件路径
```

2. 完整参数说明：
   - `--file` 或 `-f`：RTCM数据文件路径（必须）
   - `--loop` 或 `-l`：循环发送数据（可选）
   - `--speed` 或 `-s`：发送速度倍率，默认1.0（可选）
   - `--chunk` 或 `-c`：每次发送的数据块大小(字节)，默认1024（可选）
   - `--real-timing` 或 `-r`：使用真实RTCM消息时序发送（可选）

3. 示例：
   - 循环发送，2倍速：
     ```
     python rtcm_simulator.py --file ./captured_rtcm/rtcm_data_20240101_120000.bin --loop --speed 2.0
     ```
   - 以真实RTCM消息时序发送：
     ```
     python rtcm_simulator.py --file ./captured_rtcm/rtcm_data_20240101_120000.bin --real-timing
     ```

4. 运行时控制：
   - 按 'q' 键退出程序
   - 按 Enter 查看当前状态

## 五、注意事项
1. 确保MQTT服务器地址和凭据配置正确
2. 建议捕获至少5-10分钟的数据，以确保包含足够的RTCM消息类型
3. 数据文件可能较大，注意存储空间

## 六、典型使用流程

### 第一步：数据捕获
1. 确保基站正常运行并发送RTCM数据
2. 运行捕获脚本：
   ```
   python capture_rtcm_data.py
   ```
3. 等待5-10分钟捕获足够的数据
4. 按Ctrl+C停止捕获，记下保存的文件路径

### 第二步：模拟发送
1. 当基站不可用或需要进行移动站测试时，运行模拟器：
   ```
   python rtcm_simulator.py --file ./captured_rtcm/rtcm_data_xxxxxxxx_xxxxxx.bin --loop
   ```
2. 观察移动站是否正常接收并处理RTCM数据
3. 根据需要调整发送速度或模式
