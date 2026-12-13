# make_release.ps1 - builds ClaudeHands-<version>-Setup.exe, the one file a GitHub release offers.
#
#   powershell -ExecutionPolicy Bypass -File build\make_release.ps1 [-SpeechPython <python.exe>] [-SkipBuild]
#
# 1. build.ps1: the app and its packaged speech worker, self-tested    (skip with -SkipBuild)
# 2. make_setup.py: payload.zip (the app + uninstall.ps1), the Setup's pictures and version resource
# 3. PyInstaller on setup.spec: one Setup.exe with the app inside, plus its SHA-256
# Output: C:\Users\<you>\.claudehands\release\   (outside OneDrive; it is about 200 MB)
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.

[CmdletBinding()]
param([string]$SpeechPython = '', [switch]$SkipBuild)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$homeDir = Join-Path $env:USERPROFILE '.claudehands'
$py = Join-Path $homeDir 'venv\Scripts\python.exe'

$main = Get-Content (Join-Path $root 'app\main.py') -Raw
if ($main -notmatch 'VERSION = "([0-9.]+)"') { throw 'no VERSION in app\main.py' }
$version = $Matches[1]

if (-not $SkipBuild) {
    & (Join-Path $PSScriptRoot 'build.ps1') -SpeechPython $SpeechPython
    if (-not $?) { throw 'the build failed' }
}
$app = Join-Path $homeDir 'dist\Claude Hands'
if (-not (Test-Path (Join-Path $app 'speech\Claude Hands Speech.exe'))) { throw 'the build has no packaged speech worker: a release needs it' }

$work = Join-Path $homeDir 'setup-work'
New-Item -ItemType Directory -Force -Path $work | Out-Null
& $py (Join-Path $PSScriptRoot 'make_setup.py') $app $work $version
if ($LASTEXITCODE -ne 0) { throw 'make_setup.py failed' }

$env:SETUP_WORK = $work
$env:SETUP_VERSION = $version
$out = Join-Path $homeDir 'release'
& $py -m PyInstaller --noconfirm --clean --log-level WARN --distpath $out --workpath (Join-Path $homeDir 'build-setup') `
    (Join-Path $PSScriptRoot 'setup.spec')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed on the Setup' }

$setup = Join-Path $out ("ClaudeHands-" + $version + "-Setup.exe")
$hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
Set-Content -Path ($setup + '.sha256') -Value ($hash + '  ' + (Split-Path $setup -Leaf)) -Encoding ascii
Write-Output ('Setup: {0} ({1} MB)' -f $setup, [math]::Round((Get-Item $setup).Length / 1MB, 1))
Write-Output ('SHA-256: ' + $hash)
