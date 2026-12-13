# install.ps1 - puts the built app where Windows programs live.
#
#   from:  C:\Users\<you>\.claudehands\dist\Claude Hands\        (build\build.ps1 makes it)
#   to:    %LOCALAPPDATA%\Programs\Claude Hands\Claude Hands.exe  (+ asr\asr_worker.py beside it)
#   plus:  a Desktop shortcut, a Start menu shortcut, an entry in Settings > Apps > Installed apps
#
# Installing twice is fine (it replaces the files). A running copy is asked to quit first.
# Settings and history are not touched: they live in C:\Users\<you>\.claudehands.
#   -Launch   start it in the tray afterwards
#
# From a Claude session, run it through run-outside.ps1 (see that file for why).
# ASCII only (Windows PowerShell 5.1 reads a BOM-less file as ANSI).

[CmdletBinding()]
param([string]$Source = '', [switch]$Launch)

$ErrorActionPreference = 'Stop'
$home2 = Join-Path $env:USERPROFILE '.claudehands'
if (-not $Source) { $Source = Join-Path $home2 'dist\Claude Hands' }
$dest = Join-Path $env:LOCALAPPDATA 'Programs\Claude Hands'
$exe = Join-Path $dest 'Claude Hands.exe'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClaudeHands'

function Say([string]$text) { Write-Output ("[install] " + $text) }

if (-not (Test-Path (Join-Path $Source 'Claude Hands.exe'))) { throw "nothing to install: $Source\Claude Hands.exe is missing. Run build\build.ps1 first." }

$running = @(Get-Process -Name 'Claude Hands' -ErrorAction SilentlyContinue)
if ($running.Count -gt 0) {
    Say 'Claude Hands is running: asking it to quit before replacing its files'
    if (Test-Path $exe) { Start-Process -FilePath $exe -ArgumentList '--quit' -Wait }
    $deadline = (Get-Date).AddSeconds(8)
    while ((Get-Process -Name 'Claude Hands' -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 250 }
    Get-Process -Name 'Claude Hands', 'Claude Hands Speech' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 400
}

Say "copying to $dest"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
# /MIR: the install folder becomes an exact copy (files from an older build do not linger).
$null = & robocopy $Source $dest /MIR /NFL /NDL /NJH /NJS /NP /R:2 /W:1
if ($LASTEXITCODE -ge 8) { throw "robocopy failed with code $LASTEXITCODE" }
Copy-Item (Join-Path $PSScriptRoot 'uninstall.ps1') (Join-Path $dest 'uninstall.ps1') -Force

$shell = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')
$programs = [Environment]::GetFolderPath('Programs')
foreach ($folder in @($desktop, $programs)) {
    $lnk = Join-Path $folder 'Claude Hands.lnk'
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = $exe
    $s.WorkingDirectory = $dest
    $s.IconLocation = "$exe,0"
    $s.Description = 'Hold Right Alt and tell Claude what to do on your screen'
    $s.Save()
    Say "shortcut: $lnk"
}

$version = (Get-Item $exe).VersionInfo.ProductVersion
if (-not $version) { $version = '1.0.0' }
$sizeKb = [int]((Get-ChildItem $dest -Recurse -File | Measure-Object Length -Sum).Sum / 1KB)
New-Item -Path $key -Force | Out-Null
$uninstall = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $dest 'uninstall.ps1') + '"'
$values = @{
    DisplayName     = 'Claude Hands'
    DisplayVersion  = $version
    Publisher       = 'Claude Hands'
    InstallLocation = $dest
    DisplayIcon     = "$exe,0"
    UninstallString = $uninstall
    InstallDate     = (Get-Date -Format 'yyyyMMdd')
}
foreach ($k in $values.Keys) { Set-ItemProperty -Path $key -Name $k -Value $values[$k] -Type String }
Set-ItemProperty -Path $key -Name 'EstimatedSize' -Value $sizeKb -Type DWord
Set-ItemProperty -Path $key -Name 'NoModify' -Value 1 -Type DWord
Set-ItemProperty -Path $key -Name 'NoRepair' -Value 1 -Type DWord

$count = (Get-ChildItem $dest -Recurse -File).Count
Say ("installed Claude Hands {0}: {1} files, {2} MB at {3}" -f $version, $count, [math]::Round($sizeKb / 1024, 1), $dest)

if ($Launch) {
    Start-Process -FilePath $exe -ArgumentList '--tray' -WorkingDirectory $dest
    Start-Sleep -Seconds 3
    $p = @(Get-Process -Name 'Claude Hands' -ErrorAction SilentlyContinue)
    Say ("started in the tray: {0} process(es)" -f $p.Count)
}
exit 0
