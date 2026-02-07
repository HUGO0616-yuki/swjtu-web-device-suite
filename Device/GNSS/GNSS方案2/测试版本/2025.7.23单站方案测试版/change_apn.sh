#!/bin/bash
#
# 修改EC20物联网卡APN设置脚本
# 作用：修改start_ec20_ntrip.sh中的APN设置
# 用法：bash change_apn.sh [APN名称]
#

# 日志输出函数
log() {
    local level=$1
    local message=$2
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] [$level] $message"
}

# 设置项目路径
SCRIPT_DIR=$(dirname "$(readlink -f "$0")")
cd "$SCRIPT_DIR"

# 检查启动脚本是否存在
if [ ! -f "start_ec20_ntrip.sh" ]; then
    log "ERROR" "找不到启动脚本 start_ec20_ntrip.sh"
    exit 1
fi

# 显示当前设置
current_apn=$(grep 'APN=' start_ec20_ntrip.sh | cut -d'"' -f2)
log "INFO" "当前APN设置: $current_apn"

# 显示可用的APN设置选项
echo ""
echo "常用APN设置:"
echo "1. 中国移动物联网卡: CMIOT"
echo "2. 中国联通物联网卡: UNIM2M.NJM2MAPN"
echo "3. 中国电信物联网卡: CTLTE"
echo "4. 自定义APN设置"
echo ""

# 获取用户输入
if [ -z "$1" ]; then
    echo -n "请选择APN类型(1-4，直接回车保持当前设置): "
    read choice

    case $choice in
        1)
            new_apn="CMIOT"
            ;;
        2)
            new_apn="UNIM2M.NJM2MAPN"
            ;;
        3)
            new_apn="CTLTE"
            ;;
        4)
            echo -n "请输入自定义APN: "
            read new_apn
            ;;
        *)
            log "INFO" "保持当前设置不变"
            exit 0
            ;;
    esac
else
    # 从命令行参数获取APN
    new_apn="$1"
fi

# 验证输入
if [ -z "$new_apn" ]; then
    log "ERROR" "APN设置不能为空"
    exit 1
fi

# 修改配置
log "INFO" "正在将APN从 '$current_apn' 修改为 '$new_apn'..."

# 创建备份
cp start_ec20_ntrip.sh start_ec20_ntrip.sh.bak
log "INFO" "已创建备份: start_ec20_ntrip.sh.bak"

# 修改APN设置
sed -i "s/APN=\"$current_apn\"/APN=\"$new_apn\"/" start_ec20_ntrip.sh

# 检查是否修改成功
if grep -q "APN=\"$new_apn\"" start_ec20_ntrip.sh; then
    log "INFO" "APN设置已成功修改为: $new_apn"
    
    # 修改临时脚本中的APN设置
    sed -i "s/apn=\"\$APN\"/apn=\"$new_apn\"/" start_ec20_ntrip.sh
    log "INFO" "临时脚本中的APN设置也已更新"
    
    # 设置执行权限
    chmod +x start_ec20_ntrip.sh
    
    echo ""
    echo "修改完成，您可以使用以下命令启动服务:"
    echo "sudo bash start_ec20_ntrip.sh"
else
    log "ERROR" "APN设置修改失败"
    log "INFO" "正在恢复备份..."
    mv start_ec20_ntrip.sh.bak start_ec20_ntrip.sh
    exit 1
fi

exit 0 