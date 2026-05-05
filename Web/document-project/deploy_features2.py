"""
部署脚本：上传6项新功能的文件并重建
"""
import os, paramiko, time, json

SSH_HOST = '11.tcp.vip.cpolar.cn'
SSH_PORT = 13145
SSH_USER = 'h3c'
SSH_PASS = 'lh123456..'
REMOTE = '/home/h3c/document-project'

FILES = [
    # 后端模型
    ('backend/document-service/app/models/document.py', f'{REMOTE}/backend/document-service/app/models/document.py'),
    ('backend/document-service/app/models/__init__.py', f'{REMOTE}/backend/document-service/app/models/__init__.py'),
    # 后端API
    ('backend/document-service/app/api/v1/__init__.py', f'{REMOTE}/backend/document-service/app/api/v1/__init__.py'),
    ('backend/document-service/app/api/v1/tags.py', f'{REMOTE}/backend/document-service/app/api/v1/tags.py'),
    ('backend/document-service/app/api/v1/feedback.py', f'{REMOTE}/backend/document-service/app/api/v1/feedback.py'),
    ('backend/document-service/app/api/v1/backups.py', f'{REMOTE}/backend/document-service/app/api/v1/backups.py'),
    ('backend/document-service/app/api/v1/documents.py', f'{REMOTE}/backend/document-service/app/api/v1/documents.py'),
    # 后端Schema
    ('backend/document-service/app/schemas/document.py', f'{REMOTE}/backend/document-service/app/schemas/document.py'),
    # 前端
    ('frontend/document-ui/src/api/document.ts', f'{REMOTE}/frontend/document-ui/src/api/document.ts'),
    ('frontend/document-ui/src/api/feedback.ts', f'{REMOTE}/frontend/document-ui/src/api/feedback.ts'),
    ('frontend/document-ui/src/router/index.ts', f'{REMOTE}/frontend/document-ui/src/router/index.ts'),
    ('frontend/document-ui/src/layouts/DocumentLayout.vue', f'{REMOTE}/frontend/document-ui/src/layouts/DocumentLayout.vue'),
    ('frontend/document-ui/src/views/Documents/Detail.vue', f'{REMOTE}/frontend/document-ui/src/views/Documents/Detail.vue'),
    ('frontend/document-ui/src/views/Documents/List.vue', f'{REMOTE}/frontend/document-ui/src/views/Documents/List.vue'),
    ('frontend/document-ui/src/views/Help.vue', f'{REMOTE}/frontend/document-ui/src/views/Help.vue'),
]

def connect():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER, password=SSH_PASS, timeout=30)
    return ssh

def run(ssh, cmd, timeout=600):
    print(f'> {cmd[:100]}')
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode()
    err = stderr.read().decode()
    code = stdout.channel.recv_exit_status()
    if out.strip():
        for line in out.strip().split('\n')[-3:]:
            print(f'  {line[:150]}')
    if code != 0 and err.strip():
        for line in err.strip().split('\n')[-3:]:
            print(f'  ERR: {line[:150]}')
    return code, out, err

def main():
    print('=== 连接服务器 ===')
    ssh = connect()
    sftp = ssh.open_sftp()

    # 1. 上传文件
    print('\n=== 上传文件 ===')
    for local, remote in FILES:
        lp = os.path.join(os.path.dirname(__file__), local.replace('/', os.sep))
        if os.path.exists(lp):
            # 确保目录存在
            rdir = os.path.dirname(remote)
            try:
                sftp.stat(rdir)
            except FileNotFoundError:
                run(ssh, f'mkdir -p {rdir}')
            print(f'  Upload: {local}')
            sftp.put(lp, remote)
        else:
            print(f'  SKIP: {local}')

    # 2. 创建数据库表（新增模型需要建表）
    print('\n=== 创建新数据库表 ===')
    # 使用 MySQL 命令直接建表
    sql = """
    CREATE TABLE IF NOT EXISTS document_tags (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(50) NOT NULL UNIQUE COMMENT '标签名',
        color VARCHAR(7) DEFAULT '#409EFF' COMMENT '标签颜色',
        created_by BIGINT NOT NULL COMMENT '创建人ID',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS document_tag_links (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        document_id BIGINT NOT NULL,
        tag_id BIGINT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
        FOREIGN KEY (tag_id) REFERENCES document_tags(id) ON DELETE CASCADE,
        UNIQUE KEY uq_doc_tag (document_id, tag_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS feedbacks (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id BIGINT NOT NULL COMMENT '提交用户ID',
        username VARCHAR(50) COMMENT '用户名',
        type VARCHAR(20) DEFAULT 'question' COMMENT '类型',
        content TEXT NOT NULL COMMENT '反馈内容',
        contact VARCHAR(100) COMMENT '联系方式',
        status VARCHAR(20) DEFAULT 'pending' COMMENT '状态',
        reply TEXT COMMENT '管理员回复',
        replied_by BIGINT COMMENT '回复人ID',
        replied_at DATETIME COMMENT '回复时间',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS backup_schedules (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL COMMENT '计划名称',
        frequency VARCHAR(20) DEFAULT 'daily' COMMENT '频率',
        backup_disk_id BIGINT NOT NULL,
        project_id BIGINT COMMENT '限定项目',
        is_active TINYINT(1) DEFAULT 1 COMMENT '是否启用',
        last_run_at DATETIME COMMENT '上次执行时间',
        created_by BIGINT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (backup_disk_id) REFERENCES storage_disks(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    ALTER TABLE documents ADD COLUMN IF NOT EXISTS cloud_url VARCHAR(500) NULL COMMENT '云盘链接';
    """

    # 通过 docker exec 在 mysql 容器中执行
    sql_flat = sql.replace('\n', ' ').replace('"', '\\"')
    mysql_cmd = f'docker exec document-mysql mysql -u root -pZLsXAPXFJroHRgi9jS6nMmVbhadYTfDj document_db -e "{sql_flat}"'
    run(ssh, mysql_cmd, timeout=30)

    # 3. 重建Docker镜像
    print('\n=== 重建Docker镜像 ===')
    run(ssh, f'cd {REMOTE} && docker compose build document-service document-ui', timeout=600)

    # 4. 重启
    print('\n=== 重启容器 ===')
    run(ssh, f'cd {REMOTE} && docker compose up -d document-service document-ui', timeout=120)

    print('\n=== 等待启动(20s) ===')
    time.sleep(20)

    print('\n=== 检查状态 ===')
    run(ssh, 'docker ps --format "table {{.Names}}\t{{.Status}}"')

    sftp.close()
    ssh.close()
    print('\n部署完成!')

if __name__ == '__main__':
    main()
