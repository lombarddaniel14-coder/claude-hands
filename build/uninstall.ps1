# uninstall.ps1 - removes the installed program. Windows runs this from
# Settings > Apps > Installed apps > Claude Hands > Uninstall.
#
# Removes: the program folder, the Desktop and Start menu shortcuts, the start-with-Windows entry,
#          and the Installed apps entry.
# Keeps:   C:\Users\<you>\.claudehands (settings and history) and the source in the vault.
#
# ASCII only (Windows PowerShell 5.1 reads a BOM-less file as ANSI).

$ErrorActionPreference = 'Continue'
# the folder this script sits in (install.ps1 and the Setup both put it there)
$dest = $PSScriptRoot
if (-not (Test-Path (Join-Path $dest 'Claude Hands.exe'))) { $dest = Join-Path $env:LOCALAPPDATA 'Programs\Claude Hands' }
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClaudeHands'

Get-Process -Name 'Claude Hands', 'Claude Hands Speech' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500

foreach ($lnk in @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Claude Hands.lnk'),
                   (Join-Path ([Environment]::GetFolderPath('Programs')) 'Claude Hands.lnk'))) {
    if (Test-Path $lnk) { Remove-Item $lnk -Force }
}
Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'Claude Hands' -ErrorAction SilentlyContinue
if (Test-Path $key) { Remove-Item $key -Recurse -Force }

# This script sits inside the folder it removes, so the removal runs after it exits.
$cmd = 'timeout /t 2 /nobreak >nul & rmdir /s /q "' + $dest + '"'
Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $cmd -WindowStyle Hidden
exit 0
