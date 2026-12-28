# LabelForge - giữ web luôn sống trên máy host (chạy bởi tác vụ "LabelForge-Keepalive": lúc đăng nhập + mỗi 5 phút).
# Cổng 8000 (backend) hoặc 8088 (Caddy) không nghe -> bật lại. Tunnel cố định do dịch vụ Windows "Cloudflared" lo,
# CVAT do Docker (restart=always) lo.
$ErrorActionPreference = 'Continue'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$State = Join-Path $Root 'deploy\state'
$Log = Join-Path $State 'keepalive.log'
function Write-Log($m) { Add-Content -Path $Log -Value ("{0} {1}" -f (Get-Date -Format s), $m) -Encoding utf8 }
function Test-Port($p) { [bool](Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue) }

if (-not (Test-Port 8000)) {
    $py = Join-Path $Root 'backend\.venv\Scripts\python.exe'
    $p = Start-Process $py -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000' `
        -WorkingDirectory (Join-Path $Root 'backend') -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $State 'backend.log') -RedirectStandardError (Join-Path $State 'backend.err.log') -PassThru
    Set-Content -Path (Join-Path $State 'backend.pid') -Value $p.Id
    Write-Log "backend tắt -> đã bật lại (PID $($p.Id))"
}

if (-not (Test-Port 8088)) {
    $caddy = (Get-Command caddy -ErrorAction SilentlyContinue).Source
    if (-not $caddy) {
        $caddy = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter caddy.exe -ErrorAction SilentlyContinue |
            Select-Object -First 1 -ExpandProperty FullName
    }
    if ($caddy) {
        $p = Start-Process $caddy -ArgumentList 'run', '--config', 'Caddyfile', '--adapter', 'caddyfile' -WorkingDirectory $Root `
            -WindowStyle Hidden -RedirectStandardError (Join-Path $State 'caddy.log') -PassThru
        Write-Log "caddy tắt -> đã bật lại (PID $($p.Id))"
    } else { Write-Log "không tìm thấy caddy.exe" }
}
