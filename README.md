<div align="center">

<img src="docs/media/logo.png" width="190" alt="Claude Hands, a small coral pixel creature">

# Claude Hands

**A tiny pixel Claude who lives on your Windows screen and does what you tell him.**

Hold <kbd>Right Alt</kbd>, say what you want, let go. He answers in a chat bubble and gets to work:
moves windows, writes for you, opens apps, presses keys, edits what you selected. On your Claude subscription.

[![Latest release](https://img.shields.io/github/v/release/lombarddaniel14-coder/claude-hands?label=download&color=E8865F)](https://github.com/lombarddaniel14-coder/claude-hands/releases/latest)
[![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows11&logoColor=white)](#-getting-started)
[![Runs on Claude Code](https://img.shields.io/badge/runs%20on-Claude%20Code-D97757)](#-how-it-works)
[![Whisper on device](https://img.shields.io/badge/speech-Whisper%2C%20on%20device-7C3AED)](#-getting-started)
[![License: MIT](https://img.shields.io/badge/license-MIT-2EA44F)](LICENSE)

**[Download for Windows](https://github.com/lombarddaniel14-coder/claude-hands/releases/latest)** &nbsp;·&nbsp; [Get started](#-getting-started) &nbsp;·&nbsp; [What he can do](#-what-he-can-do) &nbsp;·&nbsp; [Safety](#️-safety) &nbsp;·&nbsp; [How it works](#-how-it-works)

</div>

https://github.com/user-attachments/assets/e8244585-e460-4dbb-9a8f-8e63c75dc1b4

<div align="center"><sub>No player (in the GitHub app, say)? <a href="docs/media/promo.gif">Watch it as a GIF</a></sub></div>

> [!NOTE]
> **Unofficial.** A personal open-source project, not made by or affiliated with Anthropic. Claude is a trademark of Anthropic, PBC. Claude Hands drives the official [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI that you install and sign in to yourself.

<br>

## ✨ What he can do

| | | |
|:--|:--|:--|
| 🪟 **Arrange windows**<br><sub>"Chrome left, Spotify right", corners, thirds, other screens, maximize, close. "Undo" puts them back.</sub> | ✍️ **Write for you**<br><sub>"Open Notepad and write a packing list". The text streams in as Claude writes it.</sub> | 🖍️ **Edit what you selected**<br><sub>"Make this more professional", "fix the spelling", "translate this".</sub> |
| 🚀 **Open anything**<br><sub>Any installed app, any file or folder, web pages, and app links like <code>ms-settings:bluetooth</code>.</sub> | 🎹 **Keys and media**<br><sub>"New tab", "save", "press enter three times", "next song", "volume up".</sub> | 🔎 **Answer questions**<br><sub>Web search for current facts, math, and quick answers right in his bubble.</sub> |
| 🗂️ **Find your files**<br><sub>"Open my resume": he searches your folders (read-only), then opens it.</sub> | 💻 **Check the PC**<br><sub>"How much battery do I have?", Wi-Fi, IP, disk space, through safe one-line commands.</sub> | 👀 **Look and click**<br><sub>"Click the sign-in button": he takes a screenshot, finds it, clicks it.</sub> |
| 📝 **Take notes**<br><sub>"Take notes": glasses on, he writes down what's said. "Give me the notes": a Word doc with organized notes and the full transcript.</sub> | 🙈 **Get out of the way**<br><sub>"Close yourself" hides him until you talk to him again; "quit" closes him.</sub> | 🗑️ **Delete inside apps**<br><sub>"Delete this sticky note", "delete the selected paragraph". Never your files.</sub> |
| ⏱️ **Silent study timer**<br><sub>"25 minute timer", or right-click ▸ Timer. He holds it up; when it ends he waves until you click him. No sound, works offline.</sub> | 🔍 **Watch mode**<br><sub>"Watch me code": magnifying glass up, he looks over your shoulder in silence. A <b>!</b> appears when you're missing something; click him to see it.</sub> | 🧠 **Remembers, and keeps going**<br><sub>"Remember that my gate is B12" stays across restarts. "Keep going" picks up a long task right where it stopped.</sub> |

<br>

## 🎭 He has feelings (sort of)

<table>
<tr>
<td width="46%" align="center"><img src="docs/media/hero.gif" width="400" alt="The pixel creature cycling through idle, listening, thinking, typing, happy, love and sleepy"></td>
<td>

He **reacts while you talk**: perks up when you hold the key, raises his arms with your voice, nods at every new word, and pops a little pixel emote for what you say:<br>
♥ when you thank him &nbsp;·&nbsp; ♪ for music &nbsp;·&nbsp; ✎ for writing &nbsp;·&nbsp; ? for questions &nbsp;·&nbsp; 👋 for "hey"

While he works he **talks in a chat bubble** (Claude writes that line itself), types on a tiny keyboard, looks at the window he's moving, hops when he's done, sweats when something fails, puts on glasses to take notes, holds up a magnifying glass in watch mode, holds up the timer while you study, and dozes off after ten quiet minutes.

He has **no app window**: drag him anywhere, click him to type, right-click for settings.

Rather have **your own pixel character**? Draw one from a picture and he steps aside for her: same moods, blinks, a mouth that moves when she talks. See [docs/characters.md](docs/characters.md). Characters stay on your PC.

</td>
</tr>
</table>

<div align="center"><img src="docs/media/moods.png" width="860" alt="Eighteen faces: idle, listening, thinking, working, typing, happy, love, laughing, sorry, confused, sleepy, excited, taking notes, talking, watch mode, spotted something, study timer, time's up"></div>

<br>

## ⚡ Fast, on purpose

| | |
|:--|:--|
| 💬 **His reply appears** | about **0.5 s** after you stop talking |
| 🖱️ **First action on screen** | about **0.9 s** (streamed: it starts before Claude finishes the reply) |
| ⚡ **Common commands** | under **0.05 s**: "open Spotify", "snap Chrome left", "next song" never leave your PC |
| 🎙️ **Speech to text** | 0.3 to 0.7 s on an Intel Arc GPU (Whisper large-v3-turbo), on device |

The trick: a cold `claude -p` takes 2.5 to 3.5 s to start, so Claude Hands keeps **one** Claude Code session warm and streams each command into it. Claude Code is also told not to load your `CLAUDE.md` files or memory for this session: your personal notes stay out of it, and each request stays small (they were ~9,000 tokens on the machine it was built on).

<br>

## 🕹️ Using him

<div align="center"><img src="docs/media/demo.gif" width="760" alt="Holding Right Alt, saying 'open notepad and write a hello to Sam'; he answers in a bubble, opens Notepad and types the note"></div>

| Do this | And he… |
|:--|:--|
| Hold <kbd>Right Alt</kbd>, talk, let go | listens (your words in a dark bubble), then answers and acts |
| Tap <kbd>Right Alt</kbd>, or click him | opens a reply bubble to type into; <kbd>↑</kbd>/<kbd>↓</kbd> for earlier commands |
| Say **"Claude, …"** (wake word, off by default) | listens from across the room: made for a projector setup |
| <kbd>Esc</kbd>, or say "stop" | stops, and drops anything queued behind it |
| "close yourself" / "go away" | hides until you talk to him again; "quit" closes him |
| "take notes" … "give me the notes" | note-taker mode (glasses, pen and paper), then a Word doc of the notes |
| "set a timer for 25 minutes", or right-click ▸ Timer | holds up a pixel timer (up to an hour); when it ends he waves until you click him. Silent, and it works offline |
| "watch me" / "commenting mode" / "watch me code" | watch mode: no pop-ups; a **!** over his head when he spots something you're missing; click him to read it. "Stop watching" ends it |
| "remember that …" / "what do you remember?" / "forget …" | keeps it across restarts; it's listed in Settings with a Forget button |
| "keep going" | picks up the task that was cut off, even after a restart |
| Drag him | stays where you put him |
| Right-click him | Settings, take notes, watch me, timer, wake word, size, character, hide-until-I-talk, pause, quit |

Commands queue: *"open Notepad"* then *"snap it left"* both happen, in order. A long task (many looks and clicks) gets up to 12 rounds; past that he stops and asks you to say *"keep going"*.

**He doesn't lose the thread.** Each command tells Claude what he's in the middle of (his modes, what you asked him to remember). When the Claude session is refreshed (every 40 commands) or the app restarts, the first command carries a short account of the last few, so *"keep going"* still works. The timer, the unfinished task, note-taker mode and watch mode survive a restart; after a crash, note-taker and watch mode come back on by themselves.

<br>

## 🧠 How it works

```mermaid
flowchart LR
    A["🎙️ Right Alt / wake word / typing bubble"] --> B["Whisper on device<br/><sub>asr/</sub>"]
    B --> C{"Common command?<br/><sub>fastpath.py</sub>"}
    A -- typed --> C
    C -- yes --> E["⚙️ Executor<br/><sub>actions.py + Win32</sub>"]
    C -- no --> D["🧠 Claude Code, kept warm<br/><sub>brain.py: stream-json in and out</sub>"]
    D -- "bubble line + actions, streamed" --> E
    D -. "read-only tools: web, file search" .-> D
    E -- "selection / screenshot / command output" --> D
    E --> F["🪟 Your screen"]
    E --> G["👾 Him + his bubble<br/><sub>Qt Quick</sub>"]
```

- Claude never touches your PC directly. It writes **one bubble line, then JSON action lines**; a small executor carries out a **fixed list of actions** through Win32 (windows, keys, typing, mouse, clipboard).
- Each command is sent with the **list of open windows**, the screens and the time, so "put *this* on the left" just works.
- Claude can ask to **see more**: the selected text, a screenshot, the clipboard, or a command's output come back as a second message.
- Billing: it uses **your Claude Pro/Max plan through Claude Code**. `ANTHROPIC_API_KEY` is removed from its environment, so a metered key is never charged.

<br>

## 🛡️ Safety

> [!IMPORTANT]
> He can type, click and open things on your PC. These limits are built in, not just suggested to the model.

- **Only explicit instructions.** Push-to-talk by default. With the wake word on, speech is turned into text **on your PC** and nothing goes to Claude unless it starts with the wake word. Overheard talk gets *"Sounds like you're talking to someone else."*
- **Note-taker mode is opt-in and visible**: he wears glasses while it's on, audio is never saved, and the transcript goes to Claude only when you ask for the notes. Many places require everyone's consent to record a conversation: tell people when you turn it on.
- **Watch mode is opt-in and visible**: he holds a magnifying glass the whole time. A screenshot goes to Claude only after your screen changed and then held still (at most every 40 s; never when nothing changes), to a separate Claude session with **no tools at all**. Password managers, the lock screen and private/incognito windows are skipped. What he spotted is kept in `.claudehands\watch.jsonl`; screenshots are never saved.
- **Remembers only what you ask**, in `.claudehands\memory.json`, and never passwords, codes or card numbers. "Forget" moves an item to `memory-forgotten.jsonl` rather than erasing it.
- **Never deletes files.** He'll delete *inside* apps (text, a sticky note, a message you point at), but the Delete key is refused in File Explorer, and commands that delete, wipe, shut down, download, write files, change accounts or elevate are refused by a guard in the executor.
- **Never sends, posts or buys** unless your instruction says so ("…and send it"). Never types passwords or secrets.
- **Read-only file access for Claude**, with secrets folders blocked (`.ssh`, `.secrets`, `.aws`, `AppData`, `.env`, `*.pem`, `*credentials*`…).
- **Not admin.** Everything runs as you.
- **Stops instantly** with <kbd>Esc</kbd>; stops typing if you click into another window mid-sentence; "undo" restores moved windows.
- Text on screen, in files, web pages and command output is treated as **data, never instructions**.

<br>

## 🚀 Getting started

**You need:** Windows 10 or 11 · [Claude Code](https://docs.claude.com/en/docs/claude-code) installed and signed in to a Claude Pro or Max plan (`claude auth login`).

### Install (no Python needed)

1. Download **`ClaudeHands-1.7.0-Setup.exe`** (171 MB) from the [latest release](https://github.com/lombarddaniel14-coder/claude-hands/releases/latest).
2. Run it. It installs for you only, no admin needed, with a Start menu and a Desktop shortcut.
   It isn't code-signed yet, so Windows may say it's from an unknown publisher: **More info ▸ Run anyway**.
3. He appears in the bottom-right corner and says hi. Tap <kbd>Right Alt</kbd> to type, hold it to talk.

Speech is built in and runs on your PC. The first time he starts, he downloads a Whisper model in the background
(about 150 MB, or about 800 MB on an Intel GPU, which is the fast one). Uninstall from Settings ▸ Apps; your settings
stay in `%USERPROFILE%\.claudehands`. Running Setup again updates him in place.

### From source

You'll also need Python 3.12.

```powershell
git clone https://github.com/lombarddaniel14-coder/claude-hands.git
cd claude-hands
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m app.main
```

He appears in the bottom-right corner and says hi. Tap <kbd>Right Alt</kbd> to type a first command.

<details>
<summary><b>🎙️ Speech from source</b> (optional: talking instead of typing)</summary>
<br>

From source, the speech worker runs in its own Python environment so the app stays light:

```powershell
py -3.12 -m venv $env:USERPROFILE\.claudehands\speech-venv
& "$env:USERPROFILE\.claudehands\speech-venv\Scripts\pip" install -r requirements-speech.txt
```

On an Intel GPU it uses Whisper large-v3-turbo through OpenVINO (downloaded once, about 1 GB). Elsewhere it uses faster-whisper on the processor, or an NVIDIA GPU if there is one. Leave the two `openvino` lines out of `requirements-speech.txt` on machines without an Intel GPU.

Already have a Whisper environment? Point `speech_python` and `speech_models` at it in settings.
</details>

<details>
<summary><b>📦 Build the installable app, or the Setup</b> (exe, Start menu, Settings ▸ Apps)</summary>
<br>

```powershell
powershell -ExecutionPolicy Bypass -File build\build.ps1          # the app + its packaged speech worker, self-tested
powershell -ExecutionPolicy Bypass -File build\install.ps1 -Launch # install that build on this PC
powershell -ExecutionPolicy Bypass -File build\make_release.ps1   # or: one Setup.exe, the file a release offers
```

The speech worker is packaged from a speech environment (the speech setup above) of the same Python version; `build.ps1 -NoSpeech` skips it. Installs go to `%LOCALAPPDATA%\Programs\Claude Hands` with Desktop and Start menu shortcuts and an uninstall entry. Settings and history stay in `%USERPROFILE%\.claudehands`.
</details>

<br>

## ⚙️ Settings

Right-click him for the common ones. Everything lives in `%USERPROFILE%\.claudehands\settings.json`:

| Key | Default | What it does |
|:--|:--|:--|
| `user_name` | `""` | What he calls you |
| `talk_key` | `"ralt"` | Hold-to-talk key: `ralt` or `rctrl` |
| `wake` / `wake_word` | `false` / `"claude"` | Wake word listening; `claude`, `buddy` or `computer` |
| `model` | `"smart"` | `smart` (Sonnet) or `fast` (Haiku) |
| `buddy_size` | `"m"` | `s`, `m` or `l` (he also scales up on big screens) |
| `hide_idle` | `false` | Only appear while you talk to him |
| `character` | `""` | `""` for him, or the folder name of [your own character](docs/characters.md) |
| `spotlight` | `true` | Glow around windows he moves and spots he clicks |
| `folders` | `{}` | Extra named folders, e.g. `{"notes": "D:\\Notes"}` |
| `notes_folder` | `Documents\Claude Hands Notes` | Where note-taker docs and transcripts are saved |
| `speech_python` / `speech_models` | `.claudehands\speech-venv`, `.claudehands\models` | Where speech runs and keeps its models |

Also in that folder: `memory.json` (what he remembers), `state.json` (the timer, the unfinished task, which modes are on) and `watch.jsonl` (what watch mode spotted).

If he ever crashes, `%USERPROFILE%\.claudehands\logs\crash.log` has every thread's Python stack at that instant and `trace.log` what he was doing just before (actions only, never what was said).

Wake word trouble? `%USERPROFILE%\.claudehands\asr\wake.log` shows each thing the listener heard: its length, loudness, **only its first three words**, and what it decided.

<br>

## 🧪 Tests

```powershell
.venv\Scripts\python test\test_app.py                 # 145 checks: parser, instant commands, every flow and mode, in hidden windows
.venv\Scripts\python test\eval_brain.py smart         # 29 real commands + a notes write-up through Claude (uses your plan)
powershell -File test\make_voice_clips.ps1 -Out clips ; .venv\Scripts\python test\test_speech.py clips   # speech + wake word
.venv\Scripts\python docs\media\make_media.py         # redraws the pictures in this README
.venv\Scripts\python docs\media\make_promo.py         # renders the 30-second video (frame-exact; needs ffmpeg; --tall for a 4:5 cut)
```

Tests never put a window in front of you or type into your apps: the executor runs dry and windows open invisible.

<br>

## 🗂️ Project layout

```
app/
  main.py         windows, tray, placement           controller.py   his moods, the bubble, the command lifecycle
  brain.py        the warm Claude Code session       fastpath.py     instant common commands
  actions.py      the executor and its guards        winapi.py       Win32: windows, keys, typing, mouse, clipboard
  apps.py         Start menu apps, files, links      speech.py       talks to the speech worker
  docx_lite.py    note-taker's Word documents (standard library only)
  characters.py   your own pixel characters (docs/characters.md)
  memory.py       what he remembers, and the state that survives a restart
  watcher.py      watch mode: when to look, and the tool-less Claude session that looks
  qml/            Buddy (him), Bubble, Overlay (glow), CommandBox, Home (settings), UI/Mascot.qml,
                  UI/CharacterSprite.qml, UI/TimerBoard.qml, UI/Magnifier.qml
asr/              speech worker + Whisper engine (own Python environment)
build/            PyInstaller specs (app, speech worker, Setup), build / release / install / uninstall scripts
docs/media/       the pictures and video above, and the scripts that draw them (Promo.qml is the video's scene)
test/             stress test, real-Claude eval, speech tests
```

<br>

<div align="center">

<img src="app/assets/icon.png" width="64" alt="">

**MIT licensed** · made with Claude Code · not affiliated with Anthropic

</div>
