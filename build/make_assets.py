"""Draws the icon: the Claude Hands pixel creature (coral body, square eyes, arms out, four legs) on a
warm graphite tile. Writes app\\assets\\icon.png (256 px) and icon.ico (16-256 px)."""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "assets")
CORAL = (238, 109, 80, 255)
CORAL_HI = (246, 137, 110, 255)
CORAL_LO = (203, 85, 59, 255)
INK = (23, 18, 15, 255)
TILE = (23, 25, 28, 255)
EDGE = (48, 53, 59, 255)
BODY = ["..XXXXXXXX..", "..XEXXXXEX..", "XXXXXXXXXXXX", "XXXXXXXXXXXX",
        "..XXXXXXXX..", "..XXXXXXXX..", "..X.X..X.X..", "..X.X..X.X.."]


def draw(size: int, tile: bool = True) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tile and size >= 32:
        pad = max(1, round(size * 0.04))
        d.rounded_rectangle([pad, pad, size - 1 - pad, size - 1 - pad], radius=round(size * 0.22), fill=TILE, outline=EDGE,
                            width=max(1, round(size * 0.012)))
    # whole pixels per cell, centred, so small sizes stay crisp
    cell = max(1, int(size * 0.78 / 12)) if tile else max(1, size // 12)
    w, h = cell * 12, cell * 8
    ox, oy = (size - w) // 2, (size - h) // 2 + cell // 2
    for r, row in enumerate(BODY):
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            x0, y0 = ox + c * cell, oy + r * cell
            d.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=INK if ch == "E" else CORAL)
    if cell >= 6:       # the light top and dark bottom edges of each part, at sizes where they show
        e = max(1, cell // 6)
        for (c0, c1, r0, r1) in ((2, 9, 0, 5), (0, 1, 2, 3), (10, 11, 2, 3), (2, 2, 6, 7), (4, 4, 6, 7), (7, 7, 6, 7), (9, 9, 6, 7)):
            x0, x1 = ox + c0 * cell, ox + (c1 + 1) * cell - 1
            yt, yb = oy + r0 * cell, oy + (r1 + 1) * cell - 1
            d.rectangle([x0, yt, x1, yt + e - 1], fill=CORAL_HI)
            d.rectangle([x0, yb - e, x1, yb], fill=CORAL_LO)
        for c in (3, 8):
            x0, y0 = ox + c * cell, oy + cell
            d.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=INK)
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    draw(256).save(os.path.join(OUT, "icon.png"))
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    frames = [draw(n, tile=n >= 32) for n in sizes]
    frames[-1].save(os.path.join(OUT, "icon.ico"), sizes=[(n, n) for n in sizes], append_images=frames[:-1])
    print("icon written to", OUT)


if __name__ == "__main__":
    main()
