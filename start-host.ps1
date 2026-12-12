# Bật toàn bộ hệ thống M26 trên máy host và mở ra Internet bằng Cloudflare Quick Tunnel.
#   powershell -ExecutionPolicy Bypass -File start-host.ps1            # web + CVAT local
#   powershell -ExecutionPolicy Bypass -File start-host.ps1 -NoCvat    # chỉ web (dùng cvat.edufun.ai / app.cvat.ai)
#
#   -NewLinks : bỏ tunnel đang chạy, xin link mới (mặc định: tunnel còn sống thì DÙNG LẠI, link không đổi)
#
# Mỗi Quick Tunnel mới ra một link MỚI. Script tự:
#   1. dùng lại tunnel đang chạy hoặc mở tunnel mới cho web (Caddy :8088) và cho CVAT (:8080);
#   2. CVAT_HOST khác link CVAT → khởi động lại CVAT (tự tìm thư mục + tên project Docker của CVAT đang có);
#   3. ghi CORS_ORIGINS và CVAT_PUBLIC_URL vào .env;
#   4. khởi động lại Backend (lúc khởi động Backend tự đổi link CVAT cũ trong DB → người dùng không phải nối lại);
#   5. bật Caddy nếu chưa chạy, in hai link để gửi nhóm.
# Dừng tất cả: đóng các cửa sổ "M26 ..." hoặc chạy lại với -Stop.

param([switch]$NoCvat, [switch]$Stop, [switch]$NewLinks)
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$EnvFile = Join-Path $Root ".env"
$LogDir = Join-Path $Root "data\host-logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null

function Write-Step($msg) { Write-Host "`n== $msg" -ForegroundColor Cyan }

function Get-TunnelProcs($port) {
    Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" |
        Where-Object { $_.CommandLine -match "localhost:$port(\D|$)" }
}

function Stop-Tunnels($ports = @(8088, 8080)) {
    foreach ($port in $ports) {
        Get-TunnelProcs $port | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
}

function Get-RunningTunnel($port) {
    # Tunnel đang chạy (do script hoặc bạn tự mở) → hỏi link qua cổng metrics của chính tiến trình đó (/quicktunnel).
    foreach ($proc in Get-TunnelProcs $port) {
        $mports = Get-NetTCPConnection -OwningProcess $proc.ProcessId -State Listen -ErrorAction SilentlyContinue |
            Where-Object { $_.LocalAddress -eq "127.0.0.1" } | Select-Object -ExpandProperty LocalPort
        foreach ($mp in $mports) {
            try {
                $h = (Invoke-RestMethod "http://127.0.0.1:$mp/quicktunnel" -TimeoutSec 3).hostname
                if ($h) {
                    $url = "https://$h"
                    try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 10 -Method Head | Out-Null; return $url }
                    catch { if ($_.Exception.Response) { return $url } }  # có trả lời HTTP (kể cả 404) = tunnel sống
                }
            } catch { }
        }
    }
    return $null
}

function Stop-Port($port) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
}

function Test-Port($port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

function Start-Tunnel($name, $port) {
    if (-not $NewLinks) {
        $old = Get-RunningTunnel $port
        if ($old) { Write-Host "  Dùng lại tunnel đang chạy (link không đổi)"; return $old }
    }
    Stop-Tunnels @($port)
    # Quick Tunnel đôi khi trả 429 (Cloudflare giới hạn số lần tạo) → thử lại vài lần.
    for ($try = 1; $try -le 5; $try++) {
        $log = Join-Path $LogDir "tunnel-$name.log"
        if (Test-Path $log) { Remove-Item $log -Force }
        $p = Start-Process cloudflared -ArgumentList "tunnel", "--url", "http://localhost:$port" `
            -RedirectStandardError $log -WindowStyle Hidden -PassThru
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep 1
            $text = if (Test-Path $log) { Get-Content $log -Raw } else { "" }
            $m = [regex]::Match($text, "https://[a-z0-9-]+\.trycloudflare\.com")
            if ($m.Success) { return $m.Value }
            if ($p.HasExited) { break }
        }
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        $wait = 30 * $try
        Write-Host "  Tunnel $name chưa tạo được (thường do 429). Thử lại sau $wait giây... (log: $log)" -ForegroundColor Yellow
        Start-Sleep $wait
    }
    throw "Không mở được tunnel $name sau 5 lần – xem $LogDir\tunnel-$name.log"
}

function Set-EnvValue($key, $value) {
    # Sửa đúng một dòng KEY=... trong .env (thêm nếu chưa có), giữ nguyên các dòng khác, ghi UTF-8 không BOM.
    $lines = [System.IO.File]::ReadAllLines($EnvFile)
    $found = $false
    $out = foreach ($l in $lines) {
        if ($l -match "^\s*$key=") { $found = $true; "$key=$value" } else { $l }
    }
    if (-not $found) { $out = @($out) + "$key=$value" }
    [System.IO.File]::WriteAllLines($EnvFile, [string[]]$out, (New-Object System.Text.UTF8Encoding $false))
}

function Start-Window($title, $dir, $command) {
    $cmd = "`$Host.UI.RawUI.WindowTitle = '$title'; Set-Location '$dir'; $command"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $cmd | Out-Null
}

if ($Stop) {
    Write-Step "Dừng tunnel, Backend (:8000), Caddy (:8088)"
    Stop-Tunnels; Stop-Port 8000; Stop-Port 8088
    Write-Host "Đã dừng. CVAT (Docker) vẫn chạy – tắt bằng Docker Desktop nếu cần."
    return
}

if (-not (Test-Path $EnvFile)) { throw "Chưa có .env ở $Root – xem hướng dẫn Bước 3" }
foreach ($tool in "cloudflared", "caddy") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Chưa cài $tool" }
}
if (-not (Test-Path (Join-Path $Root "frontend\dist\index.html"))) {
    throw "Chưa build frontend: cd frontend; npm ci; npm run build"
}

# ---------------------------------------------------------------- CVAT local
$cvatUrl = ""
if (-not $NoCvat) {
    Write-Step "Kiểm tra Docker và CVAT"
    docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw "Docker chưa chạy – mở Docker Desktop, đợi 'Engine running' rồi chạy lại" }
    $labels = docker inspect cvat_server --format "{{json .Config.Labels}}" 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $labels) {
        throw "Không thấy container cvat_server – cài CVAT (cvat/local/README.md) hoặc chạy với -NoCvat"
    }
    $lab = $labels | ConvertFrom-Json
    $cvatDir = $lab.'com.docker.compose.project.working_dir'
    $cvatProject = $lab.'com.docker.compose.project'
    $cvatFiles = ($lab.'com.docker.compose.project.config_files' -split ",") | Where-Object { $_ }
    Write-Host "  CVAT: thư mục $cvatDir, project Docker '$cvatProject'"

    Write-Step "Mở tunnel cho CVAT (:8080)"
    $cvatUrl = Start-Tunnel "cvat" 8080
    Write-Host "  $cvatUrl" -ForegroundColor Green

    $env:CVAT_HOST = ([uri]$cvatUrl).Host
    $current = docker exec traefik printenv CVAT_HOST 2>$null
    if ($current -eq $env:CVAT_HOST) {
        Write-Host "`n== CVAT đã dùng đúng CVAT_HOST=$current – không cần khởi động lại"
    } else {
        Write-Step "Khởi động lại CVAT với CVAT_HOST mới ($current → $env:CVAT_HOST)"
        $fileArgs = foreach ($f in $cvatFiles) { "-f"; $f }
        Push-Location $cvatDir
        try { docker compose -p $cvatProject @fileArgs up -d } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { throw "docker compose up lỗi – xem thông báo phía trên" }
    }
    $trusted = docker exec traefik printenv TRAEFIK_ENTRYPOINTS_web_FORWARDEDHEADERS_TRUSTEDIPS 2>$null
    if (-not $trusted) {
        Write-Host "  CẢNH BÁO: Traefik chưa tin header của tunnel → CVAT sẽ báo 403 khi logout / ghi log sự kiện." -ForegroundColor Yellow
        Write-Host "  Thêm TRAEFIK_ENTRYPOINTS_web_FORWARDEDHEADERS_TRUSTEDIPS vào docker-compose.override.yml của CVAT." -ForegroundColor Yellow
    }
}

# ---------------------------------------------------------------- Web
Write-Step "Mở tunnel cho web (:8088)"
$webUrl = Start-Tunnel "web" 8088
Write-Host "  $webUrl" -ForegroundColor Green

Write-Step "Ghi link mới vào .env"
Set-EnvValue "CORS_ORIGINS" $webUrl
Set-EnvValue "CVAT_PUBLIC_URL" $cvatUrl
Write-Host "  CORS_ORIGINS=$webUrl"
Write-Host "  CVAT_PUBLIC_URL=$cvatUrl"

Write-Step "Khởi động lại Backend (:8000)"
Stop-Port 8000
Start-Sleep 1
Start-Window "M26 backend" (Join-Path $Root "backend") `
    ".\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

if (Test-Port 8088) {
    Write-Host "`n== Caddy đã chạy ở :8088 – giữ nguyên"
} else {
    Write-Step "Bật Caddy (:8088)"
    Start-Window "M26 caddy" $Root "caddy run --config Caddyfile"
}

Write-Step "Chờ Backend sẵn sàng"
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep 2
    try { $h = Invoke-RestMethod "http://localhost:8088/api/health" -TimeoutSec 3; $ok = $true; break } catch { }
}
if (-not $ok) { throw "Backend chưa lên sau 3 phút – xem cửa sổ 'M26 backend'" }

Write-Host ""
Write-Host "==================== XONG ====================" -ForegroundColor Green
Write-Host " Web M26 : $webUrl"
if ($cvatUrl) { Write-Host " CVAT    : $cvatUrl" }
Write-Host " Link nào mới tạo thì gửi lại cho nhóm (link cũ của nó không còn dùng được)."
Write-Host " Người đã nối CVAT local trước đây: Backend tự chuyển sang link mới, không cần nối lại."
Write-Host " Tunnel chạy nền (log: data\host-logs). Dừng hết: start-host.ps1 -Stop"
Write-Host "=============================================="
