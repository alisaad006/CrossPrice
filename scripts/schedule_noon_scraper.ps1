<#
Registers (or removes) the Windows scheduled task that scrapes Noon every day at 07:00.
Noon refuses headless Chrome, so this step runs on Windows with your real Chrome;
Airflow waits for its Bronze file (task wait_noon_bronze) and does the rest.

    .\scripts\schedule_noon_scraper.ps1            # create / update (daily 07:00)
    .\scripts\schedule_noon_scraper.ps1 -At 06:30  # another time (keep it before 07:30)
    .\scripts\schedule_noon_scraper.ps1 -Remove    # delete the task
    Start-ScheduledTask "CrossPrice Noon scraper"  # run it now

Runs only while you are signed in (Chrome opens a window). If the PC is off or asleep
at 07:00, it runs as soon as you sign in; Airflow waits until about 09:30.
#>
param([string]$At = "07:00", [switch]$Remove)

$Name = "CrossPrice Noon scraper"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$Name'." -ForegroundColor Yellow
    return
}

$Root = Split-Path $PSScriptRoot -Parent
$Python = (Get-Command python -ErrorAction Stop).Source
$Script = Join-Path $Root "scripts\run_noon_task.ps1"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File `"$Script`"" `
    -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At $At
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings `
    -Description "CrossPrice: scrape Noon and upload to Bronze (Airflow does the rest)" -Force | Out-Null
[Environment]::SetEnvironmentVariable("CROSSPRICE_PYTHON", $Python, "User")
Write-Host "Scheduled '$Name' daily at $At (python: $Python)." -ForegroundColor Green
Write-Host "Run it now with: Start-ScheduledTask '$Name'   Log: debug\noon_task.log"
