# Builds Claude Hands. Installing it is build\install.ps1.
#   powershell -ExecutionPolicy Bypass -File build\build.ps1
# Everything heavy stays outside OneDrive, in C:\Users\<you>\.claudehands:
#   venv\    the Python environment        build\  PyInstaller's work folder
#   dist\    the fresh build
# The build ends by running the packaged program's own self-test (hidden windows, stand-in Claude,
# no speech, nothing touched on screen) and fails if that fails.
#
# Speech: the worker is also packaged as its own program (speech\Claude Hands Speech.exe beside the app),
# so a release needs no Python. Its packages come from a speech environment (requirements-speech.txt) of
# the same Python version: -SpeechPython, else the speech_python setting, else .claudehands\speech-venv.
# -NoSpeech skips it (the app then needs a speech environment of its own, as from source).
# Keep this file plain ASCII: Windows PowerShell 5.1 misreads anything else.

[CmdletBinding()]
param([string]$SpeechPython = '', [switch]$NoSpeech)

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
# the speech worker's source, for anyone who runs speech in a Python environment of their own
New-Item -ItemType Directory -Force -Path (Join-Path $dist 'asr') | Out-Null
Copy-Item (Join-Path $root 'asr\*.py') (Join-Path $dist 'asr') -Force

if (-not $NoSpeech) {
    if (-not $SpeechPython) { $SpeechPython = $env:CLAUDEHANDS_SPEECH_PYTHON }
    if (-not $SpeechPython) {
        $settingsFile = Join-Path $homeDir 'settings.json'
        if (Test-Path $settingsFile) { $SpeechPython = (Get-Content $settingsFile -Raw | ConvertFrom-Json).speech_python }
    }
    if (-not $SpeechPython) { $SpeechPython = Join-Path $homeDir 'speech-venv\Scripts\python.exe' }
    if (-not (Test-Path $SpeechPython)) { throw "no speech environment at $SpeechPython (see requirements-speech.txt), or build with -NoSpeech" }
    $want = & $py -c "import sys; print('%d.%d' % sys.version_info[:2])"
    $have = & $SpeechPython -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($want -ne $have) { throw "the speech environment is Python $have; the build needs $want" }
    $env:SPEECH_SITE = & $SpeechPython -c "import sysconfig; print(sysconfig.get_paths()['purelib'])"
    Write-Output ('Speech worker: packages from ' + $env:SPEECH_SITE)
    & $py -m PyInstaller --noconfirm --clean --log-level WARN `
        --distpath (Join-Path $homeDir 'dist-speech') `
        --workpath (Join-Path $homeDir 'build-speech') `
        (Join-Path $root 'build\speech.spec')
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed on the speech worker' }
    $speechDir = Join-Path $dist 'speech'
    $null = & robocopy (Join-Path $homeDir 'dist-speech\Claude Hands Speech') $speechDir /MIR /NFL /NDL /NJH /NJS /NP /R:2 /W:1
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed with code $LASTEXITCODE" }
    $check = & (Join-Path $speechDir 'Claude Hands Speech.exe') --check
    Write-Output ('Speech check: ' + $check)
    if ($LASTEXITCODE -ne 0 -or "$check" -notmatch '"ok": true') { throw 'the packaged speech worker failed its check' }
}

$report = Join-Path $homeDir 'logs\selftest.json'
New-Item -ItemType Directory -Force -Path (Split-Path $report) | Out-Null
if (Test-Path $report) { Clear-Content $report }
$p = Start-Process -FilePath $exe -ArgumentList @('--selftest', "`"$report`"") -PassThru -Wait
Get-Content $report
if ($p.ExitCode -ne 0) { throw ('the packaged self-test failed (exit ' + $p.ExitCode + ')') }
Write-Output ('Built and self-tested: ' + $exe)
Write-Output 'Next: install.ps1 in this folder (from a Claude session, through run-outside.ps1 -Script install.ps1)'
