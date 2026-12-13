"""The mscw.chat mascot, Bub: a blue speech bubble in an orange mushroom cap, as hand-placed pixel art.
One character per pixel ('.' = transparent). The tray, the windows, the .ico and the installer pictures are all drawn
from these rows; the website's logo.svg and favicon.ico are made from them too (python brand.py SITE_DIR).
Light comes from the top left; outlines are tinted toward their fill, like classic Maple sprites."""
from __future__ import annotations

PALETTE = {
    "K": "#1b2547",  # navy outline (Bub's body, cap edge over the body)
    "R": "#4a1e0c",  # dark brown cap outline + the cap's inner rim around the gills
    "k": "#8a3c12",  # lit cap outline (top-left selout)
    "M": "#2b63b0",  # lit body outline (left-wall selout)
    "o": "#f9a43a",  # cap light orange
    "O": "#ec7a12",  # cap orange
    "D": "#c2520a",  # cap shade
    "Y": "#ffd21f",  # spot yellow
    "y": "#e8a40c",  # spot shade
    "G": "#d3c6a9",  # gills (in the cap's shadow)
    "g": "#978770",  # gill ribs / gill shade
    "W": "#f0fbff",  # gleam: body, eye glint, cap specular
    "L": "#a9e0fb",  # body light blue
    "B": "#6cbff0",  # body blue
    "b": "#3f8edb",  # body shade
    "P": "#ff8fab",  # blush
}
MAX_COLOURS = 16

# cap-only recolours for the tray states (outline browns follow the cap)
IDLE = {"R": "#3a3f4a", "k": "#6b7280", "o": "#c9ced6", "O": "#a4abb6", "D": "#7d8592",
        "Y": "#e9ecf0", "y": "#c3c8d0"}
ERROR = {"R": "#4a0f10", "k": "#8a2020", "o": "#f2564a", "O": "#d9302a", "D": "#a51d1f",
         "Y": "#fff4e8", "y": "#f0cfc4"}

MARK32 = [
    "................................",
    "................................",
    "...........kkkkRRRRRR...........",
    "........kkkoWWooooooORRR........",
    "......kkWoooooYYoooooOOORR......",
    ".....koWoooYYYYYYoooYYYOODR.....",
    "....kooooooYYYYYyooYYYYYOODR....",
    "...RoooooOOOYyyyOOOYYYyyOOODR...",
    "...RYYoooOOOOOOOOOOOyyyOOODDR...",
    "..RYYYYOOOOOOOOYYOOOOOOOOODDDR..",
    "..RYYYyOOOOOOOYYYyOOOOOOOOYYDR..",
    "..ROyyOOOODDDDDyyDDDDDOOOYYYyR..",
    ".ROOOOOOODDRRRRRRRRRRDDOOOyyDDR.",
    ".RoOOOODDRRGgGGgGGgGGRRDDOOODDR.",
    ".ROOOOODDDRRggggggggRRDDDOODDDR.",
    "..RODKKKKKbbbbbbbbbbbbKKKKKDDR..",
    "...KKbbbbbBBBBBBBBBBBBbbbbbKK...",
    "...MLWBBBBBBBBBBBBBBBBBBBBBBK...",
    "...MLLBBBBBWKBBBBBBWKBBBBBBBK...",
    "...MLLBBBBBKKBBBBBBKKBBBBBBBK...",
    "...MBBBBBBBKKBBBBBBKKBBBBBBbK...",
    "...KBBBPPPBBBBKKKKBBBBPPPBBbK...",
    "...KBBBBBBBBBBBKKBBBBBBBBBBbK...",
    "...KBBBBBBBBBBBBBBBBBBBBbbbK....",
    "....KBBBBBBBBBBBBbbbbbbbbbK.....",
    "....KBBBBBbbbbbbbbbbbbbbKK......",
    "...KBBBBBbKKKKKKKKKKKKKK........",
    ".KKBBBBbKK......................",
    "KBBBbKK.........................",
    "KKKKK...........................",
    "................................",
    "................................",
]

MARK16 = [
    "................",
    ".....kkRRRR.....",
    "...kkooYYooRR...",
    "..kWooYYYoYYOR..",
    ".RoOOOOYOOYYODR.",
    ".RYYOOOOOOOODDR.",
    ".ROOORRRRRRODDR.",
    ".RODRggGGggRDDR.",
    "..KKbbBBBBBbbKK.",
    "..MLBKBBBBKBbK..",
    "..MLBKBBBBKBbK..",
    "..KLPBBKKBBPbK..",
    "..KBBBBBBBBbbK..",
    ".KKBBBbbbbbbK...",
    "KBBbKKKKKKKK....",
    "KKKK............",
]

def sprite(rows: list[str] | None = None, state: str = "live", scale: int = 1):
    """The rows as an RGBA image, each pixel scale x scale. state: live (orange cap), idle (grey) or error (red)."""
    from PIL import Image
    rows = rows or MARK32
    colours = dict(PALETTE, **{"idle": IDLE, "error": ERROR}.get(state, {}))
    img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                c = colours[ch].lstrip("#")
                img.putpixel((x, y), (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255))
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST) if scale > 1 else img


def icon(size: int, state: str = "live"):
    """Bub on a size x size transparent square, crisp: a sprite at a whole-number scale, centred. The 32 px sprite from
    64 px up (and at 32), the 16 px one where it fills more."""
    from PIL import Image
    if size >= 64:  # big enough for the detailed sprite
        px, rows, k = 32 * (size // 32), MARK32, size // 32
    else:  # the small one is drawn for these sizes; the 32 px one only at exactly 32
        choices = [(32 * (size // 32), MARK32, size // 32), (16 * (size // 16), MARK16, size // 16)]
        px, rows, k = max((c for c in choices if c[2] >= 1), key=lambda c: c[0])
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    art = sprite(rows, state, k)
    out.alpha_composite(art, ((size - px) // 2, (size - px) // 2))
    return out


def svg(rows: list[str] | None = None) -> str:
    """The rows as an SVG, one <rect> per run of a colour."""
    rows = rows or MARK32
    rects = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            ch, n = row[x], 1
            while x + n < len(row) and row[x + n] == ch:
                n += 1
            if ch != ".":
                rects.append(f'<rect x="{x}" y="{y}" width="{n}" height="1" fill="{PALETTE[ch]}"/>')
            x += n
    w, h = len(rows[0]), len(rows)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">'
            + "".join(rects) + "</svg>\n")


if __name__ == "__main__":  # the website's copies: python brand.py ../customclassic-server/site
    import sys
    from pathlib import Path
    site = Path(sys.argv[1])
    (site / "logo.svg").write_text(svg(), encoding="utf-8", newline="\n")
    sizes = [16, 32, 48]
    imgs = [icon(n) for n in sizes]
    imgs[-1].save(site / "favicon.ico", format="ICO", sizes=[(n, n) for n in sizes], append_images=imgs[:-1])
    icon(180).save(site / "apple-touch-icon.png")
