param(
    [string]$DailyCheckAt = "08:30",
    [string]$DailyBackupAt = "02:30",
    [string]$TaskUser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($TaskUser)) {
    $TaskUser = "{0}\{1}" -f $env:USERDOMAIN, $env:USERNAME
}

$opsScript = Join-Path $PSScriptRoot "ops-monitor.ps1"
$deployEnvFile = Join-Path $PSScriptRoot "6disk.env"
$mailEnvFile = Join-Path $PSScriptRoot "ops-mail.env"

if (-not (Test-Path $opsScript)) {
    throw "Missing script: $opsScript"
}
if (-not (Test-Path $deployEnvFile)) {
    throw "Missing env file: $deployEnvFile"
}

$psExe = "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"

function Build-Args {
    param([string[]]$ActionNames)
    $escapedOps = $opsScript.Replace('"', '""')
    $escapedDeployEnv = $deployEnvFile.Replace('"', '""')
    $escapedMailEnv = $mailEnvFile.Replace('"', '""')
    $args = "-NoProfile -ExecutionPolicy Bypass -File ""$escapedOps"" -DeployEnvFile ""$escapedDeployEnv"" -MailEnvFile ""$escapedMailEnv"" -Actions"
    foreach ($a in $ActionNames) {
        $args += " $a"
    }
    return $args
}

$healthAuditTaskName = "DocumentServer-DailyHealthAudit"
$backupTaskName = "DocumentServer-DailyBackup"

$healthAuditAction = New-ScheduledTaskAction -Execute $psExe -Argument (Build-Args -ActionNames @("health", "audit"))
$backupAction = New-ScheduledTaskAction -Execute $psExe -Argument (Build-Args -ActionNames @("backup"))

$healthAuditTrigger = New-ScheduledTaskTrigger -Daily -At $DailyCheckAt
$backupTrigger = New-ScheduledTaskTrigger -Daily -At $DailyBackupAt

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6)

$principal = New-ScheduledTaskPrincipal -UserId $TaskUser -LogonType S4U -RunLevel Highest

Register-ScheduledTask `
    -TaskName $healthAuditTaskName `
    -Action $healthAuditAction `
    -Trigger $healthAuditTrigger `
    -Settings $settings `
    -Principal $principal `
    -Description "Daily document-server health and audit checks, with email notification." `
    -Force | Out-Null

Register-ScheduledTask `
    -TaskName $backupTaskName `
    -Action $backupAction `
    -Trigger $backupTrigger `
    -Settings $settings `
    -Principal $principal `
    -Description "Daily document-server backup, with email notification on failure." `
    -Force | Out-Null

Write-Host "[INFO] Installed scheduled tasks:"
Write-Host "[INFO] - $healthAuditTaskName at $DailyCheckAt"
Write-Host "[INFO] - $backupTaskName at $DailyBackupAt"
Write-Host "[INFO] Task user: $TaskUser"
Write-Host "[INFO] Mail config file: $mailEnvFile"
