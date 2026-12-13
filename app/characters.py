"""Characters made from your own pictures, to show instead of the Claude guy (docs/characters.md).

Each one is a folder in %USERPROFILE%\\.claudehands\\characters\\<id>\\ holding character.json and its PNG
layers. They live only on this PC: nothing here is part of the program or its repository.
"""
import json
import os
import re

from PySide6.QtCore import QUrl

from . import paths

ID = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")
FILE = re.compile(r"^[A-Za-z0-9_\-. ]{1,80}\.png$", re.I)


def folder() -> str:
    return os.path.join(paths.home(), "characters")


def load(cid: str) -> dict | None:
    """The character's description, checked, with "dir" (its folder as a URL) added; None if unusable."""
    if not cid or not ID.match(str(cid)):
        return None
    base = os.path.join(folder(), cid)
    try:
        with open(os.path.join(base, "character.json"), encoding="utf-8") as f:
            spec = json.load(f)
        cells = spec["cells"]
        if not (isinstance(cells, list) and len(cells) == 2 and all(isinstance(n, int) and 8 <= n <= 256 for n in cells)):
            raise ValueError("cells must be [width, height]")
        files = [spec["layers"]["head"]] + [v for k, v in spec["layers"].items() if k != "head" and v]
        for group in ("eyes", "mouths"):
            files += [v for v in (spec.get(group) or {}).values() if v]
        for name in files:
            if not (isinstance(name, str) and FILE.match(name) and os.path.isfile(os.path.join(base, name))):
                raise ValueError(f"missing or odd picture {name!r}")
        for key in ("torso", "hand"):
            spec["layers"].setdefault(key, "")
    except Exception as e:  # noqa
        paths.log(f"character {cid}: not usable ({e!r})")
        return None
    spec["id"] = cid
    spec["dir"] = QUrl.fromLocalFile(base + os.sep).toString()
    if not spec["dir"].endswith("/"):
        spec["dir"] += "/"
    icon = os.path.join(base, "icon.ico")
    png = os.path.join(base, str(spec.get("icon") or "icon.png"))
    spec["icon_ico"] = icon if os.path.isfile(icon) else ""
    spec["icon_png"] = png if FILE.match(os.path.basename(png)) and os.path.isfile(png) else ""
    return spec


def all_characters() -> list[dict]:
    out = []
    try:
        names = sorted(os.listdir(folder()))
    except OSError:
        return out
    for cid in names:
        spec = load(cid) if os.path.isfile(os.path.join(folder(), cid, "character.json")) else None
        if spec:
            out.append({"value": cid, "label": str(spec.get("name") or cid)[:30]})
    return out
