# 云服务器 frp 配置脚本 (Windows Server 2016)
# 目标服务器: 123.56.231.35 (Windows Server 2016)
# 用户: Administrator

Add-Type -AssemblyName PresentationFramework, System.Windows.Forms

$SERVER_IP = "123.56.231.35"
$SERVER_USER = "Administrator"
$SERVER_PORT = "22"

# ============================================
# 获取密码
# ============================================
Write-Host ""
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "云服务器 frp 配置 (Windows Server)" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "服务器: $SERVER_IP" -ForegroundColor White
Write-Host "系统: Windows Server 2016" -ForegroundColor White
Write-Host "用户: $SERVER_USER" -ForegroundColor White
Write-Host ""

# 预填密码，但仍可修改
$SECURE_PASSWORD = "root123."
$credential = Get-Credential -UserName $SERVER_USER -Message "请输入云服务器密码 (已预填)" -ErrorAction SilentlyContinue

if ($credential) {
    $password = $credential.GetNetworkCredential().Password
} else {
    $password = $SECURE_PASSWORD
}

# ============================================
# 生成配置脚本
# ============================================
Write-Host "[1/4] 生成配置脚本..." -ForegroundColor Yellow

# Windows PowerShell 配置脚本
$windowsScript = @'
# Windows Server frp 配置脚本
# 在云服务器上执行

$ErrorActionPreference = "Stop"

Write-Host "====================================" -ForegroundColor Cyan
Write-Host "frp 服务端配置 (Windows Server)" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan

# 1. 创建目录
Write-Host "[1/6] 创建目录..." -ForegroundColor Yellow
$frpDir = "C:\frp"
$logDir = "C:\frp\logs"
New-Item -Path $frpDir -ItemType Directory -Force | Out-Null
New-Item -Path $logDir -ItemType Directory -Force | Out-Null

# 2. 下载 frp
Write-Host "[2/6] 下载 frp..." -ForegroundColor Yellow
$frpUrl = "https://github.com/fatedier/frp/releases/download/v0.53.2/frp_0.53.2_windows_amd64.zip"
$zipFile = "$env:TEMP\frp.zip"
$outputFile = "$env:TEMP\frp_0.53.2_windows_amd64.zip"

# 使用 WebClient 下载
$webClient = New-Object System.Net.WebClient
$webClient.DownloadFile($frpUrl, $outputFile)

# 解压
Write-Host "[3/6] 解压文件..." -ForegroundColor Yellow
Expand-Archive -Path $outputFile -DestinationPath $env:TEMP -Force
Copy-Item "$env:TEMP\frp_0.53.2_windows_amd64\frps.exe" -Destination $frpDir -Force

# 3. 生成安全令牌
Write-Host "[4/6] 生成安全配置..." -ForegroundColor Yellow
$FRP_TOKEN = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | % {[char]$_})
$DASHBOARD_PASSWORD = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 16 | % {[char]$_})

# 保存令牌
@{FRP_TOKEN=$FRP_TOKEN; DASHBOARD_PASSWORD=$DASHBOARD_PASSWORD} | ConvertTo-Json | Out-File "$frpDir\token.json" -Encoding UTF8

# 4. 创建配置文件
Write-Host "[5/6] 创建配置文件..." -ForegroundColor Yellow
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

# 5. 配置防火墙
Write-Host "[6/6] 配置防火墙..." -ForegroundColor Yellow
$ports = @(7000, 7500, 3002, 8003, 8011, 2222)
foreach ($port in $ports) {
    New-NetFirewallRule -DisplayName "frp - Port $port" -Direction Inbound -Protocol TCP -LocalPort $port -Action Allow -ErrorAction SilentlyContinue | Out-Null
}

# 6. 创建 Windows 服务
Write-Host "创建 Windows 服务..." -ForegroundColor Yellow

# 使用 NSSM (Non-Sucking Service Manager)
$nssmUrl = "https://nssm.cc/release/nssm-2.24.zip"
$nssmZip = "$env:TEMP\nssm.zip"
$nssmDir = "C:\nssm"

# 下载 NSSM
$webClient.DownloadFile($nssmUrl, $nssmZip)
Expand-Archive -Path $nssmZip -DestinationPath $env:TEMP -Force
Copy-Item "$env:TEMP\nssm-2.24\nssm-2.24\win64\nssm.exe" -Destination $nssmDir -Force

# 安装服务
& "$nssmDir\nssm.exe" install frps "$frpDir\frps.exe" "-c" "$frpDir\frps.ini" 2>&1 | Out-Null
& "$nssmDir\nssm.exe" set frps AppDirectory $frpDir 2>&1 | Out-Null
& "$nssmDir\nssm.exe" set frps DisplayName "frp Server" 2>&1 | Out-Null
& "$nssmDir\nssm.exe" set frps Description "frp 反向代理服务端" 2>&1 | Out-Null
& "$nssmDir\nssm.exe" set frps Start SERVICE_AUTO_START 2>&1 | Out-Null

# 启动服务
Start-Service frps

# 清理
Remove-Item $outputFile -Force -ErrorAction SilentlyContinue
Remove-Item "$env:TEMP\frp_0.53.2_windows_amd64" -Recurse -Force -ErrorAction SilentlyContinue

# 7. 输出配置信息
Write-Host ""
Write-Host "====================================" -ForegroundColor Green
Write-Host "云服务器配置完成!" -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green
Write-Host ""
Write-Host "Dashboard:" -ForegroundColor White
Write-Host "  URL:  http://__SERVER_IP__:7500" -ForegroundColor Cyan
Write-Host "  用户: admin" -ForegroundColor Cyan
Write-Host "  密码: $DASHBOARD_PASSWORD" -ForegroundColor Yellow
Write-Host ""
Write-Host "FRP Token (配置内网服务器时需要):" -ForegroundColor White
Write-Host "  $FRP_TOKEN" -ForegroundColor Yellow
Write-Host ""
Write-Host "外网访问地址:" -ForegroundColor White
Write-Host "  前端:  http://__SERVER_IP__:3002" -ForegroundColor Cyan
Write-Host "  API:   http://__SERVER_IP__:8003" -ForegroundColor Cyan
Write-Host "  认证:  http://__SERVER_IP__:8011" -ForegroundColor Cyan
Write-Host ""
Write-Host "====================================" -ForegroundColor Green

# 检查服务状态
$service = Get-Service frps -ErrorAction SilentlyContinue
if ($service -and $service.Status -eq "Running") {
    Write-Host "服务状态: 运行中" -ForegroundColor Green
} else {
    Write-Host "服务状态: 未运行，请检查" -ForegroundColor Red
    Write-Host "查看日志: C:\frp\logs\frps.log" -ForegroundColor Yellow
}

Write-Host "====================================" -ForegroundColor Green
'@

# 替换占位符
$windowsScript = $windowsScript -replace '__SERVER_IP__', $SERVER_IP

# 保存脚本
$scriptFile = "$PSScriptRoot\cloud-setup.ps1"
$windowsScript | Out-File -FilePath $scriptFile -Encoding UTF8

Write-Host "  脚本已生成: $scriptFile" -ForegroundColor Gray

# ============================================
# 上传并执行
# ============================================
Write-Host "[2/4] 连接云服务器..." -ForegroundColor Yellow

# 使用 plink (PuTTY) 或 OpenSSH
$usePlink = $false
$plinkPath = ""

# 检查 plink
$plinkPaths = @(
    "C:\Program Files\PuTTY\plink.exe",
    "C:\Program Files (x86)\PuTTY\plink.exe",
    "${env:ProgramFiles}\PuTTY\plink.exe"
)

foreach ($path in $plinkPaths) {
    if (Test-Path $path) {
        $usePlink = $true
        $plinkPath = $path
        break
    }
}

# 脚本内容转义为 base64
$scriptBytes = [System.Text.Encoding]::UTF8.GetBytes($windowsScript)
$scriptBase64 = [System.Convert]::ToBase64String($scriptBytes)

# 上传并执行命令
$executeCommand = {
    param($pwd, $scriptB64)

    $cmd = @"
powershell -Command "`$script = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('$scriptB64')); `$script | Invoke-Expression"
"@

    return $cmd
}

Write-Host "[3/4] 上传并执行配置..." -ForegroundColor Yellow

# 使用 Windows OpenSSH (Windows 10+)
$sshOutput = ""
try {
    # 直接使用 SSH 命令
    $sshCommand = "ssh -p 22 -o StrictHostKeyChecking=no ${SERVER_USER}@${SERVER_IP} powershell -Command `"$scriptBase64 | ForEach-Object { `$script = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String(`$_)); `$script } | Invoke-Expression`""

    # 由于需要交互式密码输入，使用不同方法
    Write-Host ""
    Write-Host "方法 1: 尝试使用 Windows OpenSSH..." -ForegroundColor Gray

    # 创建临时命令文件
    $cmdFile = "$env:TEMP\frp_deploy.cmd"
    @"
@echo off
set /p pwd="密码: "
echo %pwd% | ssh -p 22 -o StrictHostKeyChecking=no %SERVER_USER%@%SERVER_IP% "exit"
"@ | Out-File -FilePath $cmdFile -Encoding ASCII

    Write-Host ""
    Write-Host "请手动执行以下步骤:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "1. 打开 PowerShell" -ForegroundColor White
    Write-Host "2. 复制以下脚本内容到云服务器执行:" -ForegroundColor White
    Write-Host ""
    Write-Host "====================================" -ForegroundColor Cyan

    # 显示脚本内容
    Get-Content $scriptFile -Encoding UTF8 | ForEach-Object { Write-Host $_ }

    Write-Host "====================================" -ForegroundColor Cyan
    Write-Host ""

    Write-Host "[4/4] 配置脚本已准备就绪!" -ForegroundColor Green
    Write-Host ""
    Write-Host "手动执行步骤:" -ForegroundColor Yellow
    Write-Host "1. RDP 连接到 $SERVER_IP" -ForegroundColor White
    Write-Host "2. 复制脚本内容到 PowerShell" -ForegroundColor White
    Write-Host "3. 执行后保存输出的 FRP_TOKEN" -ForegroundColor White
    Write-Host ""

} catch {
    Write-Host "错误: $_" -ForegroundColor Red
}

Write-Host "====================================" -ForegroundColor Green
Write-Host "配置文件已生成!" -ForegroundColor Green
Write-Host "====================================" -ForegroundColor Green
Write-Host ""
Write-Host "文件位置: $scriptFile" -ForegroundColor Cyan
Write-Host ""
Write-Host "下一步:" -ForegroundColor Yellow
Write-Host "1. RDP 连接到 $SERVER_IP (密码: $password)" -ForegroundColor White
Write-Host "2. 复制脚本内容并在服务器上执行" -ForegroundColor White
Write-Host "3. 保存输出的 FRP_TOKEN" -ForegroundColor White
Write-Host "4. 运行: scripts\deploy-internal-now.ps1" -ForegroundColor White
Write-Host ""
