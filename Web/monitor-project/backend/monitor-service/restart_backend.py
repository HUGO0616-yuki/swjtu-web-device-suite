"""
重启后端服务器脚本
"""
import subprocess
import time
import psutil
import sys
import os

def find_uvicorn_processes():
    """查找所有uvicorn进程"""
    uvicorn_pids = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = proc.info['cmdline']
            if cmdline and 'uvicorn' in ' '.join(cmdline):
                uvicorn_pids.append(proc.info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return uvicorn_pids

def stop_backend():
    """停止后端服务器"""
    print("[INFO] 正在停止后端服务器...")

    pids = find_uvicorn_processes()
    if not pids:
        print("[INFO] 没有发现运行中的uvicorn进程")
        return True

    for pid in pids:
        try:
            proc = psutil.Process(pid)
            print(f"[INFO] 终止进程 {pid}...")
            proc.terminate()
        except psutil.NoSuchProcess:
            print(f"[WARN] 进程 {pid} 已不存在")
        except psutil.AccessDenied:
            print(f"[ERROR] 无权限终止进程 {pid}")

    # 等待进程结束
    time.sleep(2)

    # 强制杀死仍在运行的进程
    for pid in find_uvicorn_processes():
        try:
            print(f"[INFO] 强制终止进程 {pid}...")
            psutil.Process(pid).kill()
        except:
            pass

    time.sleep(1)
    print("[SUCCESS] 后端服务器已停止")
    return True

def start_backend():
    """启动后端服务器"""
    print("[INFO] 正在启动后端服务器...")

    # 使用uvicorn启动
    cmd = [
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ]

    print(f"[INFO] 启动命令: {' '.join(cmd)}")

    # 在新窗口启动（Windows）
    if os.name == 'nt':
        subprocess.Popen(
            cmd,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
            cwd=os.getcwd()
        )
    else:
        # Linux/Mac
        subprocess.Popen(
            cmd,
            cwd=os.getcwd()
        )

    print("[SUCCESS] 后端服务器启动命令已执行")
    print("[INFO] 请等待几秒钟后访问 http://localhost:8000/docs")
    return True

def main():
    """主函数"""
    print("=" * 50)
    print("  后端服务器重启工具")
    print("=" * 50)

    if not stop_backend():
        print("[ERROR] 停止后端失败")
        return 1

    time.sleep(2)

    if not start_backend():
        print("[ERROR] 启动后端失败")
        return 1

    print("\n[SUCCESS] 后端服务器重启完成!")
    print("[INFO] 等待服务器初始化...")

    # 等待服务器启动
    for i in range(10):
        time.sleep(1)
        try:
            import requests
            response = requests.get("http://localhost:8000/health", timeout=2)
            if response.status_code == 200:
                print(f"[SUCCESS] 服务器已就绪! (耗时 {i+1}秒)")
                break
        except:
            print(f"[INFO] 等待服务器启动... ({i+1}/10)")
    else:
        print("[WARN] 服务器可能未正常启动，请手动检查")

    return 0

if __name__ == "__main__":
    sys.exit(main())
