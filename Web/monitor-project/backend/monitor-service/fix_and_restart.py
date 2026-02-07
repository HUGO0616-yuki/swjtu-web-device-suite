"""
完整修复并重启后端服务
"""
import sys
import os
import time
import subprocess
import psutil

print("=" * 70)
print("步骤1: 停止所有后端进程")
print("=" * 70)

# 停止所有uvicorn进程
uvicorn_pids = []
for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        if proc.info['name']:
            name_lower = proc.info['name'].lower()
            cmdline = proc.info.get('cmdline', [])
            cmdline_str = ' '.join(cmdline) if cmdline else ''
            if 'python' in name_lower and 'uvicorn' in cmdline_str:
                print(f"  停止进程 {proc.info['pid']}: {cmdline_str[:60]}")
                proc.kill()
                uvicorn_pids.append(proc.info['pid'])
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass

time.sleep(2)

print(f"\n已停止 {len(uvicorn_pids)} 个uvicorn进程")
print()

print("=" * 70)
print("步骤2: 验证权限模块导入")
print("=" * 70)

sys.path.insert(0, '.')

try:
    from app.api.v1 import category_permissions, category_applications
    print("[OK] category_permissions 导入成功")
    print(f"  - 路由数: {len(category_permissions.router.routes)}")
    print(f"  - 前缀: {category_permissions.router.prefix}")
    print()
    print("[OK] category_applications 导入成功")
    print(f"  - 路由数: {len(category_applications.router.routes)}")
    print(f"  - 前缀: {category_applications.router.prefix}")
    print()
except Exception as e:
    print(f"[ERROR] 模块导入失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("=" * 70)
print("步骤3: 启动后端服务（前台模式）")
print("=" * 70)

# 启动uvicorn（前台模式，不使用reload）
cmd = [sys.executable, '-m', 'uvicorn', 'app.main:app',
       '--host', '0.0.0.0', '--port', '8000',
       '--log-level', 'info']

print(f"启动命令: {' '.join(cmd)}")
print()
print("=" * 70)
print("步骤4: 等待服务启动并测试权限API")
print("=" * 70)

import subprocess
import requests

# 启动后端进程
process = subprocess.Popen(
    cmd,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    bufsize=1,
    universal_newlines=True
)

# 等待启动
print("等待服务启动...")
for i in range(30):  # 等待30秒
    time.sleep(1)
    try:
        # 尝试连接
        response = requests.get("http://localhost:8000/health", timeout=2)
        if response.status_code == 200:
            print(f"[OK] 服务已启动 (耗时 {i+1}秒)")
            break
    except:
        if (i + 1) % 5 == 0:
            print(f"  等待中... ({i+1}/30秒)")
else:
    print("[ERROR] 服务启动超时")
    process.terminate()
    time.sleep(2)
    try:
        process.kill()
    except:
        pass
    sys.exit(1)

print()

# 测试权限API
print("=" * 70)
print("步骤5: 测试权限API")
print("=" * 70)

# 1. 登录
print("\n[测试1/3] 测试登录API...")
login_response = requests.post(
    "http://localhost:8000/api/v1/auth/login",
    json={"username": "admin", "password": "admin123"},
    timeout=5
)

if login_response.status_code == 200:
    token = login_response.json().get('access_token')
    print(f"[OK] 登录成功")
    headers = {'Authorization': f'Bearer {token}'}
else:
    print(f"[FAILED] 登录失败: {login_response.status_code}")
    print(login_response.text)
    sys.exit(1)

# 2. 测试获取我的权限
print("\n[测试2/3] 测试获取我的权限API...")
perm_response = requests.get(
    "http://localhost:8000/api/v1/documents/categories/permissions/my",
    headers=headers,
    timeout=5
)

if perm_response.status_code == 200:
    permissions = perm_response.json()
    print(f"[OK] 获取权限成功")
    print(f"  返回 {len(permissions)} 条权限")
    for perm in permissions[:3]:
        print(f"  - {perm.get('category_name')}: view={perm.get('can_view')}")
elif perm_response.status_code == 404:
    print("[FAILED] 权限API返回404 - 路由未注册")
    print("\n🔍 诊断信息:")
    print("  请检查:")
    print("  1. Backend-后端/app/main.py 是否包含路由注册代码")
    print("  2. Backend-后端/app/api/v1/__init__.py 是否包含路由")
    print("  3. 后端服务是否完全重启（非reload模式）")
else:
    print(f"[FAILED] 获取权限失败: {perm_response.status_code}")
    print(perm_response.text[:200])

# 3. 测试获取可访问分类
print("\n[测试3/3] 测试获取可访问分类API...")
cat_response = requests.get(
    "http://localhost:8000/api/v1/documents/categories/accessible",
    headers=headers,
    timeout=5
)

if cat_response.status_code == 200:
    categories = cat_response.json()
    print(f"[OK] 获取可访问分类成功")
    print(f"  返回 {len(categories)} 个分类")
    for cat in categories[:3]:
        print(f"  - {cat.get('name')} ({cat.get('code')})")
else:
    print(f"[INFO] 可访问分类API: {cat_response.status_code}")

print()
print("=" * 70)
print("后端服务运行中 (PID: {})".format(process.pid))
print("=" * 70)
print()
print("API 文档: http://localhost:8000/docs")
print("健康检查: http://localhost:8000/health")
print()
print("按 Ctrl+C 停止服务")
print()

# 保持服务运行
try:
    process.wait()
except KeyboardInterrupt:
    print("\n[INFO] 收到停止信号，正在关闭服务...")
    process.terminate()
    time.sleep(2)
    try:
        process.kill()
    except:
        pass
    print("[OK] 服务已停止")
