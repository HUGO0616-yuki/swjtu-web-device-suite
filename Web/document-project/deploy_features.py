"""
部署脚本：上传修改的文件到服务器并重建Docker容器
"""
import os
import paramiko
import stat

SSH_HOST = '11.tcp.vip.cpolar.cn'
SSH_PORT = 13145
SSH_USER = 'h3c'
SSH_PASS = 'lh123456..'

# 服务器上项目路径
REMOTE_PROJECT = '/home/h3c/document-project'

# 需要上传的文件映射: 本地路径 -> 远程路径
FILES_TO_UPLOAD = [
    # 后端 - document-service
    ('backend/document-service/app/api/v1/versions.py',
     f'{REMOTE_PROJECT}/backend/document-service/app/api/v1/versions.py'),

    # 后端 - shared-service
    ('backend/shared-service/app/api/v1/users.py',
     f'{REMOTE_PROJECT}/backend/shared-service/app/api/v1/users.py'),

    # 前端源文件 (需要重建)
    ('frontend/document-ui/src/views/Documents/Detail.vue',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/views/Documents/Detail.vue'),
    ('frontend/document-ui/src/views/Profile.vue',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/views/Profile.vue'),
    ('frontend/document-ui/src/router/index.ts',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/router/index.ts'),
    ('frontend/document-ui/src/layouts/DocumentLayout.vue',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/layouts/DocumentLayout.vue'),
    ('frontend/document-ui/src/composables/useKeyboardShortcuts.ts',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/composables/useKeyboardShortcuts.ts'),
    ('frontend/document-ui/src/api/document.ts',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/api/document.ts'),
    ('frontend/document-ui/src/api/auth.ts',
     f'{REMOTE_PROJECT}/frontend/document-ui/src/api/auth.ts'),
]


def connect():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER, password=SSH_PASS, timeout=30)
    return ssh


def run_cmd(ssh, cmd, timeout=120):
    print(f'  > {cmd}')
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    code = stdout.channel.recv_exit_status()
    if out.strip():
        print(f'    OUT: {out.strip()[:200]}')
    if err.strip() and code != 0:
        print(f'    ERR: {err.strip()[:200]}')
    return code, out, err


def upload_file(sftp, local_path, remote_path):
    local = os.path.join(os.path.dirname(__file__), local_path.replace('/', os.sep))
    if not os.path.exists(local):
        print(f'  SKIP (not found): {local_path}')
        return False

    # 确保远程目录存在
    remote_dir = os.path.dirname(remote_path)
    try:
        sftp.stat(remote_dir)
    except FileNotFoundError:
        parts = remote_dir.split('/')
        current = ''
        for part in parts:
            current += '/' + part
            try:
                sftp.stat(current)
            except FileNotFoundError:
                sftp.mkdir(current)

    print(f'  Upload: {local_path} -> {remote_path}')
    sftp.put(local, remote_path)
    return True


def main():
    print('=== 连接服务器 ===')
    ssh = connect()
    sftp = ssh.open_sftp()
    print('连接成功\n')

    # 1. 上传文件
    print('=== 上传文件 ===')
    uploaded = 0
    for local_path, remote_path in FILES_TO_UPLOAD:
        if upload_file(sftp, local_path, remote_path):
            uploaded += 1
    print(f'上传完成: {uploaded}/{len(FILES_TO_UPLOAD)} 个文件\n')

    # 2. 重建前端 (在服务器上用node构建)
    print('=== 重建前端 ===')
    run_cmd(ssh, f'cd {REMOTE_PROJECT}/frontend/document-ui && npm run build', timeout=300)

    # 3. 重建Docker容器
    print('\n=== 重建Docker容器 ===')
    run_cmd(ssh, f'cd {REMOTE_PROJECT} && docker compose build document-ui document-service document-shared-service', timeout=600)

    print('\n=== 重启容器 ===')
    run_cmd(ssh, f'cd {REMOTE_PROJECT} && docker compose up -d document-ui document-service document-shared-service', timeout=120)

    print('\n=== 等待启动 ===')
    import time
    time.sleep(10)

    print('\n=== 检查状态 ===')
    run_cmd(ssh, 'docker ps --format "table {{.Names}}\t{{.Status}}"')

    sftp.close()
    ssh.close()
    print('\n部署完成!')


if __name__ == '__main__':
    main()
