<#
  LabelForge - tự cập nhật máy host khi nhánh main có code mới.

  Chạy định kỳ bởi Task Scheduler (xem install-auto-update.ps1). Mỗi lần chạy:
    1. git fetch origin main. Không có commit mới -> chỉ đảm bảo backend đang chạy rồi thoát.
    2. Có commit mới -> git merge --ff-only, rồi chỉ làm phần cần thiết theo file đã đổi:
         - backend/requirements.txt đổi  -> pip install -r
         - pipeline/pyproject.toml đổi   -> pip install -e pipeline[ai]
         - frontend/ đổi                 -> (npm ci nếu lock đổi) + build ra thư mục tạm rồi đổi chỗ với dist
         - backend/ hoặc pipeline/ đổi   -> khởi động lại uvicorn
    3. Kiểm tra http://127.0.0.1:8000/health. Hỏng -> quay về commit cũ + dist cũ, chạy lại backend.

  Không ngắt batch đang chạy AI: nếu bản mới cần restart backend mà đang có batch chạy
  (backend ghi file deploy/state/running/batch-<id>.running), script hoãn sang lượt sau.
  Chờ quá MaxWaitMinutes (mặc định 60) thì vẫn cập nhật, phòng batch bị treo.

  Caddy và cloudflared KHÔNG bị đụng tới, nên link tunnel giữ nguyên.
  Backend (uvicorn) do script này quản lý: chạy ẩn, PID lưu ở deploy/state/backend.pid,
  log ở deploy/state/backend.log. Đừng chạy uvicorn tay song song (trùng cổng 8000).

  Chạy tay để thử:   powershell -ExecutionPolicy Bypass -File deploy\windows\auto-update.ps1
  Ép build + restart: thêm  -Force
#>
[CmdletBinding()]
param(
    [string]$Branch = 'main',
    [string]$BackendHost = '127.0.0.1',
    [int]$BackendPort = 8000,
    [int]$HealthTimeoutSec = 90,
    [int]$MaxWaitMinutes = 60,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$RepoDir   = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$StateDir  = Join-Path $RepoDir 'deploy\state'
$LogFile   = Join-Path $StateDir 'auto-update.log'
$LockFile  = Join-Path $StateDir 'auto-update.lock'
$PidFile   = Join-Path $StateDir 'backend.pid'
$BackendLog = Join-Path $StateDir 'backend.log'
$BackendErr = Join-Path $StateDir 'backend.err.log'
$Python    = Join-Path $RepoDir 'backend\.venv\Scripts\python.exe'
$Frontend  = Join-Path $RepoDir 'frontend'
$HealthUrl = "http://${BackendHost}:${BackendPort}/health"
$RunningDir = Join-Path $StateDir 'running'      # backend ghi batch-<id>.running khi đang chạy AI
$WaitFile  = Join-Path $StateDir 'waiting-since.txt'

New-Item -ItemType Directory -Force -Path $StateDir | Out-Null

function Log([string]$msg) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

# Giữ log gọn: quá 2 MB thì cắt còn 2000 dòng cuối.
if ((Test-Path $LogFile) -and (Get-Item $LogFile).Length -gt 2MB) {
    $tail = Get-Content $LogFile -Tail 2000
    Set-Content -Path $LogFile -Value $tail -Encoding UTF8
}

function Run([string]$exe, [string[]]$argList, [string]$cwd = $RepoDir) {
    Push-Location $cwd
    # PowerShell 5.1 coi dòng stderr của lệnh ngoài là lỗi khi ErrorActionPreference=Stop
    # (git/npm in tiến trình ra stderr), nên tạm hạ xuống Continue và chỉ xét exit code.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = & $exe @argList 2>&1 | Out-String
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $prev; Pop-Location }
    if ($code -ne 0) { throw "Lệnh lỗi ($code): $exe $($argList -join ' ')`n$out" }
    return $out.Trim()
}
function Git([string[]]$a) { Run 'git.exe' $a }

function Test-Health {
    try {
        $r = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Wait-Health {
    $deadline = (Get-Date).AddSeconds($HealthTimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-Health) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Stop-Backend {
    if (Test-Path $PidFile) {
        $procId = (Get-Content $PidFile -Raw).Trim()
        if ($procId) {
            # /T: dừng cả tiến trình con (uvicorn worker). Bỏ qua lỗi nếu đã tắt: PS 5.1 coi stderr của
            # taskkill ("process not found") là lỗi dừng script khi ErrorActionPreference=Stop → tạm hạ xuống.
            $prev = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            try { & taskkill.exe /PID $procId /T /F 2>&1 | Out-Null } finally { $ErrorActionPreference = $prev }
            Log "Đã dừng backend (PID $procId)."
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
    # Còn tiến trình khác giữ cổng (vd. uvicorn chạy tay)? Báo để người vận hành biết.
    $holder = Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($holder) {
        Start-Sleep -Seconds 2
        $holder = Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($holder) {
            throw "Cổng $BackendPort đang bị tiến trình PID $($holder.OwningProcess) giữ (có thể là uvicorn chạy tay). Hãy tắt nó rồi để script quản lý backend."
        }
    }
}

function Get-RunningBatches {
    if (-not (Test-Path $RunningDir)) { return 0 }
    return @(Get-ChildItem -Path $RunningDir -Filter '*.running' -ErrorAction SilentlyContinue).Count
}

function Start-Backend {
    if (-not (Test-Path $Python)) { throw "Không thấy $Python. Làm Bước 2 trong docs/noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md trước." }
    # Backend mới chưa chạy batch nào: dọn đánh dấu cũ (vd. sót lại khi máy tắt đột ngột).
    New-Item -ItemType Directory -Force -Path $RunningDir | Out-Null
    Get-ChildItem -Path $RunningDir -Filter '*.running' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
    # Tạo tiến trình qua WMI (Win32_Process.Create), KHÔNG dùng Start-Process: Task Scheduler gom tiến trình con
    # của tác vụ vào 1 job và tắt hết khi tác vụ kết thúc → uvicorn chết ~1 phút sau mỗi lần cập nhật.
    # Tiến trình do WMI tạo nằm ngoài job đó nên sống tiếp. cmd /c để đặt M26_RUNNING_DIR + ghi log.
    $cmdLine = "cmd.exe /c set ""M26_RUNNING_DIR=$RunningDir"" && ""$Python"" -m uvicorn app.main:app " +
               "--host $BackendHost --port $BackendPort > ""$BackendLog"" 2> ""$BackendErr"""
    $si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = $cmdLine; CurrentDirectory = (Join-Path $RepoDir 'backend'); ProcessStartupInformation = $si }
    if ($r.ReturnValue -ne 0) { throw "Không chạy được backend (Win32_Process.Create trả $($r.ReturnValue))" }
    Set-Content -Path $PidFile -Value $r.ProcessId   # PID của cmd.exe; taskkill /T dừng luôn uvicorn bên dưới
    Log "Đã chạy backend (PID $($r.ProcessId)), chờ $HealthUrl ..."
    return (Wait-Health)
}

function Restart-Backend { Stop-Backend; return (Start-Backend) }

function Build-Frontend([bool]$needCi) {
    if ($needCi -or -not (Test-Path (Join-Path $Frontend 'node_modules'))) {
        Log 'npm ci ...'
        Run 'npm.cmd' @('ci', '--no-audit', '--no-fund') $Frontend | Out-Null
    }
    Log 'Build frontend (tsc + vite) ra dist-new ...'
    Run 'npx.cmd' @('tsc') $Frontend | Out-Null
    Run 'npx.cmd' @('vite', 'build', '--outDir', 'dist-new', '--emptyOutDir') $Frontend | Out-Null
    # Chỉ đổi chỗ khi build xong hẳn, nên Caddy không bao giờ phục vụ thư mục dở dang.
    $dist = Join-Path $Frontend 'dist'
    $old  = Join-Path $Frontend 'dist-old'
    if (Test-Path $old) { Remove-Item $old -Recurse -Force }
    if (Test-Path $dist) { Rename-Item $dist 'dist-old' }
    Rename-Item (Join-Path $Frontend 'dist-new') 'dist'
    Log 'Frontend mới đã lên (bản cũ giữ ở frontend/dist-old).'
}

function Restore-OldFrontend {
    $dist = Join-Path $Frontend 'dist'
    $old  = Join-Path $Frontend 'dist-old'
    if (Test-Path $old) {
        if (Test-Path $dist) { Remove-Item $dist -Recurse -Force }
        Rename-Item $old 'dist'
        Log 'Đã trả lại frontend cũ.'
    }
}

# ---------- Khóa: tránh 2 lần chạy chồng nhau ----------
if (Test-Path $LockFile) {
    $age = (Get-Date) - (Get-Item $LockFile).LastWriteTime
    if ($age.TotalMinutes -lt 30) { exit 0 }   # lần trước còn đang chạy
    Log 'Khóa cũ quá 30 phút, bỏ qua và chạy tiếp.'
}
Set-Content -Path $LockFile -Value $PID

try {
    $current = Git @('rev-parse', '--abbrev-ref', 'HEAD')
    if ($current -ne $Branch) { throw "Máy host đang ở nhánh '$current', không phải '$Branch'. Chạy: git checkout $Branch" }

    # Có file tracked bị sửa tay trên host -> không tự pull để khỏi đè mất.
    $dirty = Git @('status', '--porcelain', '--untracked-files=no')
    if ($dirty) { throw "Có thay đổi chưa commit trên host, tạm không tự cập nhật:`n$dirty" }

    Git @('fetch', '--quiet', 'origin', $Branch) | Out-Null
    $old = Git @('rev-parse', 'HEAD')
    $new = Git @('rev-parse', "origin/$Branch")

    $failedFile = Join-Path $StateDir 'failed-commit.txt'
    $failed = if (Test-Path $failedFile) { (Get-Content $failedFile -Raw).Trim() } else { '' }
    $skip = ($old -eq $new) -or ($new -eq $failed)

    if ($skip -and -not $Force) {
        if ($new -eq $failed -and $old -ne $new) {
            # Commit này đã thử và lỗi; chờ main có commit mới (hoặc chạy tay với -Force).
            Write-Host "Bỏ qua $($new.Substring(0,7)) vì lần trước cập nhật lỗi."
        }
        # Không có gì mới: chỉ đảm bảo backend còn sống (vd. sau khi khởi động lại máy).
        if (-not (Test-Health)) {
            Log 'Backend không phản hồi, khởi động lại ...'
            if (-not (Restart-Backend)) { Log "CẢNH BÁO: backend vẫn không lên. Xem $BackendErr" }
            else { Log 'Backend đã lên lại.' }
        }
        exit 0
    }

    $changed = @()
    if ($old -ne $new) { $changed = (Git @('diff', '--name-only', $old, $new)) -split "`r?`n" | Where-Object { $_ } }
    $has = { param($pattern) [bool]($changed | Where-Object { $_ -like $pattern }) }

    $frontendChanged = $Force -or (& $has 'frontend/*')
    $backendChanged  = $Force -or (& $has 'backend/*') -or (& $has 'pipeline/*')
    $frontendBuilt = $false

    # Bản mới cần restart backend mà đang có batch chạy AI -> hoãn, không pull gì cả.
    $running = Get-RunningBatches
    if ($backendChanged -and $running -gt 0 -and -not $Force) {
        if (-not (Test-Path $WaitFile)) {
            Set-Content -Path $WaitFile -Value (Get-Date -Format o)
            Log "Có code mới $($new.Substring(0,7)) nhưng đang có $running batch chạy AI, chờ chạy xong rồi mới cập nhật."
        }
        $since = [datetime]::Parse((Get-Content $WaitFile -Raw).Trim())
        if (((Get-Date) - $since).TotalMinutes -lt $MaxWaitMinutes) { exit 0 }
        Log "Đã chờ quá $MaxWaitMinutes phút mà vẫn còn $running batch chạy, cập nhật luôn (batch đó sẽ báo server_restarted, bấm Chạy AI lại)."
    }
    Remove-Item $WaitFile -Force -ErrorAction SilentlyContinue

    Log "Có code mới: $($old.Substring(0,7)) -> $($new.Substring(0,7))"
    Git @('merge', '--ff-only', '--quiet', "origin/$Branch") | Out-Null

    try {
        if (& $has 'backend/requirements.txt') {
            Log 'pip install -r backend/requirements.txt ...'
            Run $Python @('-m', 'pip', 'install', '-q', '-r', 'backend\requirements.txt') | Out-Null
        }
        if (& $has 'pipeline/pyproject.toml') {
            Log 'pip install -e pipeline[ai] ...'
            Run $Python @('-m', 'pip', 'install', '-q', '-e', 'pipeline[ai]') | Out-Null
        }
        if ($frontendChanged) {
            Build-Frontend ((& $has 'frontend/package-lock.json') -or (& $has 'frontend/package.json'))
            $frontendBuilt = $true
        }
        if ($backendChanged) {
            if (-not (Restart-Backend)) { throw "Backend không qua được $HealthUrl sau khi cập nhật. Xem $BackendErr" }
        } elseif (-not (Test-Health)) {
            if (-not (Restart-Backend)) { throw "Backend không lên. Xem $BackendErr" }
        }
        Remove-Item $failedFile -Force -ErrorAction SilentlyContinue
        Log "Cập nhật xong, đang chạy $($new.Substring(0,7))."
    } catch {
        Log "LỖI khi cập nhật: $($_.Exception.Message)"
        Log "Quay về bản cũ $($old.Substring(0,7)) ..."
        Git @('reset', '--hard', '--quiet', $old) | Out-Null
        if ($frontendBuilt) { Restore-OldFrontend }
        if (Restart-Backend) { Log 'Đã quay về bản cũ, backend chạy bình thường.' }
        else { Log "CẢNH BÁO: quay về bản cũ nhưng backend vẫn không lên. Xem $BackendErr" }
        # Ghi lại commit lỗi để lần sau không thử lại liên tục mỗi 2 phút.
        Set-Content -Path $failedFile -Value $new
        exit 1
    }
}
catch {
    Log "LỖI: $($_.Exception.Message)"
    exit 1
}
finally {
    Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
}
