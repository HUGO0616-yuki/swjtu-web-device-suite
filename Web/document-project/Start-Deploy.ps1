param(
    [string]$Action = "menu",
    [switch]$SkipConfigPage,
    [string]$DailyCheckAt,
    [string]$DailyBackupAt
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding

$rootDir = $PSScriptRoot
$deployScript = Join-Path $rootDir "scripts\deploy\deploy-oneclick.ps1"
$opsMonitorScript = Join-Path $rootDir "scripts\deploy\ops-monitor.ps1"
$installTasksScript = Join-Path $rootDir "scripts\deploy\install-ops-tasks.ps1"

$deployEnvFile = Join-Path $rootDir "scripts\deploy\6disk.env"
$deployEnvTemplate = Join-Path $rootDir "scripts\deploy\6disk.env.example"
$mailEnvFile = Join-Path $rootDir "scripts\deploy\ops-mail.env"
$mailEnvTemplate = Join-Path $rootDir "scripts\deploy\ops-mail.env.example"

function To-Bool {
    param([string]$Value, [bool]$Default = $false)
    if ([string]::IsNullOrWhiteSpace($Value)) {
        return $Default
    }
    switch ($Value.ToLowerInvariant()) {
        "1" { return $true }
        "true" { return $true }
        "yes" { return $true }
        "y" { return $true }
        "on" { return $true }
        "0" { return $false }
        "false" { return $false }
        "no" { return $false }
        "n" { return $false }
        "off" { return $false }
        default { return $Default }
    }
}

function Ensure-EnvFile {
    param(
        [string]$Path,
        [string]$TemplatePath
    )
    if (Test-Path $Path) {
        return
    }
    if (-not (Test-Path $TemplatePath)) {
        throw "Missing env template: $TemplatePath"
    }
    Copy-Item -Path $TemplatePath -Destination $Path -Force
}

function Read-EnvMap {
    param([string]$Path)
    $map = @{}
    if (-not (Test-Path $Path)) {
        return $map
    }
    foreach ($line in Get-Content -Path $Path -Encoding UTF8) {
        $trim = $line.Trim()
        if ([string]::IsNullOrWhiteSpace($trim) -or $trim.StartsWith("#")) {
            continue
        }
        $idx = $trim.IndexOf("=")
        if ($idx -lt 1) {
            continue
        }
        $key = $trim.Substring(0, $idx).Trim()
        $value = $trim.Substring($idx + 1).Trim()
        $map[$key] = $value
    }
    return $map
}

function Update-EnvFile {
    param(
        [string]$Path,
        [hashtable]$Updates
    )
    if (-not (Test-Path $Path)) {
        throw "Env file not found: $Path"
    }

    $lines = Get-Content -Path $Path -Encoding UTF8
    $seen = New-Object System.Collections.Generic.HashSet[string]
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        $trim = $line.Trim()
        if ($trim.StartsWith("#") -or $trim.IndexOf("=") -lt 1) {
            continue
        }
        $idx = $trim.IndexOf("=")
        $key = $trim.Substring(0, $idx).Trim()
        if ($Updates.ContainsKey($key)) {
            $lines[$i] = "{0}={1}" -f $key, $Updates[$key]
            $seen.Add($key) | Out-Null
        }
    }

    foreach ($key in $Updates.Keys) {
        if (-not $seen.Contains($key)) {
            $lines += "{0}={1}" -f $key, $Updates[$key]
        }
    }

    [System.IO.File]::WriteAllLines($Path, $lines, [System.Text.UTF8Encoding]::new($false))
}

function Get-OrDefault {
    param(
        [hashtable]$Map,
        [string]$Key,
        [string]$DefaultValue = ""
    )
    if ($Map.ContainsKey($Key)) {
        return $Map[$Key]
    }
    return $DefaultValue
}

function Get-UiOpenUrl {
    $envMap = Read-EnvMap -Path $deployEnvFile
    $uiHealth = Get-OrDefault -Map $envMap -Key "UI_HEALTH_URL" -DefaultValue "http://127.0.0.1:3002/health"
    if ([string]::IsNullOrWhiteSpace($uiHealth)) {
        return "http://127.0.0.1:3002"
    }

    $url = $uiHealth.Trim()
    if ($url -match "/health/?$") {
        $url = $url -replace "/health/?$", "/"
    }
    return $url
}

function Open-UiAfterDeploy {
    param([string]$Url)

    if ([string]::IsNullOrWhiteSpace($Url)) {
        return
    }

    try {
        Start-Process $Url | Out-Null
        Write-Host "[INFO] Browser opened: $Url"
    } catch {
        Write-Host "[WARN] Deploy succeeded, but failed to open browser automatically: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "[INFO] Please open manually: $Url"
    }
}

function Invoke-DeployScriptAction {
    param(
        [string]$DeployAction
    )
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $deployScript -Action $DeployAction -EnvFile $deployEnvFile | Out-Host
    return [int]$LASTEXITCODE
}

function Invoke-OpsMonitorAction {
    param(
        [string[]]$Actions,
        [switch]$ForceSend,
        [switch]$SkipMail
    )
    $args = @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", $opsMonitorScript,
        "-DeployEnvFile", $deployEnvFile,
        "-MailEnvFile", $mailEnvFile,
        "-Actions", ($Actions -join ",")
    )

    if ($ForceSend) {
        $args += "-ForceSend"
    }
    if ($SkipMail) {
        $args += "-SkipMail"
    }

    & powershell.exe @args | Out-Host
    return [int]$LASTEXITCODE
}

function Invoke-InstallTasks {
    $args = @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", $installTasksScript
    )
    if (-not [string]::IsNullOrWhiteSpace($DailyCheckAt)) {
        $args += @("-DailyCheckAt", $DailyCheckAt)
    }
    if (-not [string]::IsNullOrWhiteSpace($DailyBackupAt)) {
        $args += @("-DailyBackupAt", $DailyBackupAt)
    }

    & powershell.exe @args | Out-Host
    return [int]$LASTEXITCODE
}

function Show-ConfigPage {
    param(
        [hashtable]$DeployMap,
        [hashtable]$MailMap
    )

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing

    function New-Point {
        param([int]$X, [int]$Y)
        return [System.Drawing.Point]::new($X, $Y)
    }

    function New-Size {
        param([int]$W, [int]$H)
        return [System.Drawing.Size]::new($W, $H)
    }

    $form = New-Object System.Windows.Forms.Form
    $form.Text = "Start-Deploy Configuration"
    $form.StartPosition = "CenterScreen"
    $form.Size = New-Size -W 1000 -H 830
    $form.MinimumSize = New-Size -W 980 -H 760

    $panel = New-Object System.Windows.Forms.Panel
    $panel.Dock = "Fill"
    $panel.AutoScroll = $true
    $form.Controls.Add($panel)

    $fontTitle = New-Object System.Drawing.Font("Segoe UI", 11, [System.Drawing.FontStyle]::Bold)
    $fontNormal = New-Object System.Drawing.Font("Segoe UI", 9)
    $fontHint = New-Object System.Drawing.Font("Segoe UI", 8)

    $controlMap = @{}
    $script:panel = $panel
    $script:fontTitle = $fontTitle
    $script:fontNormal = $fontNormal
    $script:fontHint = $fontHint
    $script:controlMap = $controlMap
    $script:y = 16

    $lblTop = New-Object System.Windows.Forms.Label
    $lblTop.Location = New-Point -X 12 -Y $script:y
    $lblTop.Size = New-Size -W 940 -H 58
    $lblTop.Font = $fontNormal
    $lblTop.Text = "Please fill required fields before running workflow. Required: disk paths, backup path, MySQL root password, SMTP host/port/auth, sender and recipients."
    $panel.Controls.Add($lblTop)
    $script:y += 64

    function Add-SectionTitle {
        param([string]$Text)
        $lbl = New-Object System.Windows.Forms.Label
        $lbl.Location = New-Point -X 12 -Y $script:y
        $lbl.Size = New-Size -W 900 -H 26
        $lbl.Font = $script:fontTitle
        $lbl.Text = $Text
        $script:panel.Controls.Add($lbl)
        $script:y += 30
    }

    function Add-TextField {
        param(
            [string]$LabelText,
            [string]$Key,
            [string]$Value,
            [bool]$IsPassword = $false,
            [bool]$IsPath = $false
        )
        $lbl = New-Object System.Windows.Forms.Label
        $lbl.Location = New-Point -X 16 -Y ($script:y + 4)
        $lbl.Size = New-Size -W 240 -H 22
        $lbl.Font = $script:fontNormal
        $lbl.Text = $LabelText
        $script:panel.Controls.Add($lbl)

        $tb = New-Object System.Windows.Forms.TextBox
        $tb.Location = New-Point -X 260 -Y $script:y
        $tb.Size = New-Size -W 560 -H 24
        $tb.Font = $script:fontNormal
        $tb.Text = $Value
        if ($IsPassword) {
            $tb.UseSystemPasswordChar = $true
        }
        $script:panel.Controls.Add($tb)
        $script:controlMap[$Key] = $tb

        if ($IsPath) {
            $btn = New-Object System.Windows.Forms.Button
            $btn.Location = New-Point -X 830 -Y ($script:y - 1)
            $btn.Size = New-Size -W 95 -H 26
            $btn.Text = "Browse..."
            $btn.Add_Click({
                $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
                if (-not [string]::IsNullOrWhiteSpace($tb.Text) -and (Test-Path $tb.Text)) {
                    $dlg.SelectedPath = $tb.Text
                }
                if ($dlg.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
                    $tb.Text = $dlg.SelectedPath
                }
            })
            $script:panel.Controls.Add($btn)
        }
        $script:y += 34
    }

    function Add-CheckField {
        param(
            [string]$LabelText,
            [string]$Key,
            [bool]$Checked
        )
        $lbl = New-Object System.Windows.Forms.Label
        $lbl.Location = New-Point -X 16 -Y ($script:y + 4)
        $lbl.Size = New-Size -W 240 -H 22
        $lbl.Font = $script:fontNormal
        $lbl.Text = $LabelText
        $script:panel.Controls.Add($lbl)

        $cb = New-Object System.Windows.Forms.CheckBox
        $cb.Location = New-Point -X 260 -Y ($script:y + 4)
        $cb.Size = New-Size -W 140 -H 22
        $cb.Checked = $Checked
        $script:panel.Controls.Add($cb)
        $script:controlMap[$Key] = $cb
        $script:y += 34
    }

    function Add-Hint {
        param([string]$Text)
        $lbl = New-Object System.Windows.Forms.Label
        $lbl.Location = New-Point -X 260 -Y ($script:y - 2)
        $lbl.Size = New-Size -W 680 -H 20
        $lbl.Font = $script:fontHint
        $lbl.ForeColor = [System.Drawing.Color]::DimGray
        $lbl.Text = $Text
        $script:panel.Controls.Add($lbl)
        $script:y += 20
    }

    Add-SectionTitle "Deploy Required Configuration"
    Add-TextField -LabelText "DISK1_HOST_PATH *" -Key "DISK1_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK1_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "DISK2_HOST_PATH *" -Key "DISK2_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK2_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "DISK3_HOST_PATH *" -Key "DISK3_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK3_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "DISK4_HOST_PATH *" -Key "DISK4_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK4_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "DISK5_HOST_PATH *" -Key "DISK5_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK5_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "DISK6_HOST_PATH *" -Key "DISK6_HOST_PATH" -Value (Get-OrDefault -Map $DeployMap -Key "DISK6_HOST_PATH") -IsPath $true
    Add-TextField -LabelText "BACKUP_DIR *" -Key "BACKUP_DIR" -Value (Get-OrDefault -Map $DeployMap -Key "BACKUP_DIR") -IsPath $true
    Add-TextField -LabelText "MYSQL_ROOT_PASSWORD *" -Key "MYSQL_ROOT_PASSWORD" -Value (Get-OrDefault -Map $DeployMap -Key "MYSQL_ROOT_PASSWORD") -IsPassword $true
    Add-Hint "Use real Windows paths, for example: E:/document/disks/disk1"

    Add-SectionTitle "SMTP and Email Alert Configuration"
    Add-CheckField -LabelText "ALERT_ENABLED" -Key "ALERT_ENABLED" -Checked (To-Bool -Value (Get-OrDefault -Map $MailMap -Key "ALERT_ENABLED" -DefaultValue "true") -Default $true)
    Add-TextField -LabelText "SMTP_HOST *" -Key "SMTP_HOST" -Value (Get-OrDefault -Map $MailMap -Key "SMTP_HOST")
    Add-TextField -LabelText "SMTP_PORT *" -Key "SMTP_PORT" -Value (Get-OrDefault -Map $MailMap -Key "SMTP_PORT" -DefaultValue "465")
    Add-CheckField -LabelText "SMTP_USE_SSL" -Key "SMTP_USE_SSL" -Checked (To-Bool -Value (Get-OrDefault -Map $MailMap -Key "SMTP_USE_SSL" -DefaultValue "true") -Default $true)
    Add-TextField -LabelText "SMTP_USERNAME *" -Key "SMTP_USERNAME" -Value (Get-OrDefault -Map $MailMap -Key "SMTP_USERNAME")
    Add-TextField -LabelText "SMTP_PASSWORD *" -Key "SMTP_PASSWORD" -Value (Get-OrDefault -Map $MailMap -Key "SMTP_PASSWORD") -IsPassword $true
    Add-TextField -LabelText "MAIL_FROM *" -Key "MAIL_FROM" -Value (Get-OrDefault -Map $MailMap -Key "MAIL_FROM")
    Add-TextField -LabelText "MAIL_TO *" -Key "MAIL_TO" -Value (Get-OrDefault -Map $MailMap -Key "MAIL_TO")
    Add-Hint "Use comma-separated recipients in MAIL_TO, for example: admin1@example.com,admin2@example.com"
    Add-TextField -LabelText "MAIL_SUBJECT_PREFIX" -Key "MAIL_SUBJECT_PREFIX" -Value (Get-OrDefault -Map $MailMap -Key "MAIL_SUBJECT_PREFIX" -DefaultValue "[DocumentServer]")
    Add-CheckField -LabelText "MAIL_SEND_ON_SUCCESS" -Key "MAIL_SEND_ON_SUCCESS" -Checked (To-Bool -Value (Get-OrDefault -Map $MailMap -Key "MAIL_SEND_ON_SUCCESS" -DefaultValue "false") -Default $false)
    Add-TextField -LabelText "SERVER_NAME" -Key "SERVER_NAME" -Value (Get-OrDefault -Map $MailMap -Key "SERVER_NAME" -DefaultValue $env:COMPUTERNAME)

    $btnSave = New-Object System.Windows.Forms.Button
    $btnSave.Location = New-Point -X 620 -Y ($script:y + 10)
    $btnSave.Size = New-Size -W 150 -H 34
    $btnSave.Text = "Save and Continue"
    $btnSave.BackColor = [System.Drawing.Color]::FromArgb(233, 244, 255)

    $btnCancel = New-Object System.Windows.Forms.Button
    $btnCancel.Location = New-Point -X 780 -Y ($script:y + 10)
    $btnCancel.Size = New-Size -W 150 -H 34
    $btnCancel.Text = "Cancel"

    $panel.Controls.Add($btnSave)
    $panel.Controls.Add($btnCancel)

    $script:savedResult = $null

    $btnSave.Add_Click({
        $requiredDeploy = @(
            "DISK1_HOST_PATH", "DISK2_HOST_PATH", "DISK3_HOST_PATH",
            "DISK4_HOST_PATH", "DISK5_HOST_PATH", "DISK6_HOST_PATH",
            "BACKUP_DIR", "MYSQL_ROOT_PASSWORD"
        )

        $deployUpdates = @{}
        foreach ($k in $requiredDeploy) {
            $deployUpdates[$k] = $controlMap[$k].Text.Trim()
        }

        $mailUpdates = @{}
        $mailUpdates["ALERT_ENABLED"] = if ($controlMap["ALERT_ENABLED"].Checked) { "true" } else { "false" }
        $mailUpdates["SMTP_HOST"] = $controlMap["SMTP_HOST"].Text.Trim()
        $mailUpdates["SMTP_PORT"] = $controlMap["SMTP_PORT"].Text.Trim()
        $mailUpdates["SMTP_USE_SSL"] = if ($controlMap["SMTP_USE_SSL"].Checked) { "true" } else { "false" }
        $mailUpdates["SMTP_USERNAME"] = $controlMap["SMTP_USERNAME"].Text.Trim()
        $mailUpdates["SMTP_PASSWORD"] = $controlMap["SMTP_PASSWORD"].Text.Trim()
        $mailUpdates["MAIL_FROM"] = $controlMap["MAIL_FROM"].Text.Trim()
        $mailUpdates["MAIL_TO"] = $controlMap["MAIL_TO"].Text.Trim()
        $mailUpdates["MAIL_SUBJECT_PREFIX"] = $controlMap["MAIL_SUBJECT_PREFIX"].Text.Trim()
        $mailUpdates["MAIL_SEND_ON_SUCCESS"] = if ($controlMap["MAIL_SEND_ON_SUCCESS"].Checked) { "true" } else { "false" }
        $mailUpdates["SERVER_NAME"] = $controlMap["SERVER_NAME"].Text.Trim()

        $errors = New-Object System.Collections.Generic.List[string]
        foreach ($k in $requiredDeploy) {
            if ([string]::IsNullOrWhiteSpace($deployUpdates[$k])) {
                $errors.Add("$k is required.")
            }
        }
        foreach ($i in 1..6) {
            $key = "DISK${i}_HOST_PATH"
            $value = $deployUpdates[$key]
            if ($value -match "CHANGE_ME" -or $value -match "^/srv/") {
                $errors.Add("$key still uses template value.")
            }
        }
        if ($deployUpdates["BACKUP_DIR"] -match "CHANGE_ME") {
            $errors.Add("BACKUP_DIR still uses template value.")
        }

        $alertEnabled = $controlMap["ALERT_ENABLED"].Checked
        if ($alertEnabled) {
            foreach ($k in @("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "MAIL_FROM", "MAIL_TO")) {
                if ([string]::IsNullOrWhiteSpace($mailUpdates[$k])) {
                    $errors.Add("$k is required when ALERT_ENABLED=true.")
                }
            }
            $port = 0
            if (-not [int]::TryParse($mailUpdates["SMTP_PORT"], [ref]$port)) {
                $errors.Add("SMTP_PORT must be a valid number.")
            }
        }

        if ($errors.Count -gt 0) {
            [System.Windows.Forms.MessageBox]::Show(($errors -join [Environment]::NewLine), "Validation Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error) | Out-Null
            return
        }

        $warnings = New-Object System.Collections.Generic.List[string]
        foreach ($k in @("DISK1_HOST_PATH", "DISK2_HOST_PATH", "DISK3_HOST_PATH", "DISK4_HOST_PATH", "DISK5_HOST_PATH", "DISK6_HOST_PATH", "BACKUP_DIR")) {
            if (-not (Test-Path $deployUpdates[$k])) {
                $warnings.Add("$k path does not exist now: $($deployUpdates[$k])")
            }
        }
        if ($warnings.Count -gt 0) {
            $warnText = ($warnings -join [Environment]::NewLine) + [Environment]::NewLine + [Environment]::NewLine + "Save anyway?"
            $warnResult = [System.Windows.Forms.MessageBox]::Show($warnText, "Path Warning", [System.Windows.Forms.MessageBoxButtons]::YesNo, [System.Windows.Forms.MessageBoxIcon]::Warning)
            if ($warnResult -ne [System.Windows.Forms.DialogResult]::Yes) {
                return
            }
        }

        $script:savedResult = @{
            Deploy = $deployUpdates
            Mail = $mailUpdates
        }
        $form.DialogResult = [System.Windows.Forms.DialogResult]::OK
        $form.Close()
    })

    $btnCancel.Add_Click({
        $form.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
        $form.Close()
    })

    $result = $form.ShowDialog()
    try {
        if ($result -ne [System.Windows.Forms.DialogResult]::OK -or $null -eq $script:savedResult) {
            return $null
        }
        return $script:savedResult
    } finally {
        Remove-Variable -Name panel -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name fontTitle -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name fontNormal -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name fontHint -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name controlMap -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name y -Scope Script -ErrorAction SilentlyContinue
        Remove-Variable -Name savedResult -Scope Script -ErrorAction SilentlyContinue
    }
}

function Show-WorkflowMenu {
    while ($true) {
        Write-Host ""
        Write-Host "================ Start-Deploy Workflow ================"
        Write-Host "1) Deploy stack"
        Write-Host "2) Health check"
        Write-Host "3) Policy audit"
        Write-Host "4) Backup"
        Write-Host "5) Ops monitor (health + audit + email)"
        Write-Host "6) Ops monitor local (health + audit, no email)"
        Write-Host "7) Send test mail (health + force send)"
        Write-Host "8) Install daily scheduled tasks"
        Write-Host "9) Exit"
        Write-Host "======================================================="
        $choice = Read-Host "Select [1-9]"

        switch ($choice) {
            "1" { Invoke-WorkflowAction -SelectedAction "deploy" | Out-Null }
            "2" { Invoke-WorkflowAction -SelectedAction "health" | Out-Null }
            "3" { Invoke-WorkflowAction -SelectedAction "audit" | Out-Null }
            "4" { Invoke-WorkflowAction -SelectedAction "backup" | Out-Null }
            "5" { Invoke-WorkflowAction -SelectedAction "monitor" | Out-Null }
            "6" { Invoke-WorkflowAction -SelectedAction "monitor-local" | Out-Null }
            "7" { Invoke-WorkflowAction -SelectedAction "mail-test" | Out-Null }
            "8" { Invoke-WorkflowAction -SelectedAction "install-tasks" | Out-Null }
            "9" { return }
            default { Write-Host "[ERROR] Invalid selection." -ForegroundColor Red }
        }
    }
}

function Invoke-WorkflowAction {
    param(
        [string]$SelectedAction
    )

    $normalized = $SelectedAction.ToLowerInvariant().Trim()
    $exitCode = 0

    switch ($normalized) {
        "deploy" { $exitCode = Invoke-DeployScriptAction -DeployAction "deploy" }
        "health" { $exitCode = Invoke-DeployScriptAction -DeployAction "health" }
        "audit" { $exitCode = Invoke-DeployScriptAction -DeployAction "audit" }
        "backup" { $exitCode = Invoke-DeployScriptAction -DeployAction "backup" }
        "monitor" { $exitCode = Invoke-OpsMonitorAction -Actions @("health", "audit") }
        "monitor-local" { $exitCode = Invoke-OpsMonitorAction -Actions @("health", "audit") -SkipMail }
        "mail-test" { $exitCode = Invoke-OpsMonitorAction -Actions @("health") -ForceSend }
        "install-tasks" { $exitCode = Invoke-InstallTasks }
        default {
            Write-Host "[ERROR] Unsupported action: $SelectedAction" -ForegroundColor Red
            return 1
        }
    }

    if ($exitCode -eq 0) {
        if ($normalized -eq "deploy") {
            $uiUrl = Get-UiOpenUrl
            Open-UiAfterDeploy -Url $uiUrl
        }
        Write-Host "[INFO] Action '$normalized' completed." -ForegroundColor Green
    } else {
        Write-Host "[ERROR] Action '$normalized' failed with exit code $exitCode." -ForegroundColor Red
    }
    return $exitCode
}

try {
    Set-Location -Path $rootDir

    foreach ($p in @($deployScript, $opsMonitorScript, $installTasksScript, $deployEnvTemplate, $mailEnvTemplate)) {
        if (-not (Test-Path $p)) {
            throw "Missing required file: $p"
        }
    }

    Ensure-EnvFile -Path $deployEnvFile -TemplatePath $deployEnvTemplate
    Ensure-EnvFile -Path $mailEnvFile -TemplatePath $mailEnvTemplate

    if (-not $SkipConfigPage) {
        $deployMap = Read-EnvMap -Path $deployEnvFile
        $mailMap = Read-EnvMap -Path $mailEnvFile
        $saveResult = Show-ConfigPage -DeployMap $deployMap -MailMap $mailMap
        if ($null -eq $saveResult) {
            Write-Host "[INFO] Configuration canceled by user."
            exit 1
        }
        Update-EnvFile -Path $deployEnvFile -Updates $saveResult.Deploy
        Update-EnvFile -Path $mailEnvFile -Updates $saveResult.Mail
        Write-Host "[INFO] Configuration saved:"
        Write-Host "       $deployEnvFile"
        Write-Host "       $mailEnvFile"
    }

    $normalizedAction = $Action.ToLowerInvariant().Trim()
    if ($normalizedAction -eq "menu" -or [string]::IsNullOrWhiteSpace($normalizedAction)) {
        Show-WorkflowMenu
        exit 0
    }

    $code = Invoke-WorkflowAction -SelectedAction $normalizedAction
    exit $code
}
catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 99
}
