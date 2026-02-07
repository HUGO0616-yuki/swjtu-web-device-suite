"""
清理端口8000上的所有进程
"""
import psutil
import time

def kill_processes_on_port_8000():
    """杀死所有监听端口8000的进程"""
    print("[INFO] 查找监听端口8000的进程...")

    killed_pids = []
    for proc in psutil.process_iter(['pid', 'name', 'connections']):
        try:
            connections = proc.info.get('connections') or []
            for conn in connections:
                if conn.laddr.port == 8000 and conn.status == 'LISTEN':
                    pid = proc.info['pid']
                    print(f"[INFO] 发现进程 {pid} ({proc.info['name']}) 监听端口8000")

                    try:
                        proc.terminate()
                        killed_pids.append(pid)
                        print(f"[SUCCESS] 已终止进程 {pid}")
                    except psutil.AccessDenied:
                        print(f"[ERROR] 无权限终止进程 {pid}")
                    except psutil.NoSuchProcess:
                        print(f"[WARN] 进程 {pid} 已不存在")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    # 等待进程结束
    time.sleep(2)

    # 强制杀死仍在运行的进程
    for proc in psutil.process_iter(['pid', 'name', 'connections']):
        try:
            connections = proc.info.get('connections') or []
            for conn in connections:
                if conn.laddr.port == 8000:
                    pid = proc.info['pid']
                    print(f"[INFO] 强制终止进程 {pid}")
                    proc.kill()
                    killed_pids.append(pid)
        except:
            pass

    if killed_pids:
        print(f"[SUCCESS] 已终止 {len(set(killed_pids))} 个进程")
    else:
        print("[INFO] 没有发现监听端口8000的进程")

    return len(killed_pids) > 0

if __name__ == "__main__":
    print("=" * 50)
    print("  清理端口8000")
    print("=" * 50)

    if kill_processes_on_port_8000():
        print("\n[SUCCESS] 端口8000已清理")
    else:
        print("\n[INFO] 端口8000未被占用")
