# run-outside.ps1 - runs one of the install scripts outside the Claude app.
#
# Why: the Claude desktop app is a packaged Windows app. A session inside it
# that creates a new folder under %LOCALAPPDATA% (or writes HKCU) gets that
# write redirected into the app's private storage, where Windows and every
# other program cannot see it. An installer run that way installs nothing.
# A scheduled task runs as the user, outside the package, so its writes are real.
#
# This registers a one-off task, runs it, waits for it, prints its log and
# removes the task. Run from a normal PowerShell window it is not needed: call
# the script directly.
#
#   powershell -ExecutionPolicy Bypass -File build\run-outside.ps1 -Script install.ps1 [-ScriptArgs '-Force'] [-TimeoutSec 300]
#
# ASCII only (Windows PowerShell 5.1 reads a BOM-less file as ANSI).

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Script,
    [string]$ScriptArgs = '',
    [int]$TimeoutSec = 300
)

$ErrorActionPreference = 'Stop'
$target = $Script
if (-not (Test-Path $target)) { $target = Join-Path $PSScriptRoot $Script }
if (-not (Test-Path $target)) { throw "no such script: $Script" }
$target = (Resolve-Path $target).Path

$home2 = Join-Path $env:USERPROFILE '.claudehands'
$logs = Join-Path $home2 'logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$base = [IO.Path]::GetFileNameWithoutExtension($target)
$job = Join-Path $logs "outside-$base-$stamp.job.ps1"
$log = Join-Path $logs "outside-$base-$stamp.log"
$done = Join-Path $logs "outside-$base-$stamp.done"

# The job: run the script with its arguments, capture everything, record the exit code.
$q = "'" + $target.Replace("'", "''") + "'"
$lines = @(
    '$ErrorActionPreference = ''Continue''',
    '$code = 1',
    'try {',
    "    & $q $ScriptArgs *> '$log'",
    '    $code = $LASTEXITCODE',
    '    if ($null -eq $code) { $code = 0 }',
    '} catch {',
    "    Add-Content -Path '$log' -Value (`"FAILED: `" + `$_.Exception.Message)",
    '    $code = 1',
    '}',
    "Set-Content -Path '$done' -Value `$code -Encoding ascii"
)
Set-Content -Path $job -Value $lines -Encoding ascii

$taskName = 'Claude Hands Setup'
$action = New-ScheduledTaskAction -Execute 'C:\Windows\System32\conhost.exe' -Argument ("--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$job`"")
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
# -Priority 4 (normal): a task's default, 7, is below normal, and any busy program then starves the job (and the
# program it launches) of the processor for minutes.
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Priority 4 -ExecutionTimeLimit (New-TimeSpan -Seconds ($TimeoutSec + 60))
try { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction Stop } catch { }
Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Settings $settings | Out-Null

$exit = 1
try {
    Start-ScheduledTask -TaskName $taskName
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while (-not (Test-Path $done) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 400 }
    if (Test-Path $log) { Get-Content $log }
    if (Test-Path $done) {
        $exit = [int]((Get-Content $done | Select-Object -First 1).Trim())
    } else {
        Write-Output "TIMED OUT after $TimeoutSec s waiting for $base (log: $log)"
        try { Stop-ScheduledTask -TaskName $taskName -ErrorAction Stop } catch { }
        $exit = 124
    }
} finally {
    try { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction Stop } catch { }
    Remove-Item $job -Force -ErrorAction SilentlyContinue
    Remove-Item $done -Force -ErrorAction SilentlyContinue
}
exit $exit
