#!/bin/bash
# ============================================
# 硬盘初始化和挂载配置脚本
# 4个10.9T硬盘配置为 /disk1-4
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

echo "=============================================="
echo "   硬盘初始化和挂载配置"
echo "   4个10.9T硬盘 -> /disk1-4"
echo "=============================================="
echo ""

# 检查是否为 root
if [ "$EUID" -ne 0 ]; then
    echo "请使用 sudo 运行此脚本"
    echo "命令: sudo bash $0"
    exit 1
fi

# 1. 创建挂载点目录
log_info "创建挂载点目录..."
for i in 1 2 3 4; do
    dir="/disk$i"
    if [ ! -d "$dir" ]; then
        mkdir -p "$dir"
        log_info "✓ 创建 $dir"
    else
        log_info "✓ $dir 已存在"
    fi
done

# 创建备份目录
mkdir -p /data/backups
log_info "✓ 创建 /data/backups"

# 2. 格式化硬盘（如果没有文件系统）
echo ""
log_info "检查硬盘文件系统..."
DISKS=("sda" "sdb" "sdc" "sdd")
for i in "${!DISKS[@]}"; do
    disk="${DISKS[$i]}"
    dev="/dev/$disk"

    echo "--- $disk ---"
    if blkid "$dev" &>/dev/null; then
        log_info "  $disk 已有文件系统"
        blkid "$dev"
    else
        log_warn "  $disk 无文件系统，需要格式化"
        echo "  警告：这将清除 $disk 上的所有数据！"
        read -p "  是否格式化 $disk? (y/N): " confirm
        if [ "$confirm" = "y" ] || [ "$confirm" = "Y" ]; then
            log_info "  正在格式化 $disk..."
            mkfs.ext4 -F "$dev"
            log_info "  ✓ $disk 格式化完成"
        else
            log_warn "  跳过 $disk"
        fi
    fi
done

# 3. 配置 /etc/fstab
echo ""
log_info "配置 /etc/fstab..."

# 备份 fstab
cp /etc/fstab /etc/fstab.backup.$(date +%Y%m%d_%H%M%S)

for i in 1 2 3 4; do
    disk_char=$(echo $i | tr '1-4' 'a-d')
    disk="/dev/sd$disk_char"
    mount_point="/disk$i"

    # 获取 UUID
    UUID=$(blkid -s UUID -o value "$disk" 2>/dev/null || echo "")

    if [ -z "$UUID" ]; then
        log_warn "  无法获取 $disk 的 UUID，跳过"
        continue
    fi

    # 检查是否已存在
    if grep -q "$mount_point" /etc/fstab; then
        log_info "  $mount_point 已在 fstab 中"
    else
        echo "UUID=$UUID   $mount_point   ext4   defaults,nofail   0   2" >> /etc/fstab
        log_info "  ✓ 添加 $mount_point (UUID: ${UUID:0:8}...)"
    fi
done

# 4. 挂载硬盘
echo ""
log_info "挂载硬盘..."
for i in 1 2 3 4; do
    mount_point="/disk$i"

    if mount | grep -q "$mount_point"; then
        log_info "  ✓ $mount_point 已挂载"
    else
        if mount "$mount_point" 2>/dev/null; then
            log_info "  ✓ 挂载 $mount_point 成功"
        else
            log_warn "  ✗ $mount_point 挂载失败"
        fi
    fi
done

# 5. 设置权限
echo ""
log_info "设置目录权限..."
for i in 1 2 3 4; do
    # 获取当前用户
    CURRENT_USER=${SUDO_USER:-$(whoami)}
    chown "$CURRENT_USER:$CURRENT_USER" "/disk$i"
    chmod 755 "/disk$i"
    log_info "  ✓ /disk$i 权限: $CURRENT_USER:$CURRENT_USER 755"
done

chown "$CURRENT_USER:$CURRENT_USER" /data/backups
chmod 755 /data/backups

# 6. 验证配置
echo ""
log_info "验证挂载状态..."
df -h | grep -E "Filesystem|/disk"

echo ""
log_info "====================================="
log_info "配置完成！"
log_info "====================================="
echo ""
echo "硬盘挂载信息:"
df -h | grep "/disk"

echo ""
echo "开机自动挂载已配置: /etc/fstab"

echo ""
echo "下一步："
echo "1. 验证数据库中的硬盘配置"
echo "2. 创建新项目并分配硬盘"
echo "3. 上传文档测试"
