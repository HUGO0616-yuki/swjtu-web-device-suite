# ============================================
# frp 服务端配置脚本 (Windows Server 2016)
# 在云服务器 (123.56.231.35) 上直接运行此脚本
# ============================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "frp 服务端配置 (Windows Server)" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host ""

# 1. 创建目录
Write-Host "[1/7] 创建 frp 目录..." -ForegroundColor Yellow
$frpDir = "C:\frp"
$logDir = "C:\frp\logs"
New-Item -Path $frpDir -ItemType Directory -Force | Out-Null
New-Item -Path $logDir -ItemType Directory -Force | Out-Null
Write-Host "  目录创建完成: $frpDir" -ForegroundColor Green

# 2. 下载 frp
Write-Host "[2/7] 下载 frp v0.53.2..." -ForegroundColor Yellow
$frpUrl = "https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_windows_amd64.zip"
$outputFile = "C:\frp\frp.zip"

try {
    $webClient = New-Object System.Net.WebClient
    $webClient.DownloadFile($frpUrl, $outputFile)
    Write-Host "  下载完成" -ForegroundColor Green
} catch {
    Write-Host "  下载失败: $_" -ForegroundColor Red
    Write-Host "  请手动下载: $frpUrl" -ForegroundColor Yellow
    Read-Host "按回车键退出"
    exit 1
}

# 3. 解压
Write-Host "[3/7] 解压文件..." -ForegroundColor Yellow
try {
    Expand-Archive -Path $outputFile -DestinationPath C:\frp\temp -Force
    Copy-Item "C:\frp\temp\frp_0.53.2_windows_amd64\frps.exe" -Destination $frpDir -Force
    Remove-Item "C:\frp\temp" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item $outputFile -Force -ErrorAction SilentlyContinue
    Write-Host "  解压完成" -ForegroundColor Green
} catch {
    Write-Host "  解压失败: $_" -ForegroundColor Red
    Read-Host "按回车键退出"
    exit 1
}

# 4. 生成安全令牌
Write-Host "[4/7] 生成安全令牌..." -ForegroundColor Yellow
$FRP_TOKEN = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | % {[char]$_})
$DASHBOARD_PASSWORD = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 16 | % {[char]$_})

@{FRP_TOKEN=$FRP_TOKEN; DASHBOARD_PASSWORD=$DASHBOARD_PASSWORD} | ConvertTo-Json | Out-File "$frpDir\token.json" -Encoding UTF8
Write-Host "  令牌生成完成" -ForegroundColor Green

# 5. 创建配置文件
Write-Host "[5/7] 创建配置文件..." -ForegroundColor Yellow
$iniContent = @"
[common]
bind_port = 7000
dashboard_port = 7500
dashboard_user = admin
dashboard_pwd = $DASHBOARD_PASSWORD
authentication_method = token
token = $FRP_TOKEN
vhost_http_port = 8080
vhost_https_port = 8443
log_file = C:\frp\logs\frps.log
log_level = info
log_max_days = 3
max_pool_count = 50
heartbeat_timeout = 90
allow_ports = 3000-3010,8000-8020,2222
"@
Set-Content -Path "$frpDir\frps.ini" -Value $iniContent -Encoding UTF8
Write-Host "  配置文件创建完成" -ForegroundColor Green

# 6. 配置防火墙
Write-Host "[6/7] 配置防火墙..." -ForegroundColor Yellow
$ports = @(7000, 7500, 3002, 8003, 8011, 2222)
foreach ($port in $ports) {
    $ruleName = "frp - Port $port"
    $existingRule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    if (-not $existingRule) {
        New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $port -Action Allow -ErrorAction SilentlyContinue | Out-Null
    }
}
Write-Host "  防火墙配置完成" -ForegroundColor Green

# 7. 创建并启动服务
Write-Host "[7/7] 配置 Windows 服务..." -ForegroundColor Yellow

# 检查是否已安装 NSSM
$nssmPath = "C:\frp\nssm.exe"
if (-not (Test-Path $nssmPath)) {
    Write-Host "  下载 NSSM..." -ForegroundColor Gray
    $nssmUrl = "https://nssm.cc/release/nssm-2.24.zip"
    $nssmZip = "C:\frp\nssm.zip"
    $webClient.DownloadFile($nssmUrl, $nssmZip)
    Expand-Archive -Path $nssmZip -DestinationPath C:\frp\nssm_temp -Force
    Copy-Item "C:\frp\nssm_temp\nssm-2.24\nssm-2.24\win64\nssm.exe" -Destination $frpDir -Force
    Remove-Item "C:\frp\nssm_temp" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item $nssmZip -Force -ErrorAction SilentlyContinue
}

# 删除旧服务
$existingService = Get-Service frps -ErrorAction SilentlyContinue
if ($existingService) {
    Write-Host "  删除旧服务..." -ForegroundColor Gray
    Stop-Service frps -Force -ErrorAction SilentlyContinue
    & "$nssmPath" remove frps confirm -ErrorAction SilentlyContinue | Out-Null
}

# 安装服务
Write-Host "  安装服务..." -ForegroundColor Gray
& "$nssmPath" install frps "$frpDir\frps.exe" "-c" "$frpDir\frps.ini" 2>&1 | Out-Null
& "$nssmPath" set frps AppDirectory $frpDir 2>&1 | Out-Null
& "$nssmPath" set frps DisplayName "frp Server" 2>&1 | Out-Null
& "$nssmPath" set frps Description "frp 反向代理服务端" 2>&1 | Out-Null
& "$nssmPath" set frps Start SERVICE_AUTO_START 2>&1 | Out-Null

# 启动服务
Write-Host "  启动服务..." -ForegroundColor Gray
Start-Service frps
Start-Sleep -Seconds 2

# ============================================
# 输出配置信息
# ============================================
Clear-Host
Write-Host ""
Write-Host "====================================" -ForegroundColor Green
Write-Host "云服务器配置完成!" -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Dashboard:" -ForegroundColor White
Write-Host "  URL:  http://123.56.231.35:7500" -ForegroundColor Cyan
Write-Host "  用户: admin" -ForegroundColor Cyan
Write-Host "  密码: $DASHBOARD_PASSWORD" -ForegroundColor Yellow
Write-Host ""
Write-Host "====================================" -ForegroundColor Yellow
Write-Host "FRP Token (重要! 保存此令牌)" -ForegroundColor Yellow
Write-Host "====================================" -ForegroundColor Yellow
Write-Host ""
Write-Host $FRP_TOKEN -ForegroundColor White
Write-Host ""
Write-Host "====================================" -ForegroundColor Yellow
Write-Host ""
Write-Host "外网访问地址:" -ForegroundColor White
Write-Host "  前端:  http://123.56.231.35:3002" -ForegroundColor Cyan
Write-Host "  API:   http://123.56.231.35:8003" -ForegroundColor Cyan
Write-Host "  认证:  http://123.56.231.35:8011" -ForegroundColor Cyan
Write-Host ""
Write-Host "====================================" -ForegroundColor Green
Write-Host "服务状态:" -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green

# 检查服务状态
$service = Get-Service frps -ErrorAction SilentlyContinue
if ($service) {
    Write-Host "  服务名: $($service.Name)" -ForegroundColor White
    Write-Host "  状态: $($service.Status)" -ForegroundColor $(if ($service.Status -eq "Running") { "Green" } else { "Red" })

    if ($service.Status -eq "Running") {
        Write-Host ""
        Write-Host "  frp 服务正在运行!" -ForegroundColor Green
    } else {
        Write-Host ""
        Write-Host "  服务未运行，查看日志:" -ForegroundColor Red
        Write-Host "  Get-Content C:\frp\logs\frps.log" -ForegroundColor Yellow
    }
} else {
    Write-Host "  服务创建失败" -ForegroundColor Red
}

Write-Host ""
Write-Host "====================================" -ForegroundColor Green
Write-Host "常用命令:" -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green
Write-Host "  查看服务: Get-Service frps" -ForegroundColor Gray
Write-Host "  启动服务: Start-Service frps" -ForegroundColor Gray
Write-Host "  停止服务: Stop-Service frps" -ForegroundColor Gray
Write-Host "  重启服务: Restart-Service frps" -ForegroundColor Gray
Write-Host "  查看日志: Get-Content C:\frp\logs\frps.log" -ForegroundColor Gray
Write-Host "  卸载服务: C:\frp\nssm.exe remove frps confirm" -ForegroundColor Gray
Write-Host "====================================" -ForegroundColor Green
Write-Host ""

# 保存 token 到文件方便复制
$FRP_TOKEN | Out-File "$env:USERPROFILE\Desktop\frp_token.txt" -Encoding UTF8
Write-Host "Token 已保存到桌面: frp_token.txt" -ForegroundColor Gray
Write-Host ""

Write-Host "按回车键退出..."
Read-Host
