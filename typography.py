"""Robust typography engine with tight intra-section leading and boundary enforcement."""

from pathlib import Path
from PIL import ImageDraw, ImageFont

def load_font(font_path: str | None, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, size_px)
        except OSError:
            pass
    return ImageFont.load_default()

def get_font_metrics(font: ImageFont.ImageFont, size_px: int) -> tuple[int, int]:
    """
    Returns (intra_line_h, last_line_h):
      - intra_line_h: tight advance between wrapped lines within the same field.
      - last_line_h: full line height of the final line before an inter-section gap.
    """
    try:
        ascent, descent = font.getmetrics()
        # Tight advance within the same section (approx 1.02x font size)
        intra_line_h = max(int(size_px * 1.02), ascent + int(descent * 0.4))
        last_line_h = ascent + descent
        return intra_line_h, last_line_h
    except AttributeError:
        return int(size_px * 1.05), int(size_px * 1.25)

def get_line_width(text: str, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> int:
    if not text:
        return 0
    bbox = draw.textbbox((0, 0), text, font=font, anchor="lt")
    return bbox[2] - bbox[0]

def wrap_text(text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    words = text.split()
    if not words:
        return []

    if get_line_width(text, font, draw) <= max_w:
        return [text]

    lines = []
    current_line = []

    for word in words:
        test_line = " ".join(current_line + [word])
        if get_line_width(test_line, font, draw) <= max_w:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                lines.append(word)
                current_line = []
    if current_line:
        lines.append(" ".join(current_line))

    # Anti-orphan check: If last line is a single short word, pull one down
    if len(lines) >= 2 and len(lines[-1].split()) == 1:
        prev_words = lines[-2].split()
        if len(prev_words) >= 3:
            lines[-1] = prev_words[-1] + " " + lines[-1]
            lines[-2] = " ".join(prev_words[:-1])

    return lines

def calculate_block_h(lines: list[str], intra_h: int, last_h: int) -> int:
    if not lines:
        return 0
    return ((len(lines) - 1) * intra_h) + last_h

def fit_card_text(
    artist: str,
    album: str,
    box_w: int,
    box_h: int,
    font_path: str | None,
    draw: ImageDraw.ImageDraw,
    artist_max_px: int,
    artist_min_px: int,
    album_max_px: int,
    album_min_px: int
) -> tuple[int, list[str], int, int, int, list[str], int, int, int]:
    """
    Steps down font sizes until all lines strictly fit inside box_w and box_h.
    Returns: (a_sz, a_lines, a_intra_h, a_last_h, al_sz, al_lines, al_intra_h, al_last_h, total_h)
    """
    cur_a = artist_max_px
    ratio = album_max_px / float(artist_max_px)

    while cur_a >= 14:
        cur_al = max(12, int(round(cur_a * ratio)))

        f_art = load_font(font_path, cur_a)
        f_alb = load_font(font_path, cur_al)

        a_lines = wrap_text(artist, f_art, box_w, draw)
        al_lines = wrap_text(album, f_alb, box_w, draw)

        a_max_w = max((get_line_width(l, f_art, draw) for l in a_lines), default=0)
        al_max_w = max((get_line_width(l, f_alb, draw) for l in al_lines), default=0)

        if a_max_w <= box_w and al_max_w <= box_w:
            a_intra_h, a_last_h = get_font_metrics(f_art, cur_a)
            al_intra_h, al_last_h = get_font_metrics(f_alb, cur_al)
            inter_gap = int(cur_a * 0.35)

            total_h = calculate_block_h(a_lines, a_intra_h, a_last_h) + inter_gap + calculate_block_h(al_lines, al_intra_h, al_last_h)

            if total_h <= box_h:
                return cur_a, a_lines, a_intra_h, a_last_h, cur_al, al_lines, al_intra_h, al_last_h, total_h

        cur_a -= 1

    # Absolute fallback
    cur_a = 14
    cur_al = 12
    f_art = load_font(font_path, cur_a)
    f_alb = load_font(font_path, cur_al)
    a_lines = wrap_text(artist, f_art, box_w, draw)
    al_lines = wrap_text(album, f_alb, box_w, draw)
    a_intra_h, a_last_h = get_font_metrics(f_art, cur_a)
    al_intra_h, al_last_h = get_font_metrics(f_alb, cur_al)
    inter_gap = int(cur_a * 0.25)
    total_h = calculate_block_h(a_lines, a_intra_h, a_last_h) + inter_gap + calculate_block_h(al_lines, al_intra_h, al_last_h)

    return cur_a, a_lines, a_intra_h, a_last_h, cur_al, al_lines, al_intra_h, al_last_h, total_h
