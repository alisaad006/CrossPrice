<#
Registers (or removes) the Windows scheduled task that publishes today's prices to the WhatsApp bot.
Runs every day at 10:00, after the pipeline (Airflow at 07:30 usually ends before 09:45).
If the PC is off at 10:00 it runs as soon as you sign in. While the PC stays off, the bot keeps
answering with the last prices it got and says which day they are from.

    .\scripts\schedule_bot_update.ps1            # create / update (daily 10:00)
    .\scripts\schedule_bot_update.ps1 -At 11:30  # another time
    .\scripts\schedule_bot_update.ps1 -Remove    # delete the task
Log: debug\bot_deploy.log (ignored by git)
#>
param([string]$At = "10:00", [switch]$Remove)
$Name = "CrossPrice WhatsApp bot update"
$Root = Split-Path $PSScriptRoot -Parent

if ($Remove) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$Name'"
    exit 0
}

$Log = Join-Path $Root "debug\bot_deploy.log"
$Cmd = "Set-Location '$Root'; & '.\scripts\deploy_bot.ps1' *>> '$Log'"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"$Cmd`""
$Trigger = New-ScheduledTaskTrigger -Daily -At $At
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings `
    -Description "CrossPrice: publish today's prices to the WhatsApp bot on Vercel" -Force | Out-Null
Write-Host "Scheduled '$Name' every day at $At (log: $Log)"
