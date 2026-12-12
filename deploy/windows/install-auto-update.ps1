<#
  Đăng ký (hoặc gỡ) tác vụ Task Scheduler "LabelForge-AutoUpdate" trên máy host Windows.

  Cài:  powershell -ExecutionPolicy Bypass -File deploy\windows\install-auto-update.ps1
  Đổi chu kỳ (phút):            ... -IntervalMinutes 5
  Gỡ:   powershell -ExecutionPolicy Bypass -File deploy\windows\install-auto-update.ps1 -Uninstall

  Tác vụ chạy dưới tài khoản Windows hiện tại (dùng được git credential đã lưu), khi đã đăng nhập,
  mỗi IntervalMinutes phút và ngay khi đăng nhập (để backend tự lên lại sau khi khởi động máy).
#>
[CmdletBinding()]
param(
    [int]$IntervalMinutes = 2,
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$TaskName = 'LabelForge-AutoUpdate'

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Đã gỡ tác vụ $TaskName. Backend đang chạy (nếu có) vẫn giữ nguyên;"
    Write-Host 'muốn tắt: taskkill /PID (Get-Content deploy\state\backend.pid) /T /F'
    exit 0
}

$vbs = Join-Path $PSScriptRoot 'run-hidden.vbs'
if (-not (Test-Path $vbs)) { throw "Không thấy $vbs" }

$action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbs`"" -WorkingDirectory $PSScriptRoot
$repeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) `
    -RepetitionDuration (New-TimeSpan -Days 3650)
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($repeat, $atLogon) `
    -Settings $settings -Principal $principal -Force `
    -Description 'LabelForge: tự git pull nhánh main, build frontend, restart backend khi có code mới.' | Out-Null

Write-Host "Đã cài tác vụ $TaskName, chạy mỗi $IntervalMinutes phút."
Write-Host 'Chạy thử ngay một lần (cửa sổ này sẽ in log):'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'auto-update.ps1')
Write-Host ''
Write-Host 'Log: deploy\state\auto-update.log   |   Log backend: deploy\state\backend.log, backend.err.log'
