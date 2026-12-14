"""Reading the subtitle region with Windows OCR: a few image preparations, a line position filter, picking the best read.

Preparations:
- raw:   grayscale + auto contrast. Good for colored words and dark backgrounds.
- white: only "white text + a dark shadow/edge next to it" pixels are kept and read as black text on white.
         With GTA-style subtitles (white text, black shadow) a bright background (sky, shirt, pavement) is erased.
Raw is read first; if it gives clean English that is enough (most frames need a single read). Otherwise white is read
too and the one that looks more like English wins.

Line sorting (Layout): OCR lines are first collected into rows by joining pieces at the same height (a line split in
two by a colored word, "Pick up | Dr. Bill", becomes one row). If the game's layout is known (GTA VI):
- a row whose center is not at the picture's center is dropped: phone messages, signs, district names, button hints;
- a centered row below objective_y is objective text ("Go to the docks"), read and translated apart from speech;
- a row above speech_top, or in capitals (caps_hud), is a button prompt or a sign and is dropped.
Without a layout the old rule applies: short lines stuck to the region's edge are dropped.
Boxes are given as shares of the game picture (0-1): the Turkish box on the TV sits exactly on the English text.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

import textutil as M


@dataclass
class OcrLine:
    txt: str
    x: float
    y: float
    w: float
    h: float
    # The words with their tint (word_tint) when the color picture was given: GTA VI writes the speaker's name in a
    # color, the line in white. Empty otherwise.
    words: list = field(default_factory=list)


Box = tuple  # (x, y, w, h): as a share of the game picture


@dataclass
class Layout:
    """Where the subtitle region is in the game picture, and the line sorting thresholds (all as shares, 0-1)."""
    left: float = 0.0
    top: float = 0.0
    gen: float = 1.0
    height: float = 1.0
    center_tol: float = 0.0   # >0: a row's center may be at most this far from the picture's center; rows further off are dropped
    objective_y: float = 0.0    # >0: a row whose top edge is below this height is objective text
    block_step: float = 0.0  # >0: if two speech rows' top edges are further apart than this, they are separate subtitles
    # >0: the game's subtitles never start above this height; a row whose top edge is higher is HUD text (GTA VI: button
    # prompts, place names, signs in the middle of the picture)
    speech_top: float = 0.0
    # True: a row in capital letters only is HUD text, not speech (GTA VI: "HAND OVER BAG", "STASH BAG", "ZENITH")
    caps_hud: bool = False

    @classmethod
    def from_region(cls, region: dict, center_tol: float = 0.0, objective_y: float = 0.0, block_step: float = 0.0,
                    speech_top: float = 0.0, caps_hud: bool = False) -> "Layout":
        return cls(region["left"], region["top"], region["width"], region["height"], center_tol, objective_y, block_step,
                   speech_top, caps_hud)

    def set_region(self, region: dict) -> None:
        """Moves the region (auto mode); the line sorting thresholds stay."""
        self.left, self.top, self.gen, self.height = region["left"], region["top"], region["width"], region["height"]

    def to_frame(self, s: OcrLine) -> OcrLine:
        """Line box relative to the region -> relative to the picture."""
        return OcrLine(s.txt, self.left + s.x * self.gen, self.top + s.y * self.height, s.w * self.gen,
                       s.h * self.height, s.words)

    def to_region(self, k: Box) -> Box:
        x, y, w, h = k
        return ((x - self.left) / self.gen, (y - self.top) / self.height, w / self.gen, h / self.height)


@dataclass
class LineSplit:
    """The rows of one read, sorted (relative to the picture, top to bottom)."""
    speech: list = field(default_factory=list)
    objective: list = field(default_factory=list)
    dropped: list = field(default_factory=list)


@dataclass
class Block:
    """One subtitle (one speaker's line; a long one may wrap over a few rows)."""
    txt: str
    bbox: Box
    line_count: int = 1
    rows: list = field(default_factory=list)  # OcrLines (top to bottom)


@dataclass
class Reading:
    txt: str = ""             # speech subtitle
    prep: str = ""
    turkish: bool = False        # the text on screen is Turkish (PS5 menu etc.), ignored
    raw_: str = ""               # before filtering, for the log
    timings: dict = field(default_factory=dict)
    bbox: Box | None = None    # area covered by the speech
    line_count: int = 0              # how many rows the speech has
    line_h: float = 0.0        # average height of one row (text size on the TV follows it)
    objective: str = ""             # objective text (if the layout is known)
    objective_box: Box | None = None
    objective_line: int = 0
    objective_line_h: float = 0.0
    blocks_: list = field(default_factory=list)  # speech split into separate subtitles (top to bottom)


# ---------------------------------------------------------------- preparations

def _scaled(img: Image.Image, scale: float) -> Image.Image:
    if scale and abs(scale - 1) > 0.01:
        return img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
    return img


def prepare_raw(img: Image.Image, scale: float = 1.0) -> Image.Image:
    return _scaled(ImageOps.autocontrast(ImageOps.grayscale(img)), scale)


def _channels(img: Image.Image):
    r, g, b = img.convert("RGB").split()
    mn = ImageChops.darker(ImageChops.darker(r, g), b)
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return mn, mx


def auto_level(img: Image.Image) -> Image.Image:
    """The brightest 0.5% of the region is pulled to white: in dark/dim scenes a white subtitle can stay at 150-200."""
    g = ImageOps.grayscale(img)
    hist = g.histogram()
    dest = g.width * g.height * 0.005
    total, peak = 0, 255
    for v in range(255, -1, -1):
        total += hist[v]
        if total >= dest:
            peak = v
            break
    if peak >= 235 or peak < 100:
        return img
    k = 255 / peak
    return img.point(lambda p: min(255, int(p * k)))


def shadow_k(frame_height: int) -> int:
    """Half the shadow search window: grows with the text size (1 at 720p, 2 at 1080p-1440p, 3 at 4K)."""
    return max(1, round(frame_height / 680))


def white_mask(img: Image.Image, bright: int = 185, color: int = 60, dark: int = 90, shadow: int = 2) -> Image.Image:
    """255 = white text pixel. If shadow>0, white pixels without a dark pixel (shadow/edge) in the [0, 2*shadow] window to
    their lower right are dropped. The shadow is only looked for to the lower right: bright background to the upper
    left of the letters does not mix into the text."""
    mn, mx = _channels(img)
    white = mn.point(lambda p: 255 if p >= bright else 0)
    gray_ = ImageChops.subtract(mx, mn).point(lambda p: 255 if p <= color else 0)
    mask = ImageChops.multiply(white, gray_)
    if shadow:
        k = shadow
        dark_m = mx.point(lambda p: 255 if p <= dark else 0).filter(ImageFilter.MaxFilter(2 * k + 1))
        dark_m = ImageChops.offset(dark_m, -k, -k)  # (x, y) -> window [x, x+2k] x [y, y+2k]
        mask = ImageChops.multiply(mask, dark_m)
    return mask


def prepare_white(img: Image.Image, scale: float = 1.0, k: int = 2) -> Image.Image:
    # Black text on white. Thickening was tried: letters stick together and reading gets worse.
    return _scaled(ImageOps.invert(white_mask(auto_level(img), shadow=k)), scale)


def auto_scale(frame_height: int) -> float:
    """In a small window the text stays small; it is scaled up before OCR (frames of 1300 px and more are read as they
    are)."""
    return max(1.0, min(2.0, 1300 / max(1, frame_height)))


def signature(img: Image.Image) -> Image.Image:
    """A small signature of the region (white text mask): to tell whether the text is still there when OCR misses it."""
    return white_mask(img, shadow=0).resize((128, 32), Image.BOX)


def box_signature(img: Image.Image, bbox: Box | None, layout: "Layout") -> Image.Image | None:
    """Signature of only the box where the text was read last (a phone or sign lighting up at the edge does not matter)."""
    if bbox is None:
        return None
    x, y, w, h = layout.to_region(bbox)
    px, py = 0.01, 0.25 * h  # a bit outside the box: letter shadows and OCR's tight box
    x0, y0 = max(0, int((x - px) * img.width)), max(0, int((y - py) * img.height))
    x1, y1 = min(img.width, int((x + w + px) * img.width) + 1), min(img.height, int((y + h + py) * img.height) + 1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    return signature(img.crop((x0, y0, x1, y1)))


def text_in_place(now_: Image.Image | None, last: Image.Image | None, ratio_: float = 0.6) -> bool:
    """Is at least `ratio_` of the white text pixels of the last read frame still there in this frame.
    The mean difference cannot be used: the text is a small part of the region, the mean barely changes when it goes."""
    if now_ is None or last is None or now_.size != last.size:
        return False
    total = ImageStat.Stat(last).sum[0]
    if total < 255 * 20:  # the signature has too little white to hold text
        return False
    return ImageStat.Stat(ImageChops.darker(now_, last)).sum[0] / total >= ratio_


# ---------------------------------------------------------------- OCR

def ocr_engine():
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine

    return OcrEngine.try_create_from_language(Language("en-US"))


def word_tint(color_img, box: tuple[int, int, int, int]) -> tuple[float, float, float] | None:
    """How far the word's letters are from gray: the mean color of the brightest fifth of the box's pixels (the text is
    the brightest thing in it) minus its gray level. White letters ~(0, 0, 0); a colored name points somewhere. None if
    the box is too small to tell."""
    import numpy as np

    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(color_img.width, x1), min(color_img.height, y1)
    if x1 - x0 < 3 or y1 - y0 < 3:
        return None
    a = np.asarray(color_img.crop((x0, y0, x1, y1)).convert("RGB"), dtype=np.float32).reshape(-1, 3)
    bright = a.max(axis=1)
    top = a[bright >= np.percentile(bright, 80)]
    if len(top) < 6:
        return None
    mean = top.mean(axis=0)
    return tuple(float(c) for c in mean - mean.mean())


async def ocr_lines(engine, img: Image.Image, color_img: Image.Image | None = None) -> list[OcrLine]:
    """OCR rows of the prepared picture img. color_img: the same region before preparation (any size), to measure each
    word's tint (OcrLine.words)."""
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.storage.streams import DataWriter

    rgba = img.convert("RGBA")
    w, h = rgba.size
    writer = DataWriter()
    writer.write_bytes(rgba.tobytes("raw", "BGRA"))
    bmp = SoftwareBitmap.create_copy_from_buffer(
        writer.detach_buffer(), BitmapPixelFormat.BGRA8, w, h, BitmapAlphaMode.PREMULTIPLIED
    )
    result = await engine.recognize_async(bmp)
    out = []
    for line in result.lines:
        rects = [wd.bounding_rect for wd in line.words]
        if not rects:
            continue
        x0 = min(r.x for r in rects)
        y0 = min(r.y for r in rects)
        x1 = max(r.x + r.width for r in rects)
        y1 = max(r.y + r.height for r in rects)
        words = []
        if color_img is not None:
            kx, ky = color_img.width / w, color_img.height / h
            try:
                words = [(wd.text, word_tint(color_img, (int(r.x * kx), int(r.y * ky), int((r.x + r.width) * kx) + 1,
                                                         int((r.y + r.height) * ky) + 1)))
                         for wd, r in zip(line.words, rects)]
            except Exception:  # never lose the read over the tint
                words = []
        out.append(OcrLine(line.text, x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h, words))
    return out


def _has_letters(t: str) -> bool:
    compact = t.replace(" ", "")
    letters = sum(c.isalpha() for c in compact)
    return letters >= 3 and letters / max(1, len(compact)) >= 0.6


ASPECT = 16 / 9  # aspect ratio of the game picture: to compare horizontal and vertical shares


def _merge(pieces: list[OcrLine]) -> OcrLine:
    """Pieces at one height as one row. Pieces further apart than a word space are joined with a tab: two columns of a
    table ("Wood Type :" ... "Aspen"); joined() turns it into a space, table_rows() into "label: value"."""
    x0, y0 = min(p.x for p in pieces), min(p.y for p in pieces)
    x1, y1 = max(p.x + p.w for p in pieces), max(p.y + p.h for p in pieces)
    words = [wd for p in pieces for wd in p.words] if all(p.words for p in pieces) else []
    txt = pieces[0].txt.strip()
    for a, b in zip(pieces, pieces[1:]):
        wide = (b.x - (a.x + a.w)) * ASPECT > COLUMN_GAP * max(a.h, b.h)
        txt += ("\t" if wide else " ") + b.txt.strip()
    return OcrLine(txt, x0, y0, x1 - x0, y1 - y0, words)


# A gap between two pieces of a row wider than this many text heights separates two columns (a word space is ~0.3).
COLUMN_GAP = 1.2
# A table row: "Wood Type: Aspen" (a short label, a colon, a short value that is not a sentence).
_LABEL_ROW = re.compile(r"^([A-Za-z][A-Za-z'’\- ]{0,30}?)\s*[:;]\s*(\S.*)$")
_SENTENCE_END = re.compile(r"[.!?…]['\"”’)]*$")


def _cells(txt: str) -> tuple[str, str] | None:
    """(label, value) of a table row, or None. Two columns (a tab between them) or "Label: value"; the label is at most
    four words and the value at most eight, not a sentence: "Burak Cakir: Lumos!" and "Andrew Larson: Absolutely." are
    lines, not table rows."""
    t = txt.replace(SPEAKER_BREAK, " ").strip()
    if "\t" in t:
        label, _, value = t.partition("\t")
        label = label.strip().rstrip(":;").strip()
    else:
        m = _LABEL_ROW.match(re.sub(r"\s+", " ", t))
        if not m:
            return None
        label, value = m.group(1), m.group(2)
    label, value = re.sub(r"\s+", " ", label).strip(), re.sub(r"\s+", " ", value).strip()
    if (not label or not value or not label[0].isalpha() or not _has_letters(label + value)
            or len(label.split()) > 4 or len(value.split()) > 8 or _SENTENCE_END.search(value)):
        return None
    return label, value


def table_rows(lines_: list[OcrLine]) -> list[str] | None:
    """The rows of a table on screen (an item's details in a menu), as "label: value", or None. At least two rows are
    label and value; the first row may be the table's title ("SPIRAL - GREEN-GREY")."""
    if len(lines_) < 2:
        return None
    out: list[str] = []
    cells = 0
    for i, s in enumerate(lines_):
        c = _cells(s.txt)
        if c:
            out.append(f"{c[0]}: {c[1]}")
            cells += 1
            continue
        title = re.sub(r"\s+", " ", s.txt.replace(SPEAKER_BREAK, " ")).strip()
        if i == 0 and title and len(title.split()) <= 6 and not _SENTENCE_END.search(title):
            out.append(title)
            continue
        return None
    return out if cells >= 2 else None


# A speaker's name in the middle of a row ("...over there? Harvey Fletcher. Man, you suck!"): split_into_blocks cuts the
# row here into two subtitles. joined() turns it into a space.
SPEAKER_BREAK = "⁣"
# How far (in RGB levels) a word's tint must be from the row's own to count as colored. Measured on a phone video of
# the TV: the name "Halifax:" ~27 from the line, the line's words ~7 from each other; the PS5's own picture differs more.
TINT_MIN = 15.0


def _tint_gap(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def mark_speakers(row: OcrLine) -> OcrLine:
    """A colored run of 1-3 words at the start of the row, or after a finished sentence, followed by a sentence in the
    line's color, is a speaker's name: it is written as "Name: ..." whatever OCR read in place of the colon ("Lucia.
    Nah, ...", "Jasont We can..."), and a name in mid-row starts a new subtitle there (SPEAKER_BREAK). A white name
    ("Lucia. Come on.") is someone being called: left as it is. Rows without tints are returned unchanged."""
    words = row.words
    tints = [t for _, t in words if t is not None]
    if len(words) < 2 or len(tints) < 3:
        return row
    ref = tuple(sorted(c)[len(c) // 2] for c in zip(*tints))  # the row's own color: most words are the line
    colored = [t is not None and _tint_gap(t, ref) >= TINT_MIN for _, t in words]
    if sum(colored) * 2 > len(words):
        return row  # most of the row is "colored": a tinted background, not a name
    out: list[str] = []
    i, changed = 0, False
    while i < len(words):
        text_ = words[i][0]
        sentence_start = i == 0 or M.ends_with_punct(words[i - 1][0])
        if colored[i] and sentence_start:
            j = i
            while j < len(words) and colored[j] and j - i < 3:
                j += 1
            name = _name_of([w for w, _ in words[i:j]])
            if name and j < len(words) and not colored[j] and re.match(r"[\"'(¿¡]?[A-Z]", words[j][0]):
                if i > 0:
                    out.append(SPEAKER_BREAK)
                out.append(name + ":")
                i, changed = j, True
                continue
        out.append(text_)
        i += 1
    if not changed:
        return row
    return OcrLine(" ".join(out).replace(" " + SPEAKER_BREAK + " ", SPEAKER_BREAK), row.x, row.y, row.w, row.h, words)


def _name_of(ws: list[str]) -> str | None:
    """'Lucia.' -> 'Lucia', 'Harvey Fletcher•' -> 'Harvey Fletcher'; None if the words read as a sentence."""
    ws = [re.sub(r"^[^\w]+|[^\w]+$", "", w) for w in ws]
    if not ws or not all(ws) or not ws[0][:1].isalpha():
        return None
    for w in ws:
        k = M.strip_marks(w).casefold()
        if k in M._NOT_NAME or k in M._STARTERS or k.endswith(("'s", "’s")):
            return None
    return " ".join(ws)


def row_groups(lines_: list[OcrLine]) -> list[list[OcrLine]]:
    """OCR pieces at the same height (left to right), groups top to bottom. Boxes must be relative to the picture."""
    groups: list[list[OcrLine]] = []
    for s in sorted((s for s in lines_ if s.txt.strip()), key=lambda s: s.y + s.h / 2):
        for group_ in groups:
            if any(abs((s.y + s.h / 2) - (p.y + p.h / 2)) <= 0.5 * max(s.h, p.h) for p in group_):
                group_.append(s)
                break
        else:
            groups.append([s])
    for group_ in groups:
        group_.sort(key=lambda p: p.x)
    groups.sort(key=lambda g: min(p.y + p.h / 2 for p in g))
    return groups


def rows(lines_: list[OcrLine]) -> list[OcrLine]:
    """The pieces at each height as one row."""
    return [_merge(g) for g in row_groups(lines_)]


def _centered_part(group_: list[OcrLine], tol: float) -> tuple[int, int] | None:
    """The widest run of adjacent pieces [i, j) whose center is at the picture's center. A line split by a colored word
    ("Pick up" + "Dr. Bill") is centered as a whole; a sign stuck next to it ("... money. | PlüWASSER") stays out."""
    best, box_width = None, -1.0
    for i in range(len(group_)):
        for j in range(i + 1, len(group_) + 1):
            if j - i > 1:
                a, b = group_[j - 2], group_[j - 1]
                if (b.x - (a.x + a.w)) * ASPECT > 1.2 * max(a.h, b.h):
                    break  # a gap wider than a word space in between: separate texts
            k = _merge(group_[i:j])
            if abs(k.x + k.w / 2 - 0.5) <= tol and k.w > box_width:
                best, box_width = (i, j), k.w
    return best


def classify(lines_: list[OcrLine], layout: Layout) -> LineSplit:
    """Sorts region-relative OCR lines into speech / objective / dropped (boxes relative to the picture)."""
    a = LineSplit()
    for group_ in row_groups([layout.to_frame(s) for s in lines_]):
        if layout.center_tol > 0:
            ij = _centered_part(group_, layout.center_tol)
            if ij is None:
                a.dropped.extend(group_)  # not centered: phone, sign, district name, button hint, partial read
                continue
            a.dropped.extend(group_[:ij[0]] + group_[ij[1]:])
            group_ = group_[ij[0]:ij[1]]
        g = _merge(group_)
        if not _has_letters(g.txt):
            a.dropped.append(g)  # HUD leftovers, numbers, single letters
            continue
        if layout.center_tol <= 0:
            bx, _, bw, _ = layout.to_region((g.x, g.y, g.w, g.h))
            if bw < 0.35 and not (0.2 <= bx + bw / 2 <= 0.8):
                a.dropped.append(g)  # short line stuck to the edge: button hint, corner notification
                continue
        if layout.objective_y > 0 and g.y >= layout.objective_y:
            a.objective.append(g)
        elif (layout.speech_top > 0 and g.y < layout.speech_top) or (layout.caps_hud and caps_hud(g.txt)):
            a.dropped.append(g)  # button prompt, place name, sign: its translation was shown mid-picture (2026-12-15)
        else:
            a.speech.append(mark_speakers(g))
    return a


_PUNCTUATION = re.compile(r"[.,!?…:;]")
CAPS_SHARE = 0.75  # an unpunctuated row with at least this share of capital letters is HUD text


def caps_hud(txt: str) -> bool:
    """HUD text in capitals (at least 3 letters): "HAND OVER BAG", "@ STASH BAG". A subtitle row always has some lower
    case; one in capitals only is a button prompt or a sign (2026-12-15, GTA VI: 269 such rows in 16,000 speech rows
    read, all but a few "GO! GO!" HUD text). A button's icon read as a lower-case letter or word leaves some lower case
    ("e HAND OVER BAG", "you DRIVE O FENCE LOOT", "a STOW STASH BAG ($560)"): a row without punctuation whose letters
    are at least CAPS_SHARE capitals is HUD text too."""
    letters = [ch for ch in txt if ch.isalpha()]
    if len(letters) < 3:
        return False
    lower = sum(ch.islower() for ch in letters)
    return lower == 0 or (lower <= (1 - CAPS_SHARE) * len(letters) and not _PUNCTUATION.search(txt))


def joined(lines_: list[OcrLine]) -> str:
    """The rows as one text; a table keeps its rows, one per line ("label: value")."""
    table = table_rows(lines_)
    if table:
        return "\n".join(table)
    return re.sub(r"\s+", " ", " ".join(s.txt.replace(SPEAKER_BREAK, " ") for s in lines_)).strip()


def split_at_speakers(rows_: list[OcrLine]) -> list[OcrLine]:
    """A row with a speaker's name in the middle (mark_speakers) becomes two rows at the same height, each with its share
    of the row's width."""
    out: list[OcrLine] = []
    for s in rows_:
        if SPEAKER_BREAK not in s.txt:
            out.append(s)
            continue
        parts = [p.strip() for p in s.txt.split(SPEAKER_BREAK) if p.strip()]
        total, x = sum(len(p) for p in parts) or 1, s.x
        for p in parts:
            w = s.w * len(p) / total
            out.append(OcrLine(p, x, s.y, w, s.h))
            x += w
    return out


def bounding(lines_: list[OcrLine]) -> Box | None:
    if not lines_:
        return None
    x0, y0 = min(s.x for s in lines_), min(s.y for s in lines_)
    x1, y1 = max(s.x + s.w for s in lines_), max(s.y + s.h for s in lines_)
    return (x0, y0, x1 - x0, y1 - y0)


def split_into_blocks(rows_: list[OcrLine], step: float) -> list[Block]:
    """Splits speech rows into separate subtitles. In GTA VI the wrapped rows of one long subtitle sit close together (top
    edges ~0.044 of the frame apart); separate overlapping subtitles have a wider gap (~0.053): an NPC shouting, the
    next line. The top edge is used; the middle moves with descending letters. The gaps differ by less than the
    measurement varies from frame to frame, so a row that starts with a speaker name ("Stranger: Move!") always starts
    a new subtitle: a wrapped row never does. The other way round, a row without tall letters ("money.") is measured
    lower than it is, so a row that plainly continues the one above (it starts in lower case, or the row above stops
    mid-sentence) stays with it up to WRAP_SLACK past the threshold."""
    rows_ = split_at_speakers(rows_)
    if not rows_:
        return []
    if table_rows(rows_):
        return [Block(joined(rows_), bounding(rows_), len(rows_), rows_)]  # "Wood Type: Aspen" is not a speaker
    groups = [[rows_[0]]]
    for prev, s in zip(rows_, rows_[1:]):
        gap = s.y - prev.y
        if step > 0 and (M.split_speaker(s.txt)[0] is not None
                         or (gap > step and not (gap <= step + WRAP_SLACK and continues(prev.txt, s.txt)))):
            groups.append([s])
        else:
            groups[-1].append(s)
    return [Block(joined(g), bounding(g), len(g), g) for g in groups]


# How far past block_step a row that continues the one above is still taken for its wrapped row: a row of only short
# letters ("money.", "on us.") has its top edge ~0.007 lower than a row with capitals; a separate subtitle is ~0.053.
WRAP_SLACK = 0.010


def continues(upper: str, lower: str) -> bool:
    """Does lower read as the wrapped rest of upper: it starts in lower case ("but at the end...", "money.") or upper
    stops mid-sentence (no closing punctuation). A separate subtitle starts with a capital after a finished line."""
    first = next((ch for ch in lower if ch.isalnum()), "")  # "442, subject is..." starts a line
    return first.islower() or not M.ends_with_punct(upper)


def filter_lines(lines_: list[OcrLine], layout: Layout | None = None) -> str:
    """Speech text (for the test commands)."""
    return joined(classify(lines_, layout or Layout()).speech)


class Reader:
    """scale <= 0: automatic from the frame height (auto_scale). layout: the region's place and line sorting thresholds."""

    def __init__(self, engine, lexicon: M.Lexicon, scale: float = 0.0, layout: Layout | None = None):
        self.engine = engine
        self.lexicon = lexicon
        self.scale = scale
        self.layout = layout or Layout()

    def prepare(self, img: Image.Image, prep: str, frame_height: int) -> Image.Image:
        scale = self.scale if self.scale > 0 else auto_scale(frame_height)
        if prep == "raw":
            return prepare_raw(img, scale)
        return prepare_white(img, scale, shadow_k(frame_height))

    async def _read(self, img, prep: str, frame_height: int, timings: dict) -> tuple[LineSplit, list[OcrLine]]:
        t0 = time.perf_counter()
        lines_ = await ocr_lines(self.engine, self.prepare(img, prep, frame_height), color_img=img)
        timings[prep] = round((time.perf_counter() - t0) * 1000)
        return classify(lines_, self.layout), lines_

    def _clean(self, split: LineSplit) -> bool:
        texts = [t for t in (joined(split.speech), joined(split.objective)) if t]
        return bool(texts) and all(self.lexicon.is_clean(t) for t in texts)

    async def read(self, img: Image.Image, frame_height: int = 1080) -> Reading:
        """img: the subtitle region; frame_height: height of the whole game picture (to estimate the text size).
        Raw is read first; if speech or objective is not clean, white is read too and the better read is picked for
        each."""
        timings: dict = {}
        a, raw_a = await self._read(img, "raw", frame_height, timings)
        candidates = [("raw", a)]
        raw_lines = raw_a
        if not self._clean(a):
            b, raw_b = await self._read(img, "white", frame_height, timings)
            candidates.append(("white", b))
            raw_lines = raw_a + raw_b

        def choose(row: str) -> tuple[str, str, list]:
            option = [(joined(getattr(ay, row)), name, getattr(ay, row)) for name, ay in candidates]
            option = [x for x in option if x[0]]
            if not option:
                return "", "", []
            return max(option, key=lambda x: self.lexicon.score(x[0]))

        k_text, k_name, speech_rows = choose("speech")
        g_text, g_name, g_idx = choose("objective")
        outcome = Reading(raw_=" | ".join(s.txt for s in raw_lines), timings=timings, prep=k_name or g_name)
        if k_text and self.lexicon.is_turkish(k_text):
            outcome.turkish = True
        elif k_text:
            outcome.txt, outcome.bbox, outcome.line_count = k_text, bounding(speech_rows), len(speech_rows)
            outcome.line_h = sum(s.h for s in speech_rows) / len(speech_rows)
            outcome.blocks_ = split_into_blocks(speech_rows, self.layout.block_step)
        if g_text and not self.lexicon.is_turkish(g_text):
            outcome.objective, outcome.objective_box, outcome.objective_line = g_text, bounding(g_idx), len(g_idx)
            outcome.objective_line_h = sum(s.h for s in g_idx) / len(g_idx)
        return outcome
