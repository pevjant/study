$ErrorActionPreference = 'Stop'
$dir = 'C:\Users\me\coding-experts-20261104'
$python = 'C:\Users\me\Workspace\Strata\.venv\Scripts\python.exe'
$script = Join-Path $dir 'coding_experiment.py'
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
& $python $script --self-test
if ($LASTEXITCODE -ne 0) { throw 'Remote self-check failed' }
& $python $script --preflight
if ($LASTEXITCODE -ne 0) { throw 'Production preflight failed' }
foreach ($name in @('Strata-Coder-Download-20261104', 'Strata-Coding-Compare-20261104')) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw "Task already exists: $name" }
}
$when = [DateTimeOffset]::Parse('2026-11-04T00:05:00+09:00').LocalDateTime
if ((Get-Date) -ge $when) { throw 'Scheduled start is no longer in the future' }
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 10)
$downloadArgs = '/d /s /c ""' + $python + '" "' + $script + '" --download > "' + (Join-Path $dir 'download.log') + '" 2>&1"'
$downloadAction = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument $downloadArgs -WorkingDirectory $dir
Register-ScheduledTask -TaskName 'Strata-Coder-Download-20261104' -Action $downloadAction -Principal $principal -Settings $settings | Out-Null
$compareArgs = '/d /s /c ""' + $python + '" "' + $script + '" --experiment > "' + (Join-Path $dir 'experiment.log') + '" 2>&1"'
$compareAction = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument $compareArgs -WorkingDirectory $dir
# The runner bounds operations and restores in finally; a scheduler kill would bypass restoration.
$compareSettings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
$trigger = New-ScheduledTaskTrigger -Once -At $when
Register-ScheduledTask -TaskName 'Strata-Coding-Compare-20261104' -Action $compareAction -Trigger $trigger -Principal $principal -Settings $compareSettings | Out-Null
Start-ScheduledTask -TaskName 'Strata-Coder-Download-20261104'
$tasks = foreach ($name in @('Strata-Coder-Download-20261104', 'Strata-Coding-Compare-20261104')) {
    $task = Get-ScheduledTask -TaskName $name
    $info = Get-ScheduledTaskInfo -TaskName $name
    $nextRun = if ($null -ne $info.NextRunTime) { $info.NextRunTime.ToString('o') } else { $null }
    [pscustomobject]@{Name=$name;State=[string]$task.State;NextRun=$nextRun;LastResult=$info.LastTaskResult;Actions=$task.Actions;Triggers=$task.Triggers;Principal=$task.Principal;Settings=$task.Settings}
}
$tasks | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 (Join-Path $dir 'scheduled-tasks.json')
$tasks | Select-Object Name,State,NextRun,LastResult | ConvertTo-Json
