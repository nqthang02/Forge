# Cài và bật CVAT local bằng Docker (thay cho CVAT online). Chạy từ gốc repo:
#   powershell -ExecutionPolicy Bypass -File cvat/local/setup-cvat-local.ps1
# Lần sau chỉ cần bật Docker Desktop rồi chạy lại script này (nó bỏ qua bước đã làm).
param(
    [string]$Version = "v2.82.0",                                  # trùng bản đang dùng trong nhóm
    [string]$Dir = (Join-Path (Split-Path (Get-Location) -Parent) "cvat-local")  # NGOÀI repo M26
)
$ErrorActionPreference = "Stop"

# 1. Docker phải đang chạy
docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "[LỖI] Docker chưa chạy - mở Docker Desktop rồi chạy lại." -ForegroundColor Red; exit 1 }

# 2. Đã có CVAT đang chạy ở cổng 8080 thì dùng luôn
try {
    $about = Invoke-RestMethod -Uri "http://localhost:8080/api/server/about" -TimeoutSec 5
    Write-Host "CVAT $($about.version) đã chạy ở http://localhost:8080 - không cài thêm." -ForegroundColor Green
    exit 0
} catch { }

# 3. Đã có container cvat_* (bản cài cũ) nhưng đang tắt → bật lại, không clone mới
$old = docker ps -a --filter "name=^cvat_server$" --format "{{.Label `"com.docker.compose.project.working_dir`"}}"
if ($old) {
    Write-Host "Có bản cài CVAT cũ ở $old - bật lại."
    Push-Location $old; docker compose up -d; Pop-Location
} else {
    if (-not (Test-Path $Dir)) {
        git clone --depth 1 --branch $Version https://github.com/cvat-ai/cvat.git $Dir
    }
    Push-Location $Dir; docker compose up -d; Pop-Location   # lần đầu tải vài GB image
}

# 4. Chờ server sẵn sàng (tối đa ~5 phút)
for ($i = 0; $i -lt 60; $i++) {
    try { $about = Invoke-RestMethod -Uri "http://localhost:8080/api/server/about" -TimeoutSec 5; break } catch { Start-Sleep 5 }
}
if (-not $about) { Write-Host "[LỖI] CVAT chưa lên sau 5 phút - xem: docker logs cvat_server" -ForegroundColor Red; exit 1 }
Write-Host "CVAT $($about.version) chạy ở http://localhost:8080" -ForegroundColor Green

# 5. Lần đầu: tạo tài khoản admin (gõ tên + mật khẩu khi được hỏi)
$n = docker exec cvat_db psql -U root -d cvat -tAc "select count(*) from auth_user where is_superuser"
if ([int]$n -eq 0) {
    Write-Host "Tạo tài khoản admin CVAT:"
    docker exec -it cvat_server bash -ic "python3 ~/manage.py createsuperuser"
}
Write-Host "Xong. Trong .env đặt ALLOW_INSECURE_CVAT=1, rồi vào web M26 → Cài đặt → Kết nối CVAT → chọn http://localhost:8080 → Đăng nhập."
