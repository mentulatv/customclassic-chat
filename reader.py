"""Reading MapleStory's chat from a picture of the game window.

Text recognition (RapidOCR) finds the chat lines; each line's colours tell the chat types
apart: the text colour for map chat, whispers, buddy and party chat, and the solid band
behind megaphones. Only pixels are looked at: the game's process, memory, files and network
traffic are never touched, and nothing is ever sent to the game.

The colours below were measured on Windia (Classic World). A config.toml next to this file
can change them: [colors] for the text, [backgrounds] for megaphone bands (see README).
"""
from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

# packaged as an .exe, your settings, history and caches live next to it (the program's own
# files are in its _internal folder); run from source, next to this file
HERE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG = HERE / "config.toml"

SPEAKER = re.compile(r"^\W{0,4}(?:\[[^\]]{1,25}\]\s*)?[A-Za-z0-9]{3,13}\s*[:;]\s")

# Classic World starts every message with the time, e.g. "[20:08]Fennick CH12 : S> ..."
# OCR may add spaces or garble it: "[20: 12]", "(21:15]", "[21:20j", "16:39j" (no [)
TIMESTAMP = re.compile(r"^\W{0,3}(?:[\[({]\s?\d{1,2}\s?[:.;]\s?\d{2}|\d{1,2}\s?[:.;]\s?\d{2}\s?[\])}jlI|]"
                       r"|\[(?=[^\]]*\d[^\]]*\d)[^\]]{3,8}\])")

MEGAPHONES = {"megaphone", "super_megaphone", "item_megaphone"}

# Whispers: "[21:15]nimbi<< hi" (sent), "Name>> hi" (received).
WHISPER = re.compile(r"^\W{0,3}(?:\[\s?\d{1,2}\s?[:.;]\s?\d{2}\s?\]\s*)?[A-Za-z0-9]{2,13}\s*(?:<<|>>|«|»)")

REREAD_BELOW = 0.8  # lines read with less confidence get their row OCR'd again on its own
# Korean: the main recogniser has no Hangul and reads it as confident nonsense ("早?", "ヨヨヨ ł") or drops it
# ("[12:3] Will" for "[12:34] Wille : 안녕하세요"); such a box is read again with the Korean one (ocr/README.md)
KOREAN_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "ocr"
HANGUL = re.compile(r"[\uac00-\ud7a3\u3131-\u318e]")
NOT_LATIN = re.compile(r"[^\x00-\u024f\u2000-\u206f\uff01-\uff5e]")  # past Latin (accents too) and punctuation
PADDING = re.compile(r"[@QqO0④α~=*#$\-]{6,}")  # spacers padding a line out (@@@@@@, read as @QQ@④Q too)

GUILD_CONFIRMED = True  # the guild colour below is the game's own (measured 2026-12-10)
FIND_SCALE = 1.5  # zoom for finding the chat box in the lower game window (reading the chat itself uses `scale`)
OCR_THREADS = 2  # cores text recognition uses at once by default (see ocr_threads)



def starts_message(text: str) -> bool:
    return bool(TIMESTAMP.match(text) or SPEAKER.match(text))


COLORS = {  # the text colour of each chat type; a type may list several
    "item_megaphone": [[9, 69, 76], [70, 39, 6]],
    "super_megaphone": [119, 0, 66],
    "buddy_guild": [255, 153, 0],
    # guild chat: Classic World's lilac, measured 2026-12-10 (old MapleStory's purple was the stand-in)
    "guild": [225, 172, 254],
    "whisper": [0, 255, 0],
    "notice": [[255, 175, 175], [255, 255, 0]],  # system text: pink, yellow
    "general": [255, 255, 255],  # map chat
}
BACKGROUNDS = {  # the band behind megaphone text
    "item_megaphone": [[83, 208, 190], [224, 173, 1]],  # teal or gold, item name in [brackets]
    "super_megaphone": [206, 155, 177],  # pink, with a channel badge
    "notice": [151, 66, 57],  # red band: gachapon / crate announcements
}


@dataclass
class Config:
    scale: float = 2.5  # text recognition reads enlarged text better; 2.5 suits the chat font at 1080p
    min_confidence: float = 0.55
    colors: dict = field(default_factory=lambda: dict(COLORS))
    backgrounds: dict = field(default_factory=lambda: dict(BACKGROUNDS))
    color_tolerance: int = 45
    threads: int = 0  # cores text recognition may use at once; 0: a few (see ocr_threads), the rest stay the game's
    drop_scene: bool = True  # blank the dim game scene behind the see-through chat before reading (see drop_scene)

    @classmethod
    def load(cls, path: Path = CONFIG) -> "Config":
        """The built-in colours, with any from config.toml on top."""
        cfg = cls()
        if path.exists():
            c = tomllib.loads(path.read_text(encoding="utf-8"))
            colors = dict(c.get("colors", {}))
            cfg.color_tolerance = int(colors.pop("tolerance", cfg.color_tolerance))
            cfg.colors.update(colors)
            cfg.backgrounds.update(c.get("backgrounds", {}))
            cfg.scale = float(c.get("scale", cfg.scale))
            cfg.min_confidence = float(c.get("min_confidence", cfg.min_confidence))
            cfg.threads = int(c.get("threads", cfg.threads))
        return cfg



@dataclass
class Line:
    text: str
    conf: float
    top: int
    bottom: int
    left: int
    right: int = 0
    color: tuple[int, int, int] | None = None  # the text
    bg: tuple[int, int, int] | None = None  # behind the text
    band: bool = False  # bg is a solid coloured band (megaphones), not the game scene
    source: str = "unknown"
    parts: list | None = None  # the OCR boxes it was joined from: (left, right, top, bottom, text), left to right



class Reader:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        from rapidocr import RapidOCR  # imported here so `--help` is instant
        # "error": an empty chat box (game hidden) would otherwise log a warning every frame
        # no angle check: chat text is never upside down, but the check sometimes decided a line
        # was and read it turned over ("0 k 6 < s< : s" for "Saqe : B>Mystery Palettes 70k"), and
        # it took 15 to 35% of each read
        # (its own cut-off is lowered: a box of Korean reads unsure, and must get here to be read again)
        params = {"Global.log_level": "error", "Global.use_cls": False, "Global.text_score": 0.3,
                  "EngineConfig.onnxruntime.intra_op_num_threads": ocr_threads(cfg.threads),
                  "EngineConfig.onnxruntime.inter_op_num_threads": 1}
        self.engine = RapidOCR(params=params) if _rapid_accepts_params() else RapidOCR()
        self.params = params
        self.korean = None  # the Korean recogniser: loaded the first time a box looks Korean (False: can't be)

    def read(self, img: Image.Image, chat: bool = False) -> list[Line]:
        """The lines in `img`. chat: `img` is the game's chat box, so the scene showing through
        it is blanked first (drop_scene); not for other parts of the game's window."""
        rgb = img.convert("RGB")
        arr = np.asarray(rgb)
        rgb_ocr = Image.fromarray(drop_scene(arr, self.cfg.backgrounds)) if chat and self.cfg.drop_scene else rgb
        lines = self._read(rgb_ocr)
        for ln in lines:  # colours from the picture as it is
            ln.color, ln.bg, ln.band = _line_colors(arr, ln)
            ln.source = self._classify(ln)
        return lines

    def _read(self, rgb: Image.Image) -> list[Line]:
        boxes = self._ocr(rgb)
        if not boxes:
            return []
        height = float(np.median([b[1] - b[0] for b in boxes]))
        # (a row padded with spacers reads with little confidence however it's read: reading it
        # again on its own took half of each read in the Free Market, for nothing)
        return [ln if ln.conf >= REREAD_BELOW or PADDING.search(ln.text) else self._reread(rgb, ln, height)
                for ln in self._group(boxes)]

    def _ocr(self, img: Image.Image) -> list[tuple]:
        """(top, bottom, left, right, text, confidence) boxes in the image's own pixels."""
        s = self.cfg.scale
        big = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS) if s != 1 else img
        try:
            res = self.engine(np.asarray(big))
        except Exception:  # (rapidocr gives up on a very wide, very flat strip instead of returning nothing)
            return []
        if res is None or res.boxes is None or res.txts is None:
            return []
        boxes = []
        for box, txt, score in zip(res.boxes, res.txts, res.scores):
            if looks_korean(box, txt, score, self.cfg.min_confidence):
                txt, score = self._korean(big, box, txt, score)
            if score < self.cfg.min_confidence or not txt.strip():
                continue
            ys, xs = [p[1] / s for p in box], [p[0] / s for p in box]
            boxes.append((min(ys), max(ys), min(xs), max(xs), txt.strip(), float(score)))
        return boxes

    def _korean(self, big: Image.Image, box, txt: str, score: float) -> tuple[str, float]:
        """The box read with the Korean recogniser, when that finds Hangul (the main one's sureness says
        nothing here: it reads Hangul as nonsense it's sure of)."""
        if self.korean is None:
            try:
                from rapidocr import RapidOCR
                self.korean = RapidOCR(params={**self.params, "Rec.model_path": str(KOREAN_DIR / "korean_rec.onnx"),
                                               "Rec.rec_keys_path": str(KOREAN_DIR / "korean_dict.txt")})
            except Exception:  # not there (or too old a rapidocr): read without it
                self.korean = False
        if not self.korean:
            return txt, score
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        pad = 3
        crop = big.crop((max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad),
                         min(big.width, int(max(xs)) + pad), min(big.height, int(max(ys)) + pad)))
        try:
            res = self.korean(np.asarray(crop), use_det=False, use_cls=False, use_rec=True)
            k_txt, k_score = res.txts[0].strip(), float(res.scores[0])
        except Exception:
            return txt, score
        if HANGUL.search(k_txt) and k_score >= max(self.cfg.min_confidence, 0.6):
            return keep_head(txt, k_txt), k_score
        return txt, score

    def _reread(self, rgb: Image.Image, ln: Line, height: float) -> Line:
        """OCR one row on its own. On a busy chat box the detector sometimes draws one tall
        box over two rows and the recogniser returns garbage; the row cropped alone reads cleanly."""
        cy = (ln.top + ln.bottom) / 2
        top, bottom = max(0, int(cy - height * 0.55)), min(rgb.height, int(cy + height * 0.55) + 1)
        row = self._ocr(rgb.crop((0, top, rgb.width, bottom)))
        mid = (bottom - top) / 2
        row = sorted((b for b in row if abs((b[0] + b[1]) / 2 - mid) < height * 0.4), key=lambda b: b[2])
        if not row or min(b[5] for b in row) <= ln.conf:
            return ln
        return Line(text=" ".join(b[4] for b in row), conf=min(b[5] for b in row),
                    top=ln.top, bottom=ln.bottom, left=ln.left, right=ln.right,
                    parts=[(b[2], b[3], b[0] + top, b[1] + top, b[4]) for b in row])

    @staticmethod
    def _group(boxes) -> list[Line]:
        """OCR sometimes splits one chat line into several boxes: join boxes on the same row."""
        rows: list[list] = []
        for b in sorted(boxes, key=lambda b: (b[0] + b[1]) / 2):
            cy, h = (b[0] + b[1]) / 2, b[1] - b[0]
            for row in rows:
                rcy = sum((x[0] + x[1]) / 2 for x in row) / len(row)
                if abs(rcy - cy) < max(4, h * 0.5):
                    row.append(b)
                    break
            else:
                rows.append([b])
        out = []
        for row in rows:
            row.sort(key=lambda b: b[2])
            out.append(Line(
                text=" ".join(b[4] for b in row),
                conf=min(b[5] for b in row),
                top=int(min(b[0] for b in row)), bottom=int(max(b[1] for b in row)),
                left=int(min(b[2] for b in row)), right=int(max(b[3] for b in row)) + 1,
                parts=[(b[2], b[3], b[0], b[1], b[4]) for b in row],
            ))
        out.sort(key=lambda l: l.top)
        return out

    def _classify(self, ln: Line) -> str:
        """A whisper's shape decides first, then a solid band behind the text (megaphones),
        then the text colour."""
        if WHISPER.match(ln.text):
            return "whisper"
        if ln.band and ln.bg:
            name = _nearest(ln.bg, self.cfg.backgrounds, self.cfg.color_tolerance)
            if name:
                return name
        return _nearest(ln.color, self.cfg.colors, self.cfg.color_tolerance) or "unknown"



def _nearest(color, table: dict, tolerance: int) -> str | None:
    """Closest named colour; a name may list several, e.g. item_megaphone = [[83, 208, 190], [224, 173, 1]]."""
    if not color or not table:
        return None
    best, dist = None, 1e9
    for name, value in table.items():
        for rgb in (value if value and isinstance(value[0], list) else [value]):
            d = sum((a - b) ** 2 for a, b in zip(color, rgb)) ** 0.5
            if d < dist:
                best, dist = name, d
    return best if dist <= tolerance else None



def ocr_threads(wanted: int = 0) -> int:
    """How many cores text recognition uses at once: as asked, or by default OCR_THREADS (fewer on
    a small CPU), leaving the rest to the game. Left to itself it takes every core for each read
    and spends most of that waiting on itself: on a 16-thread CPU, 2 read the chat as fast as all
    of them, for a third of the CPU time (4 took twice the CPU of 2 for no gain)."""
    import os
    cores = os.cpu_count() or 4
    return max(1, min(wanted or OCR_THREADS, cores if wanted else max(1, cores // 2)))


NAME_SEP = r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{2,13}\s*[:;]"  # "Name :" (a letter in the name)
HEAD = re.compile(r"^.{0,12}?" + NAME_SEP)
KO_HEAD = re.compile(r"^\W{0,3}(?:\[?\s?\d{1,2}\s?[:.;]?\s?\d{2}\s?\]?)?\s*[A-Za-z0-9]{2,13}\s*")


def keep_head(main: str, korean: str) -> str:
    """The Korean recogniser read the message but lost the "[12:37] Name :" before it, which the main one
    read: that part from the main one, the rest from the Korean one."""
    head = HEAD.match(main)
    if not head or HEAD.match(korean):
        return korean
    body = KO_HEAD.sub("", korean, count=1)
    return f"{head.group(0)} {body}" if body and HANGUL.search(body) else korean


def looks_korean(box, txt: str, score: float, min_confidence: float) -> bool:
    """Whether a box the main recogniser read may hold Korean it can't read: unsure, letters past Latin
    (what it makes of Hangul), or far too little text for the box (what it drops)."""
    if PADDING.search(txt):
        return False
    xs, ys = [p[0] for p in box], [p[1] for p in box]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    return score < min_confidence or bool(NOT_LATIN.search(txt)) or len(txt.strip()) * 0.45 * h < 0.75 * w


def _rapid_accepts_params() -> bool:
    try:
        import inspect
        from rapidocr import RapidOCR
        return "params" in inspect.signature(RapidOCR.__init__).parameters
    except Exception:
        return False



SCENE_BELOW = 200  # brightest channel under this, outside a megaphone band: the scene, not chat text


def drop_scene(arr: np.ndarray, bands: dict | None = None, below: int = SCENE_BELOW) -> np.ndarray:
    """The chat box with the game scene behind it blanked. The game's chat box is see-through, so
    name tags, speech bubbles and signs behind it show through, and text recognition read them
    into the chat ("...wood@@@ DoZZims Bleco Maorio", "Trade me join forces with"). Every chat
    colour has a channel at full brightness (white, green, yellow, pink, orange); the scene
    through the chat box is duller (a grey bubble ~200 at most, its red words ~170, name tags
    ~130). So, outside the megaphones' bands (whose dark text must stay), pixels whose brightest
    channel is under `below` become black. A pixel row is a band when much of it is one of the
    band colours (`bands`, as BACKGROUNDS); the rows just above and below count too."""
    px = arr.astype(np.int16)
    band = np.zeros(arr.shape[0], bool)
    for value in (bands if bands is not None else BACKGROUNDS).values():
        for rgb in (value if value and isinstance(value[0], list) else [value]):
            near = np.abs(px - np.array(rgb, np.int16)).sum(axis=2) < 60
            band |= near.mean(axis=1) >= 0.3
    for _ in range(2):
        band = band | np.r_[band[1:], False] | np.r_[False, band[:-1]]
    bright = arr.max(axis=2)
    if (~band).any():  # the game dims everything while it fades (a map change): the cut dims with it
        below = below * min(255, max(64, int(np.percentile(bright[~band], 99.5)))) / 255
    dim = (bright < below) & ~band[:, None]
    out = arr.copy()
    out[dim] = 0
    return out


def _line_colors(arr: np.ndarray, ln: Line):
    """(text colour, background colour, background is a solid band).

    Only the middle rows of the line are used, since OCR boxes overlap the lines above
    and below, and only its start (time stamp and name, drawn in the message's colour),
    since NPC speech bubbles in the scene can end up on the same row. The background is
    the median colour; megaphones sit on a solid band, other chat on the game scene.
    The text is the most common colour among the pixels far from the background, so the
    many pixels of the letters win over scattered bright spots and anti-aliased edges."""
    h = ln.bottom - ln.top
    right = min(ln.right or arr.shape[1], ln.left + 8 * max(h, 1))
    crop = arr[max(0, ln.top + h // 4): ln.bottom - h // 4 + 1, max(0, ln.left): right]
    if crop.size == 0:
        return None, None, False
    px = crop.reshape(-1, 3).astype(int)
    bg = np.median(px, axis=0)
    dist = np.abs(px - bg).sum(axis=1)
    band = bool((dist < 40).mean() >= 0.45)
    bg_rgb = tuple(int(v) for v in bg)
    if dist.max() < 60:
        return None, bg_rgb, band
    far = px[dist >= max(60, dist.max() * 0.5)]
    _, inverse, counts = np.unique(far // 24, axis=0, return_inverse=True, return_counts=True)
    text = far[inverse.reshape(-1) == counts.argmax()]
    return tuple(int(v) for v in np.median(text, axis=0)), bg_rgb, band



def _close(a, b, limit: int = 90) -> bool:
    return a is None or b is None or sum(abs(x - y) for x, y in zip(a, b)) < limit



def join_wrapped(head: str, tail: str) -> str:
    """A message and its wrapped row as one. The game wraps by the letter, mid-word ("Fashion C" /
    "rate!", "acc" / "ounts"), so the two join without a space, except after the end of a
    sentence or a closing bracket, and where a small letter meets a capital ("meet at" / "Henesys")."""
    a, b = head.rstrip(), tail.lstrip()
    if not a or not b:
        return a + b
    if a[-1] in ".,!?:;)]" or b[0] in "([" or (a[-1].islower() and b[0].isupper()):
        return f"{a} {b}"
    return a + b


def merge_wrapped(lines: list[Line], region_height: int, width: int | None = None) -> list[Line]:
    """Join a wrapped line to the message above it. A line that neither starts a message
    nor continues the one above is the tail of a message that scrolled out of the box
    ("Scroll: Intermediate] 90K"): without its start it is dropped. When the chat shows
    time stamps (Classic World does), only a time stamp starts a message. Given the box's
    width, only a line that ran on to near its right edge wrapped: anything under a short
    one is the game scene showing through (a name tag below the chat)."""
    starts = (lambda t: bool(TIMESTAMP.match(t))) if any(TIMESTAMP.match(l.text) for l in lines) else starts_message
    out: list[Line] = []
    for ln in lines:
        if starts(ln.text):
            out.append(ln)
            continue
        prev = out[-1] if out else None
        if (prev and ln.top - prev.bottom < (prev.bottom - prev.top) * 0.9
                and (not width or prev.right >= width * 0.7)
                and _close(prev.color, ln.color)
                and (not (prev.band and ln.band) or _close(prev.bg, ln.bg))):
            prev.text = join_wrapped(prev.text, ln.text)
            prev.bottom = ln.bottom
            if width:  # where its last row ends: whether that one wrapped too
                prev.right = ln.right
    return out



GAME_TITLE = "MapleStory"



def find_game_window() -> dict | None:
    """The game's client area on screen, {left, top, width, height, hwnd}: the largest visible,
    not minimised window titled "MapleStory" in Windows' list of windows. Only window titles
    and positions are asked for; the game's process is never opened."""
    if sys.platform != "win32":
        return None
    import ctypes
    import ctypes.wintypes as wt
    u32 = ctypes.windll.user32
    found = []
    title = ctypes.create_unicode_buffer(64)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        if not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
            return True
        u32.GetWindowTextW(hwnd, title, 64)
        if title.value == GAME_TITLE:
            r = wt.RECT()
            u32.GetClientRect(hwnd, ctypes.byref(r))
            pt = wt.POINT(0, 0)
            u32.ClientToScreen(hwnd, ctypes.byref(pt))
            if r.right > 200 and r.bottom > 200:
                found.append({"left": pt.x, "top": pt.y, "width": r.right, "height": r.bottom, "hwnd": hwnd})
        return True

    u32.EnumWindows(each, 0)
    return max(found, key=lambda w: w["width"] * w["height"]) if found else None



def chat_box_by_scrollbar(img: Image.Image) -> dict | None:
    """The game's chat in a picture, found by its scrollbar (as the website does), for a chat
    without time stamps: the left edge of the track is one unbroken run of neutral grey from the
    top arrow down to the bottom one, with the blue arrow buttons beside it at both ends, and the
    chat box's near-black frame line right below it. That gives the top, bottom and right of the
    chat's lines; the left is where that frame line ends. {left, top, width, height} or None."""
    a = np.asarray(img.convert("RGB"), dtype=np.int16)
    h, w = a.shape[:2]
    hi, lo = a.max(axis=2), a.min(axis=2)
    grey = (hi - lo <= 16) & (lo >= 140)  # (the track's edge is a little see-through: over sand it's warm)
    blue = (a[:, :, 2] - a[:, :, 0] >= 40) & (a[:, :, 2] > a[:, :, 1])
    even = hi - lo <= 12  # a neutral shade: the frame line, blended or not
    shade = a.sum(axis=2) / 3

    def frame_rows(x: int, bottom: int) -> list:
        """The frame line's candidate rows: the first dark even row below the track and the few
        after it (a game drawn at a lower resolution and stretched blurs the line over 2-3 rows)."""
        rows, first = [], None
        for y in range(bottom + 1, min(h, bottom + 30)):
            if first is not None and y > first + 3:
                break
            if x - 41 < 0 or not even[y, x - 1] or shade[y, x - 1] > 150:
                continue
            v = shade[y, x - 1]
            if np.count_nonzero(even[y, x - 40:x] & (np.abs(shade[y, x - 40:x] - v) <= 20)) >= 38:
                rows.append((y, v))
                first = y if first is None else first
        return rows

    def left_end(x: int, ly: int, lv: float) -> int:
        """Where the frame line under the chat ends (a pixel or two's gap crossed)."""
        gap, edge = 0, x
        while edge > 0 and gap <= 2:
            gap = 0 if even[ly, edge - 1] and abs(shade[ly, edge - 1] - lv) <= 20 else gap + 1
            edge -= 1
        return edge + gap

    def beside_blue(x: int, y0: int, y1: int) -> bool:
        return bool(blue[max(0, y0):min(h, y1 + 1), x + 1:x + 13].any())

    found = []  # (length, x, top, bottom, frame line): the longest that also passes the width check wins
    track = grey | blue
    for x in range(int(w * 0.02), w - 14):
        col = track[:, x]
        if not grey[:, x].any():
            continue
        edges = np.flatnonzero(np.diff(np.concatenate(([0], col.view(np.int8), [0]))))
        for start, end in zip(edges[::2], edges[1::2]):  # runs of grey or blue
            starts = np.flatnonzero(grey[start:end, x])
            if not len(starts):
                continue
            top, bottom = start + starts[0], end - 1  # a run starts on grey
            n = bottom - top
            if n < 24:
                continue
            arrow = max(8, round(n * 0.3))
            rows = frame_rows(x - 20, bottom) if x > 80 else []
            if rows and beside_blue(x, top, top + arrow) and beside_blue(x, bottom - arrow, bottom):
                found.append((n, x, top, bottom, rows))
    boxes = []  # the biggest wins: the chat's box is bigger than any other window with a scrollbar
    for n, x, top, bottom, rows in found:  # (the minimap's is taller, a small window's can be as wide)
        if any(0 < x - x2 <= 14 and t2 < bottom and top < b2 for _, x2, t2, b2, _ in found):
            continue  # the same scrollbar, a column further in: its left edge is the one
        right = x - 1
        edge = min(left_end(x - 20, ly, lv) for ly, lv in rows)  # the left: the line that runs furthest
        if right - edge >= 150:  # (narrower: some other grey bar in the scene)
            boxes.append(((right - edge) * n, edge, right, top, bottom))
    if boxes:
        _, edge, right, top, bottom = max(boxes)
        top, bottom = max(0, top - 2), min(h, bottom + 2)
        return {"left": int(edge), "top": int(top), "width": int(right - edge), "height": int(bottom - top)}
    return None


def chat_box_in(img: Image.Image, reader: "Reader", scale: float = FIND_SCALE) -> dict | None:
    """The chat messages' box within an image of the lower game window (see find_chat_region)."""
    old, reader.cfg.scale = reader.cfg.scale, scale  # a coarser read is enough to find the lines
    try:
        boxes = reader._ocr(img.convert("RGB"))  # (top, bottom, left, right, text, confidence)
    finally:
        reader.cfg.scale = old
    stamps = [b for b in boxes if TIMESTAMP.match(b[4])]
    # the chat column: the largest group of time stamps starting at the same x
    columns: list[list[tuple]] = []
    for b in sorted(stamps, key=lambda b: b[2]):
        if columns and b[2] - columns[-1][0][2] <= 12:
            columns[-1].append(b)
        else:
            columns.append([b])
    column = max(columns, key=len, default=[])
    if len(column) < 2:
        return None
    left = min(b[2] for b in column)
    height = float(np.median([b[1] - b[0] for b in column]))

    def row_right(first) -> float:
        """The end of a chat row: follow its text rightward while the gaps are small. Other
        UI on the same rows (shortcut keys, inventory) starts far to the right or left."""
        mid, end = (first[0] + first[1]) / 2, first[3]
        for b in sorted((b for b in boxes if abs((b[0] + b[1]) / 2 - mid) < height * 0.5 and b[2] > first[2]),
                        key=lambda b: b[2]):
            if b[2] - end > height * 4:
                break
            end = max(end, b[3])
        return end

    top, bottom = min(b[0] for b in column), max(b[1] for b in column)
    right = max(row_right(b) for b in column)
    arr = np.asarray(img.convert("RGB"))

    def in_typing_bar(b) -> bool:
        """The typing bar under the chat: its chat-target button ("All", "Party" ...) or text
        typed into its white field, which can sit as close under the last line as a wrap."""
        if re.fullmatch(r"(?i)all|party|buddy|friends?|guild|alliance|whisper|spouse", b[4].strip()):
            return True
        row = arr[int((b[0] + b[1]) / 2), max(0, int(b[2])):int(b[3])].astype(int)
        if not len(row):
            return False
        bg = np.median(row, axis=0)
        return bool(bg.min() > 215 and bg.max() - bg.min() < 25)

    # wrapped lines under the last message: indented a little and packed tight under it
    for b in sorted(boxes, key=lambda b: b[0]):
        if (b not in column and left < b[2] <= left + height * 6 and -height * 0.5 <= b[0] - bottom <= height * 0.3
                and not in_typing_bar(b)):
            bottom, right = b[1], max(right, row_right(b))
    pad = max(2, int(height * 0.3))
    x0, y0 = max(0, int(left - pad)), max(0, int(top - pad))
    return {"left": x0, "top": y0, "width": int(min(img.width - x0, right + 2 * pad - x0)),
            "height": int(min(img.height - y0, bottom + pad - y0))}
