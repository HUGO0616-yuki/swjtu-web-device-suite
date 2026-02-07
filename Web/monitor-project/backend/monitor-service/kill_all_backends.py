"""
彻底清理所有后端进程
"""
import psutil
import time
import subprocess

print("=" * 60)
print("  清理所有后端和Monitor Agent进程")
print("=" * 60)

killed_pids = []

# 查找所有python进程
print("\n[STEP 1] 查找所有Python进程...")
for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        if proc.info['name'] == 'python.exe':
            cmdline = proc.info.get('cmdline') or []
            cmdline_str = ' '.join(cmdline) if cmdline else ""

            # 判断是否是后端或Agent进程
            is_backend = any(kw in cmdline_str for kw in ['uvicorn', 'app.main:app'])
            is_agent = any(kw in cmdline_str for kw in ['monitor_agent', 'config_agent'])

            if is_backend or is_agent:
                pid = proc.info['pid']
                print(f"\n  PID {pid}: {cmdline_str[:80]}")
                killed_pids.append(pid)
    except:
        pass

print(f"\n[INFO] 共找到 {len(killed_pids)} 个后端/Agent进程")

# 强制杀死所有进程
print("\n[STEP 2] 强制杀死进程...")
for pid in killed_pids:
    try:
        proc = psutil.Process(pid)
        proc.kill()
        print(f"  [OK] 已杀死 PID {pid}")
    except psutil.NoSuchProcess:
        print(f"  [SKIP] PID {pid} 已不存在")
    except psutil.AccessDenied:
        print(f"  [ERROR] 无权限杀死 PID {pid}")
        # 尝试使用taskkill
        try:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
            print(f"  [OK] 使用taskkill杀死 PID {pid}")
        except:
            print(f"  [FAILED] 无法杀死 PID {pid}")
    except Exception as e:
        print(f"  [ERROR] 杀死 PID {pid} 失败: {e}")

# 等待进程退出
print("\n[STEP 3] 等待进程完全退出...")
time.sleep(3)

# 检查端口
print("\n[STEP 4] 检查端口8000和8001...")
import socket

def check_port(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', port))
    sock.close()
    return result == 0

port_8000_in_use = check_port(8000)
port_8001_in_use = check_port(8001)

print(f"  端口 8000: {'占用' if port_8000_in_use else '空闲'}")
print(f"  端口 8001: {'占用' if port_8001_in_use else '空闲'}")

if port_8000_in_use or port_8001_in_use:
    print("\n[WARN] 端口仍被占用，查找占用进程...")
    for proc in psutil.process_iter(['pid', 'name', 'connections']):
        try:
            connections = proc.info.get('connections') or []
            for conn in connections:
                if hasattr(conn, 'laddr') and conn.laddr.port in [8000, 8001]:
                    print(f"    PID {proc.info['pid']} 占用端口 {conn.laddr.port}")
        except:
            pass

print("\n" + "=" * 60)
if not port_8000_in_use and not port_8001_in_use:
    print("[SUCCESS] 所有后端进程已清理，端口已释放")
else:
    print("[WARNING] 部分端口仍被占用，可能需要手动处理")
print("=" * 60)
