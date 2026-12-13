"""Gets the Setup's inputs ready (build\\make_release.ps1 runs it, then PyInstaller on setup.spec):
payload.zip (the built app, uninstall.ps1 and release.json), the window's checkmark and icon, the splash
picture shown while Setup unpacks itself, and Setup's own version resource.

    python build/make_setup.py <built app folder> <work folder> <version>
"""
import json
import os
import re
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def payload(app_dir: str, work: str, version: str) -> str:
    out = os.path.join(work, "payload.zip")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for folder, _dirs, files in os.walk(app_dir):
            for f in files:
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, app_dir))
                n += 1
        z.write(os.path.join(HERE, "uninstall.ps1"), "uninstall.ps1")
        z.writestr("release.json", json.dumps({"version": version}))
    print(f"payload: {n + 1} files, {os.path.getsize(out) // 1048576} MB")
    return out


def pictures(work: str, version: str) -> None:
    icon = Image.open(os.path.join(ROOT, "app", "assets", "icon.png")).convert("RGBA")
    icon.save(os.path.join(work, "icon.png"))
    # the checkbox's tick, drawn big and scaled down so it stays smooth
    tick = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    ImageDraw.Draw(tick).line([(16, 38), (30, 52), (57, 21)], fill=(27, 17, 12, 255), width=9, joint="curve")
    tick.resize((18, 18), Image.LANCZOS).save(os.path.join(work, "check.png"))
    # splash: what shows while the Setup unpacks itself (a few seconds)
    w, h = 460, 230
    splash = Image.new("RGB", (w, h), (15, 19, 32))
    d = ImageDraw.Draw(splash)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=1, outline=(37, 44, 64), width=2)
    guy = icon.resize((96, 96), Image.NEAREST)
    splash.paste(guy, ((w - 96) // 2, 34), guy)

    def font(names, size):
        for n in names:
            try:
                return ImageFont.truetype(n, size)
            except OSError:
                continue
        return ImageFont.load_default()

    big = font(["bahnschrift.ttf", "segoeuib.ttf", "arial.ttf"], 30)
    small = font(["segoeui.ttf", "arial.ttf"], 15)
    for text, f, y, col in (("Claude Hands", big, 142, (243, 241, 236)), (f"Setup {version}  ·  getting ready", small, 186, (158, 163, 176))):
        tw = d.textlength(text, font=f)
        d.text(((w - tw) / 2, y), text, font=f, fill=col)
    splash.save(os.path.join(work, "splash.png"))


def version_file(work: str, version: str) -> None:
    src = open(os.path.join(HERE, "version.txt"), encoding="utf-8-sig").read()
    src = src.replace("StringStruct('FileDescription', 'Claude Hands')", "StringStruct('FileDescription', 'Claude Hands Setup')")
    src = re.sub(r"StringStruct\('OriginalFilename', '[^']*'\)",
                 f"StringStruct('OriginalFilename', 'ClaudeHands-{version}-Setup.exe')", src)
    open(os.path.join(work, "setup-version.txt"), "w", encoding="utf-8").write(src)


def main() -> int:
    app_dir, work, version = sys.argv[1:4]
    if not os.path.isfile(os.path.join(app_dir, "Claude Hands.exe")):
        raise SystemExit(f"no built app in {app_dir}: run build\\build.ps1 first")
    os.makedirs(work, exist_ok=True)
    payload(app_dir, work, version)
    pictures(work, version)
    version_file(work, version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
