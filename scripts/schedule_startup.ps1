<#
Registers (or removes) the Windows scheduled task that starts CrossPrice when you sign in.
Run once from the project folder, in PowerShell:
    .\scripts\schedule_startup.ps1            # register
    .\scripts\schedule_startup.ps1 -Remove    # delete the task
    Start-ScheduledTask "CrossPrice startup"  # run it now (to test)
If Windows answers "Access is denied", open PowerShell as Administrator and run it again.
What it runs: scripts\run_startup.ps1 (log: debug\startup.log).
#>
param([switch]$Remove)

$Name = "CrossPrice startup"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$Name'." -ForegroundColor Yellow
    return
}

$Root = Split-Path $PSScriptRoot -Parent
$Script = Join-Path $Root "scripts\run_startup.ps1"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Script`"" -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$Trigger.Delay = "PT30S"                                   # let Windows finish signing in first
$Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 15) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings `
    -Description "CrossPrice: start Docker Desktop and the project (docker compose up -d) at sign-in" -Force | Out-Null
Write-Host "Scheduled '$Name' at every sign-in." -ForegroundColor Green
Write-Host "Test it now:  Start-ScheduledTask '$Name'   then read debug\startup.log"
