# Builds Claude Hands. Installing it is build\install.ps1.
#   powershell -ExecutionPolicy Bypass -File build\build.ps1
# Everything heavy stays outside OneDrive, in C:\Users\<you>\.claudehands:
#   venv\    the Python environment        build\  PyInstaller's work folder
#   dist\    the fresh build
# The build ends by running the packaged program's own self-test (hidden windows, stand-in Claude,
# no speech, nothing touched on screen) and fails if that fails.
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$homeDir = Join-Path $env:USERPROFILE '.claudehands'
$py = Join-Path $homeDir 'venv\Scripts\python.exe'

if (-not (Test-Path $py)) {
    py -3.12 -m venv (Join-Path $homeDir 'venv')
    & $py -m pip install --quiet --upgrade pip
    & $py -m pip install --quiet PySide6-Essentials pyinstaller Pillow
}

$env:PYTHONDONTWRITEBYTECODE = '1'
& $py (Join-Path $root 'build\make_assets.py')
& $py -m PyInstaller --noconfirm --clean --log-level WARN `
    --distpath (Join-Path $homeDir 'dist') `
    --workpath (Join-Path $homeDir 'build') `
    (Join-Path $root 'build\claude-hands.spec')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

$dist = Join-Path $homeDir 'dist\Claude Hands'
$exe = Join-Path $dist 'Claude Hands.exe'
if (-not (Test-Path $exe)) { throw 'the build finished but the program is missing' }
# the speech worker runs in its own Python (requirements-speech.txt), beside the exe, not inside the bundle
New-Item -ItemType Directory -Force -Path (Join-Path $dist 'asr') | Out-Null
Copy-Item (Join-Path $root 'asr\*.py') (Join-Path $dist 'asr') -Force

$report = Join-Path $homeDir 'logs\selftest.json'
New-Item -ItemType Directory -Force -Path (Split-Path $report) | Out-Null
if (Test-Path $report) { Clear-Content $report }
$p = Start-Process -FilePath $exe -ArgumentList @('--selftest', "`"$report`"") -PassThru -Wait
Get-Content $report
if ($p.ExitCode -ne 0) { throw ('the packaged self-test failed (exit ' + $p.ExitCode + ')') }
Write-Output ('Built and self-tested: ' + $exe)
Write-Output 'Next: install.ps1 in this folder (from a Claude session, through run-outside.ps1 -Script install.ps1)'
