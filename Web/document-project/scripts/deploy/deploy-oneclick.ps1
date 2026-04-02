param(
    [string]$Action = "deploy",
    [switch]$NoPause,
    [string]$EnvFile
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($EnvFile)) {
    $EnvFile = Join-Path $PSScriptRoot "6disk.env"
}

$rootDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$logDir = Join-Path $rootDir "logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "deploy-$ts.log"
Set-Content -Path $logFile -Value "[INFO] deploy-oneclick started at $(Get-Date -Format s)" -Encoding UTF8

function Write-Log {
    param(
        [string]$Message,
        [string]$Level = "INFO"
    )
    if ([string]::IsNullOrEmpty($Message)) {
        Write-Host ""
        Add-Content -Path $logFile -Value ""
        return
    }
    $line = "[$Level] $Message"
    Write-Host $line
    Add-Content -Path $logFile -Value $line
}

function Fail-WithCode {
    param(
        [string]$Message,
        [int]$Code
    )
    Write-Log -Message $Message -Level "ERROR"
    throw "EXIT_CODE:$Code"
}

function Load-EnvFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        $example = Join-Path $PSScriptRoot "6disk.env.example"
        if (-not (Test-Path $example)) {
            Fail-WithCode -Message "Missing env file and template: $Path / $example" -Code 4
        }
        Copy-Item $example $Path -Force
        Write-Log "Created config file: $Path"
        Write-Log "Please edit it before first deploy."
        Start-Process notepad.exe $Path
        Fail-WithCode -Message "Config file created. Edit and rerun." -Code 4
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

function Get-ComposeArgs {
    param([hashtable]$EnvMap)
    $projectName = if ($EnvMap.ContainsKey("COMPOSE_PROJECT_NAME") -and -not [string]::IsNullOrWhiteSpace($EnvMap["COMPOSE_PROJECT_NAME"])) {
        $EnvMap["COMPOSE_PROJECT_NAME"]
    } else {
        (Split-Path $rootDir -Leaf)
    }
    $base = if ($EnvMap.ContainsKey("COMPOSE_BASE_FILE")) { $EnvMap["COMPOSE_BASE_FILE"] } else { "docker-compose.yml" }
    $override = if ($EnvMap.ContainsKey("COMPOSE_OVERRIDE_FILE")) { $EnvMap["COMPOSE_OVERRIDE_FILE"] } else { "docker-compose.override.yml" }
    return @("-p", $projectName, "-f", $base, "-f", $override)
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

function Normalize-HostPath {
    param([string]$PathValue)
    return ($PathValue -replace "\\", "/")
}

function Validate-DiskPaths {
    param(
        [hashtable]$EnvMap,
        [string]$EnvPath
    )

    $required = @(
        "DISK1_HOST_PATH", "DISK2_HOST_PATH", "DISK3_HOST_PATH",
        "DISK4_HOST_PATH", "DISK5_HOST_PATH", "DISK6_HOST_PATH"
    )

    $issues = New-Object System.Collections.Generic.List[string]

    foreach ($key in $required) {
        if (-not $EnvMap.ContainsKey($key)) {
            $issues.Add("$key is missing in 6disk.env")
            continue
        }
        $value = $EnvMap[$key]
        if ([string]::IsNullOrWhiteSpace($value)) {
            $issues.Add("$key is empty in 6disk.env")
            continue
        }
        if ($value -match "^/srv/document/disks/disk[1-6]$") {
            $issues.Add("$key still uses Linux template value: $value")
        }
        if ($value -match "CHANGE_ME") {
            $issues.Add("$key still uses placeholder value: $value")
        }
        if ($env:OS -eq "Windows_NT" -and $value -match "^/") {
            $issues.Add("$key looks like Linux path on Windows: $value")
        }
    }

    if ($issues.Count -gt 0) {
        foreach ($msg in $issues) {
            Write-Log $msg "ERROR"
        }
        Write-Log "Please edit $EnvPath and retry." "ERROR"
        Start-Process notepad.exe $EnvPath
        Fail-WithCode -Message "Invalid disk path configuration in 6disk.env" -Code 4
    }
}

function Ensure-DiskDirectories {
    param([hashtable]$EnvMap)

    $requireMountpoint = To-Bool -Value ($EnvMap["REQUIRE_MOUNTPOINT"]) -Default $true
    foreach ($i in 1..6) {
        $key = "DISK${i}_HOST_PATH"
        $path = $EnvMap[$key]
        if ($requireMountpoint) {
            if (-not (Test-Path $path)) {
                Fail-WithCode -Message "Required disk path not found: $path (REQUIRE_MOUNTPOINT=true)" -Code 4
            }
        } else {
            if (-not (Test-Path $path)) {
                Write-Log "Creating host directory: $path"
                New-Item -ItemType Directory -Path $path -Force | Out-Null
            }
        }
    }
}

function Write-OverrideFile {
    param([hashtable]$EnvMap)

    $overrideFile = if ($EnvMap.ContainsKey("COMPOSE_OVERRIDE_FILE")) { $EnvMap["COMPOSE_OVERRIDE_FILE"] } else { "docker-compose.override.yml" }
    $overridePath = Join-Path $rootDir $overrideFile

    $d1 = Normalize-HostPath $EnvMap["DISK1_HOST_PATH"]
    $d2 = Normalize-HostPath $EnvMap["DISK2_HOST_PATH"]
    $d3 = Normalize-HostPath $EnvMap["DISK3_HOST_PATH"]
    $d4 = Normalize-HostPath $EnvMap["DISK4_HOST_PATH"]
    $d5 = Normalize-HostPath $EnvMap["DISK5_HOST_PATH"]
    $d6 = Normalize-HostPath $EnvMap["DISK6_HOST_PATH"]

    $dbUrl = $EnvMap["DOCUMENT_DATABASE_URL"]
    $redisUrl = $EnvMap["DOCUMENT_REDIS_URL"]
    $sharedUrl = $EnvMap["SHARED_SERVICE_URL"]
    $uploadDir = $EnvMap["UPLOAD_DIR"]

    $content = @"
services:
  document-service:
    environment:
      DATABASE_URL: $dbUrl
      REDIS_URL: $redisUrl
      SHARED_SERVICE_URL: $sharedUrl
      UPLOAD_DIR: $uploadDir
    volumes:
      - ${d1}:/disk1
      - ${d2}:/disk2
      - ${d3}:/disk3
      - ${d4}:/disk4
      - ${d5}:/disk5
      - ${d6}:/disk6

  document-ui:
    volumes:
      - ./scripts/deploy/nginx.6disk.conf:/etc/nginx/conf.d/default.conf:ro
"@

    [System.IO.File]::WriteAllText($overridePath, $content, [System.Text.UTF8Encoding]::new($false))
    Write-Log "Generated override: $overridePath"
}

function Invoke-Compose {
    param(
        [string[]]$ComposeArgs,
        [string[]]$CommandArgs
    )
    & docker compose @ComposeArgs @CommandArgs
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "docker compose failed: $($CommandArgs -join ' ')" -Code 10
    }
}

function Invoke-DirectBuild {
    param(
        [string]$Tag,
        [string]$ContextPath,
        [string[]]$AdditionalTags = @()
    )

    $args = @("build")
    foreach ($extraTag in $AdditionalTags) {
        $args += @("-t", $extraTag)
    }
    $args += @("-t", $Tag, $ContextPath)

    & docker @args
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "docker build failed for $Tag" -Code 10
    }
}

function Invoke-ServiceBuilds {
    param([hashtable]$EnvMap)

    $projectName = if ($EnvMap.ContainsKey("COMPOSE_PROJECT_NAME") -and -not [string]::IsNullOrWhiteSpace($EnvMap["COMPOSE_PROJECT_NAME"])) {
        $EnvMap["COMPOSE_PROJECT_NAME"]
    } else {
        (Split-Path $rootDir -Leaf)
    }

    Write-Log "Building shared-service image directly..."
    Invoke-DirectBuild -Tag "${projectName}-shared-service:latest" -AdditionalTags @("${projectName}-migrate:latest") -ContextPath (Join-Path $rootDir "backend/shared-service")

    Write-Log "Building document-service image directly..."
    Invoke-DirectBuild -Tag "${projectName}-document-service:latest" -ContextPath (Join-Path $rootDir "backend/document-service")

    Write-Log "Building document-ui image directly..."
    Invoke-DirectBuild -Tag "${projectName}-document-ui:latest" -ContextPath (Join-Path $rootDir "frontend/document-ui")
}

function Invoke-HealthCheck {
    param([hashtable]$EnvMap)
    $shared = if ($EnvMap.ContainsKey("SHARED_HEALTH_URL")) { $EnvMap["SHARED_HEALTH_URL"] } else { "http://127.0.0.1:8011/health" }
    $document = if ($EnvMap.ContainsKey("DOCUMENT_HEALTH_URL")) { $EnvMap["DOCUMENT_HEALTH_URL"] } else { "http://127.0.0.1:8003/health" }
    $ui = if ($EnvMap.ContainsKey("UI_HEALTH_URL")) { $EnvMap["UI_HEALTH_URL"] } else { "http://127.0.0.1:3002/health" }

    $checks = @(
        @{ Name = "shared-service"; Url = $shared },
        @{ Name = "document-service"; Url = $document },
        @{ Name = "document-ui"; Url = $ui }
    )

    foreach ($c in $checks) {
        try {
            $null = Invoke-WebRequest -Uri $c.Url -Method Get -TimeoutSec 10
            Write-Log "$($c.Name) healthy: $($c.Url)"
        } catch {
            Fail-WithCode -Message "$($c.Name) unhealthy: $($c.Url) ; $($_.Exception.Message)" -Code 11
        }
    }
}

function Invoke-Audit {
    param([hashtable]$EnvMap, [string[]]$ComposeArgs)
    if (-not $EnvMap.ContainsKey("MYSQL_ROOT_PASSWORD")) {
        Fail-WithCode -Message "MYSQL_ROOT_PASSWORD missing for audit" -Code 12
    }
    $pwd = $EnvMap["MYSQL_ROOT_PASSWORD"]

    $capacitySql = "SELECT storage_disk_id, COUNT(*) AS project_count FROM document_db.projects WHERE status <> 'archived' GROUP BY storage_disk_id HAVING COUNT(*) > 4;"
    $capacityOut = & docker compose @ComposeArgs exec -T mysql mysql "-uroot" "-p$pwd" "-N" "-B" "-e" $capacitySql
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "Failed to run capacity audit query" -Code 12
    }
    if ($capacityOut -and $capacityOut.Trim().Length -gt 0) {
        Write-Log "Capacity policy violations found:" "ERROR"
        Write-Log $capacityOut "ERROR"
        Fail-WithCode -Message "Disk capacity policy check failed" -Code 12
    }
    Write-Log "Capacity policy passed"

    $pathSql = "SELECT d.id, d.project_id, d.file_path, sd.mount_path FROM document_db.documents d JOIN document_db.projects p ON p.id = d.project_id JOIN document_db.storage_disks sd ON sd.id = p.storage_disk_id WHERE d.file_path NOT LIKE CONCAT(sd.mount_path, '/projects/', p.id, '/%') LIMIT 20;"
    $pathOut = & docker compose @ComposeArgs exec -T mysql mysql "-uroot" "-p$pwd" "-N" "-B" "-e" $pathSql
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "Failed to run path audit query" -Code 12
    }
    if ($pathOut -and $pathOut.Trim().Length -gt 0) {
        Write-Log "Cross-disk path violations found:" "ERROR"
        Write-Log $pathOut "ERROR"
        Fail-WithCode -Message "File path policy check failed" -Code 12
    }
    Write-Log "File path policy passed"
}

function Invoke-Backup {
    param([hashtable]$EnvMap, [string[]]$ComposeArgs)
    if (-not $EnvMap.ContainsKey("BACKUP_DIR")) {
        Fail-WithCode -Message "BACKUP_DIR missing in env" -Code 13
    }
    if (-not $EnvMap.ContainsKey("MYSQL_ROOT_PASSWORD")) {
        Fail-WithCode -Message "MYSQL_ROOT_PASSWORD missing for backup" -Code 13
    }
    $backupRoot = $EnvMap["BACKUP_DIR"]
    $pwd = $EnvMap["MYSQL_ROOT_PASSWORD"]
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $dest = Join-Path $backupRoot $stamp
    New-Item -ItemType Directory -Path $dest -Force | Out-Null

    $sqlFile = Join-Path $dest "mysql_all.sql"
    & docker compose @ComposeArgs exec -T mysql mysqldump "-uroot" "-p$pwd" "--databases" "document_db" "document_shared_db" | Set-Content -Path $sqlFile -Encoding UTF8
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "mysqldump failed" -Code 13
    }
    Write-Log "Database backup done: $sqlFile"

    foreach ($i in 1..6) {
        $src = $EnvMap["DISK${i}_HOST_PATH"]
        if (-not (Test-Path $src)) {
            Write-Log "Skip disk$i, path missing: $src"
            continue
        }
        $zip = Join-Path $dest "disk$i.zip"
        if (Test-Path $zip) {
            Remove-Item $zip -Force
        }
        $items = Get-ChildItem -Path $src -Force -ErrorAction SilentlyContinue
        if ($null -eq $items -or $items.Count -eq 0) {
            Set-Content -Path (Join-Path $dest "disk$i.empty.txt") -Value "empty" -Encoding UTF8
            Write-Log "disk$i is empty, created marker file"
            continue
        }
        Compress-Archive -Path (Join-Path $src "*") -DestinationPath $zip -CompressionLevel Optimal -Force
        Write-Log "Disk backup done: $zip"
    }
}

try {
    Write-Log "Action: $Action"
    Write-Log "Env file: $EnvFile"
    Write-Log "Log file: $logFile"
    Write-Log ""

    if ($Action -in @("help", "--help", "-h")) {
        Write-Host "Usage: deploy-oneclick.ps1 -Action deploy|health|audit|backup [-EnvFile path]"
        exit 0
    }

    $envMap = Load-EnvFile -Path $EnvFile
    Validate-DiskPaths -EnvMap $envMap -EnvPath $EnvFile

    & docker info | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Fail-WithCode -Message "Docker daemon is unavailable. Start Docker Desktop and retry." -Code 3
    }

    Ensure-DiskDirectories -EnvMap $envMap
    Write-OverrideFile -EnvMap $envMap

    $composeArgs = Get-ComposeArgs -EnvMap $envMap
    $skipPull = To-Bool -Value ($envMap["SKIP_PULL"]) -Default $false
    $deployBuild = To-Bool -Value ($envMap["DEPLOY_BUILD"]) -Default $true
    $runInit = To-Bool -Value ($envMap["RUN_INIT_DATA"]) -Default $true

    switch ($Action.ToLowerInvariant()) {
        "deploy" {
            if (-not $skipPull) {
                Write-Log "Pulling images..."
                Invoke-Compose -ComposeArgs $composeArgs -CommandArgs @("pull")
            } else {
                Write-Log "SKIP_PULL=true, skip docker compose pull"
            }

            if ($deployBuild) {
                Invoke-ServiceBuilds -EnvMap $envMap
            }
            $upArgs = @("up", "-d", "--no-build")
            Write-Log "Starting stack..."
            Invoke-Compose -ComposeArgs $composeArgs -CommandArgs $upArgs

            if ($runInit) {
                Write-Log "Initializing shared-service data..."
                Invoke-Compose -ComposeArgs $composeArgs -CommandArgs @("exec", "-T", "shared-service", "python", "-m", "app.init_data")
                Write-Log "Initializing document-service data..."
                Invoke-Compose -ComposeArgs $composeArgs -CommandArgs @("exec", "-T", "document-service", "python", "-m", "app.init_data")
            }

            Write-Log "Running health checks..."
            Invoke-HealthCheck -EnvMap $envMap
            Write-Log "Deployment completed"
        }
        "health" {
            Invoke-HealthCheck -EnvMap $envMap
            Write-Log "Health checks passed"
        }
        "audit" {
            Invoke-Audit -EnvMap $envMap -ComposeArgs $composeArgs
            Write-Log "Policy audit passed"
        }
        "backup" {
            Invoke-Backup -EnvMap $envMap -ComposeArgs $composeArgs
            Write-Log "Backup completed"
        }
        default {
            Fail-WithCode -Message "Unsupported action: $Action" -Code 1
        }
    }

    Write-Log ""
    Write-Log "Execution log saved: $logFile"
    exit 0
}
catch {
    $msg = $_.Exception.Message
    if ($msg -match "^EXIT_CODE:(\d+)$") {
        $exitCode = [int]$Matches[1]
        Write-Log ""
        Write-Log "Execution log saved: $logFile"
        exit $exitCode
    }
    Write-Log "Unhandled error: $msg" "ERROR"
    Write-Log "Execution log saved: $logFile"
    exit 99
}
