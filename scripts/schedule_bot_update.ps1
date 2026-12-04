<#
Registers (or removes) the Windows scheduled task that publishes today's prices to the WhatsApp bot.
4 Dec 2026: runs every 2 hours from 09:00 to 23:00 and deploys only when Gold has a newer day
(deploy_bot.ps1 -IfChanged), so the bot gets the new prices soon after the pipeline ends, whenever that is
(the Noon scrape and the laptops branch can finish after 11:00). Before: once at 10:00, often a day behind.
If the PC is off it runs as soon as you sign in. While the PC stays off, the bot keeps answering with the
last prices it got and says which day they are from.

    .\scripts\schedule_bot_update.ps1                  # create / update (every 2 h from 09:00)
    .\scripts\schedule_bot_update.ps1 -EveryHours 1    # every hour
    .\scripts\schedule_bot_update.ps1 -Remove          # delete the task
Log: debug\bot_deploy.log (ignored by git)
#>
param([string]$At = "09:00", [int]$EveryHours = 2, [switch]$Remove)
$Name = "CrossPrice WhatsApp bot update"
$Root = Split-Path $PSScriptRoot -Parent

if ($Remove) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$Name'"
    exit 0
}

$Log = Join-Path $Root "debug\bot_deploy.log"
$Cmd = "Set-Location '$Root'; & '.\scripts\deploy_bot.ps1' -IfChanged *>> '$Log'"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"$Cmd`""
$Trigger = New-ScheduledTaskTrigger -Daily -At $At
$Repeat = New-ScheduledTaskTrigger -Once -At $At -RepetitionInterval (New-TimeSpan -Hours $EveryHours) `
    -RepetitionDuration (New-TimeSpan -Hours 14)
$Trigger.Repetition = $Repeat.Repetition
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings `
    -Description "CrossPrice: publish the newest prices to the WhatsApp bot on Vercel (only when they changed)" -Force | Out-Null
Write-Host "Scheduled '$Name' every $EveryHours h from $At to $([datetime]::Parse($At).AddHours(14).ToString('HH:mm')) (log: $Log)"
