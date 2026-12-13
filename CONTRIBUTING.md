# Contributing to Claude Hands

Thanks for wanting to help. Bug reports and ideas are just as welcome as code: use the issue forms.

## Running it from source

Follow [Getting started](README.md#-getting-started) in the README. Speech is optional; typing works without it.

## Before you open a pull request

```powershell
.venv\Scripts\python test\test_app.py        # 141 checks, in hidden windows; all of them should pass
```

- **Add a check** to `test/test_app.py` for anything you add or fix. The tests run the real controller and executor with a fake Claude (`app/fakeclaude.py`), so they don't use your plan.
- **Keep it fast.** A common command should never wait for Claude: if it can be recognised with a pattern, it belongs in `app/fastpath.py`.
- **Keep it safe.** He only acts on an explicit instruction. New actions go through the executor's guards in `app/actions.py`: no deleting files, no sending or posting unless the instruction says so, no typing passwords, nothing that needs admin. A change that loosens a guard needs a reason in the pull request.
- **Never put a window in front of the person running the tests,** and never type into their apps. Tests run dry, with invisible windows.
- **Keep personal things out of the repo:** your name, your paths, your characters (they go in `%USERPROFILE%\.claudehands`, or in `private/`, which git ignores).
- Changed how he looks? Run `python docs\media\make_media.py` so the README's pictures match.

## How the code is laid out

The README's [Project layout](README.md#️-project-layout) and [How it works](README.md#-how-it-works) sections are the map.

## Licence

By contributing you agree that your work is released under the [MIT License](LICENSE), like the rest of the project.
