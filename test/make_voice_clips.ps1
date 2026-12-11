# Makes spoken test clips with the Windows voice (16 kHz mono WAV) for the speech tests.
#   powershell -ExecutionPolicy Bypass -File test\make_voice_clips.ps1 -Out <folder>
# ASCII only (Windows PowerShell 5.1 reads a BOM-less file as ANSI).
param([Parameter(Mandatory = $true)][string]$Out)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$clips = [ordered]@{
    'open_spotify'      = '<speak version="1.0" xml:lang="en-US"><break time="400ms"/>Open Spotify.<break time="500ms"/></speak>'
    'snap_two'          = '<speak version="1.0" xml:lang="en-US"><break time="300ms"/>Put Chrome on the left and Word on the right.<break time="500ms"/></speak>'
    'wake_inline'       = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>Claude, open Notepad.<break time="1200ms"/></speak>'
    'wake_two_part'     = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>Claude.<break time="1500ms"/>Maximize Word.<break time="1200ms"/></speak>'
    'no_wake'           = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>I think we should get lunch after the lecture today.<break time="1200ms"/></speak>'
    'wake_pause'        = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>Claude, open Notepad<break time="800ms"/>and write a hello.<break time="1300ms"/></speak>'
    'hey_claude'        = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>Hey Claude, next song.<break time="1300ms"/></speak>'
    'mention'           = '<speak version="1.0" xml:lang="en-US"><break time="800ms"/>I asked Claude about it yesterday and it was fine.<break time="1300ms"/></speak>'
    'write_note'        = '<speak version="1.0" xml:lang="en-US"><break time="300ms"/>Write a quick note to Sam saying the projector idea is happening.<break time="500ms"/></speak>'
}
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($k in $clips.Keys) {
    $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $p = Join-Path $Out ($k + '.wav')
    $s.SetOutputToWaveFile($p, $fmt)
    $s.SpeakSsml($clips[$k])
    $s.Dispose()
    Write-Output $p
}
