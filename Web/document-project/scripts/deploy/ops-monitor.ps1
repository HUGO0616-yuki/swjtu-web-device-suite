param(
    [string[]]$Actions = @("health", "audit"),
    [string]$DeployEnvFile,
    [string]$MailEnvFile,
    [switch]$SkipMail,
    [switch]$ForceSend
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($DeployEnvFile)) {
    $DeployEnvFile = Join-Path $PSScriptRoot "6disk.env"
}
if ([string]::IsNullOrWhiteSpace($MailEnvFile)) {
    $MailEnvFile = Join-Path $PSScriptRoot "ops-mail.env"
}

$rootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$logDir = Join-Path $rootDir "logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "ops-monitor-$ts.log"
Set-Content -Path $logFile -Value "[INFO] ops-monitor started at $(Get-Date -Format s)" -Encoding UTF8

function Write-Log {
    param(
        [string]$Message,
        [string]$Level = "INFO"
    )
    if ([string]::IsNullOrWhiteSpace($Message)) {
        Write-Host ""
        Add-Content -Path $logFile -Value ""
        return
    }
    $line = "[$Level] $Message"
    Write-Host $line
    Add-Content -Path $logFile -Value $line
}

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

function Load-EnvFile {
    param(
        [string]$Path,
        [string]$TemplatePath
    )
    if (-not (Test-Path $Path)) {
        if ([string]::IsNullOrWhiteSpace($TemplatePath) -or -not (Test-Path $TemplatePath)) {
            throw "Missing env file: $Path"
        }
        Copy-Item -Path $TemplatePath -Destination $Path -Force
        throw "Missing env file. Template copied to: $Path ; please edit and rerun."
    }

    $map = @{}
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

function Parse-MailList {
    param([string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) {
        return @()
    }
    $parts = $Value -split "[,;]"
    $items = New-Object System.Collections.Generic.List[string]
    foreach ($p in $parts) {
        $t = $p.Trim()
        if (-not [string]::IsNullOrWhiteSpace($t)) {
            $items.Add($t)
        }
    }
    return $items.ToArray()
}

function Invoke-DeployAction {
    param(
        [string]$ActionName,
        [string]$DeployScriptPath,
        [string]$EnvFile
    )

    $tmpOut = Join-Path $env:TEMP ("ops-{0}-{1}-out.log" -f $ActionName, [guid]::NewGuid().ToString("N"))
    $tmpErr = Join-Path $env:TEMP ("ops-{0}-{1}-err.log" -f $ActionName, [guid]::NewGuid().ToString("N"))

    $argList = @(
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-File", $DeployScriptPath,
        "-Action", $ActionName,
        "-EnvFile", $EnvFile
    )

    Write-Log "Running action: $ActionName"
    $proc = Start-Process -FilePath "powershell.exe" `
        -ArgumentList $argList `
        -NoNewWindow `
        -Wait `
        -PassThru `
        -RedirectStandardOutput $tmpOut `
        -RedirectStandardError $tmpErr

    $stdOut = if (Test-Path $tmpOut) { Get-Content -Path $tmpOut -Raw -Encoding UTF8 } else { "" }
    $stdErr = if (Test-Path $tmpErr) { Get-Content -Path $tmpErr -Raw -Encoding UTF8 } else { "" }
    $combined = ($stdOut + "`n" + $stdErr).Trim()

    if (Test-Path $tmpOut) { Remove-Item -Path $tmpOut -Force }
    if (Test-Path $tmpErr) { Remove-Item -Path $tmpErr -Force }

    Write-Log "Action '$ActionName' exit code: $($proc.ExitCode)"
    if (-not [string]::IsNullOrWhiteSpace($combined)) {
        Add-Content -Path $logFile -Value "----- ACTION OUTPUT: $ActionName -----"
        Add-Content -Path $logFile -Value $combined
        Add-Content -Path $logFile -Value "----- END ACTION OUTPUT: $ActionName -----"
    }

    $deployLogPath = ""
    foreach ($line in ($combined -split "`r?`n")) {
        if ($line -match "Execution log saved:\s*(.+)$") {
            $deployLogPath = $Matches[1].Trim()
        }
    }

    return [pscustomobject]@{
        Action = $ActionName
        ExitCode = $proc.ExitCode
        DeployLogPath = $deployLogPath
        Output = $combined
    }
}

function Send-ReportMail {
    param(
        [hashtable]$MailConfig,
        [bool]$AllPassed,
        [object[]]$Results
    )

    $enabled = To-Bool -Value (Get-OrDefault -Map $MailConfig -Key "ALERT_ENABLED" -DefaultValue "true") -Default $true
    if (-not $enabled) {
        Write-Log "ALERT_ENABLED=false, skip email sending"
        return
    }
    if ($SkipMail) {
        Write-Log "SkipMail flag is on, skip email sending"
        return
    }

    $sendOnSuccess = To-Bool -Value (Get-OrDefault -Map $MailConfig -Key "MAIL_SEND_ON_SUCCESS" -DefaultValue "false") -Default $false
    $shouldSend = $ForceSend -or (-not $AllPassed) -or $sendOnSuccess
    if (-not $shouldSend) {
        Write-Log "Run passed and MAIL_SEND_ON_SUCCESS=false, no email sent"
        return
    }

    $smtpHost = Get-OrDefault -Map $MailConfig -Key "SMTP_HOST"
    $smtpPort = [int](Get-OrDefault -Map $MailConfig -Key "SMTP_PORT" -DefaultValue "465")
    $smtpUser = Get-OrDefault -Map $MailConfig -Key "SMTP_USERNAME"
    $smtpPass = Get-OrDefault -Map $MailConfig -Key "SMTP_PASSWORD"
    $smtpUseSsl = To-Bool -Value (Get-OrDefault -Map $MailConfig -Key "SMTP_USE_SSL" -DefaultValue "true") -Default $true
    $from = Get-OrDefault -Map $MailConfig -Key "MAIL_FROM"
    $toList = Parse-MailList -Value (Get-OrDefault -Map $MailConfig -Key "MAIL_TO")

    if ([string]::IsNullOrWhiteSpace($smtpHost)) { throw "SMTP_HOST is required in ops-mail.env" }
    if ([string]::IsNullOrWhiteSpace($from)) { throw "MAIL_FROM is required in ops-mail.env" }
    if ($toList.Count -eq 0) { throw "MAIL_TO is required in ops-mail.env" }
    if (-not [string]::IsNullOrWhiteSpace($smtpUser) -and [string]::IsNullOrWhiteSpace($smtpPass)) {
        throw "SMTP_PASSWORD is required when SMTP_USERNAME is set"
    }

    $statusText = if ($AllPassed) { "OK" } else { "ALERT" }
    $serverName = Get-OrDefault -Map $MailConfig -Key "SERVER_NAME" -DefaultValue $env:COMPUTERNAME
    $subjectPrefix = Get-OrDefault -Map $MailConfig -Key "MAIL_SUBJECT_PREFIX" -DefaultValue "[DocumentServer]"
    $subject = "{0} {1} {2} {3}" -f $subjectPrefix, $statusText, $serverName, (Get-Date -Format "yyyy-MM-dd HH:mm:ss")

    $bodyLines = New-Object System.Collections.Generic.List[string]
    $bodyLines.Add("Document server operation report")
    $bodyLines.Add("")
    $bodyLines.Add(("Server: {0}" -f $serverName))
    $bodyLines.Add(("Host: {0}" -f $env:COMPUTERNAME))
    $bodyLines.Add(("Time: {0}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss")))
    $bodyLines.Add(("Overall: {0}" -f $statusText))
    $bodyLines.Add("")
    $bodyLines.Add("Action results:")
    foreach ($r in $Results) {
        $one = "- {0}: {1} (exit={2})" -f $r.Action, ($(if ($r.ExitCode -eq 0) { "PASS" } else { "FAIL" })), $r.ExitCode
        $bodyLines.Add($one)
        if (-not [string]::IsNullOrWhiteSpace($r.DeployLogPath)) {
            $bodyLines.Add(("  deploy-log: {0}" -f $r.DeployLogPath))
        }
    }
    $bodyLines.Add("")
    $bodyLines.Add(("ops-log: {0}" -f $logFile))
    $bodyLines.Add("")
    $bodyLines.Add("Last 40 lines:")
    foreach ($line in Get-Content -Path $logFile -Tail 40 -Encoding UTF8) {
        $bodyLines.Add($line)
    }
    $body = [string]::Join("`r`n", $bodyLines)

    $message = New-Object System.Net.Mail.MailMessage
    $message.From = New-Object System.Net.Mail.MailAddress($from)
    foreach ($addr in $toList) {
        $message.To.Add($addr)
    }
    $message.Subject = $subject
    $message.Body = $body
    $message.IsBodyHtml = $false

    $smtp = New-Object System.Net.Mail.SmtpClient($smtpHost, $smtpPort)
    $smtp.EnableSsl = $smtpUseSsl
    if (-not [string]::IsNullOrWhiteSpace($smtpUser)) {
        $smtp.Credentials = New-Object System.Net.NetworkCredential($smtpUser, $smtpPass)
    }

    $smtp.Send($message)
    Write-Log "Email notification sent to: $($toList -join ', ')"
}

try {
    Write-Log "Deploy env file: $DeployEnvFile"
    Write-Log "Mail env file: $MailEnvFile"
    Write-Log "Actions: $($Actions -join ', ')"
    Write-Log "Ops log file: $logFile"
    Write-Log ""

    if (-not (Test-Path $DeployEnvFile)) {
        throw "Missing deploy env file: $DeployEnvFile"
    }

    $mailTemplate = Join-Path $PSScriptRoot "ops-mail.env.example"
    $mailConfig = Load-EnvFile -Path $MailEnvFile -TemplatePath $mailTemplate

    $supported = @("health", "audit", "backup")
    $normalizedActions = New-Object System.Collections.Generic.List[string]
    foreach ($a in $Actions) {
        foreach ($part in ($a -split "[,;]")) {
            $name = $part.Trim().ToLowerInvariant()
            if ([string]::IsNullOrWhiteSpace($name)) {
                continue
            }
            if (-not ($supported -contains $name)) {
                throw "Unsupported action '$part'. Supported: health, audit, backup"
            }
            $normalizedActions.Add($name)
        }
    }
    if ($normalizedActions.Count -eq 0) {
        throw "No actions specified"
    }

    $deployScript = Join-Path $PSScriptRoot "deploy-oneclick.ps1"
    if (-not (Test-Path $deployScript)) {
        throw "Missing deploy script: $deployScript"
    }

    $results = New-Object System.Collections.Generic.List[object]
    $allPassed = $true
    foreach ($act in $normalizedActions) {
        $res = Invoke-DeployAction -ActionName $act -DeployScriptPath $deployScript -EnvFile $DeployEnvFile
        $results.Add($res)
        if ($res.ExitCode -ne 0) {
            $allPassed = $false
        }
    }

    try {
        Send-ReportMail -MailConfig $mailConfig -AllPassed $allPassed -Results $results.ToArray()
    } catch {
        Write-Log -Message ("Failed to send email notification: " + $_.Exception.Message) -Level "ERROR"
        if (-not $allPassed) {
            exit 3
        }
    }

    Write-Log ""
    Write-Log "Execution completed. Ops log saved: $logFile"
    if ($allPassed) {
        exit 0
    }
    exit 2
}
catch {
    Write-Log -Message ("Unhandled error: " + $_.Exception.Message) -Level "ERROR"
    Write-Log "Execution failed. Ops log saved: $logFile"
    exit 99
}
