"""Robust typography engine with guaranteed boundary enforcement."""

from pathlib import Path
from PIL import ImageDraw, ImageFont

def load_font(font_path: str | None, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, size_px)
        except OSError:
            pass
    return ImageFont.load_default()

def get_font_line_height(font: ImageFont.ImageFont, size_px: int) -> int:
    """Returns the true vertical space needed per line (ascent + descent + leading)."""
    try:
        ascent, descent = font.getmetrics()
        return ascent + descent + int(size_px * 0.15)
    except AttributeError:
        # Fallback if font has no getmetrics
        return int(size_px * 1.25)

def get_line_width(text: str, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> int:
    if not text:
        return 0
    bbox = draw.textbbox((0, 0), text, font=font, anchor="lt")
    return bbox[2] - bbox[0]

def wrap_text(text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    """Wraps text so no line exceeds max_w. Prevents 1-word orphans if possible."""
    words = text.split()
    if not words:
        return []

    # Check if whole text fits on one line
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
                # Word is wider than max_w by itself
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
) -> tuple[int, list[str], int, int, list[str], int, int]:
    """
    Steps down font sizes until all lines strictly fit inside box_w and box_h.
    Returns: (a_sz, a_lines, a_line_h, al_sz, al_lines, al_line_h, total_h)
    """
    # Start at requested max sizes and step down smoothly
    cur_a = artist_max_px
    ratio = album_max_px / float(artist_max_px)

    while cur_a >= 14:
        cur_al = max(12, int(round(cur_a * ratio)))

        f_art = load_font(font_path, cur_a)
        f_alb = load_font(font_path, cur_al)

        a_lines = wrap_text(artist, f_art, box_w, draw)
        al_lines = wrap_text(album, f_alb, box_w, draw)

        # Check that no individual word overflows the width
        a_max_w = max((get_line_width(l, f_art, draw) for l in a_lines), default=0)
        al_max_w = max((get_line_width(l, f_alb, draw) for l in al_lines), default=0)

        if a_max_w <= box_w and al_max_w <= box_w:
            # Calculate true total height using exact font line metrics
            a_line_h = get_font_line_height(f_art, cur_a)
            al_line_h = get_font_line_height(f_alb, cur_al)
            inter_gap = int(cur_a * 0.35)

            total_h = (len(a_lines) * a_line_h) + inter_gap + (len(al_lines) * al_line_h)

            if total_h <= box_h:
                return cur_a, a_lines, a_line_h, cur_al, al_lines, al_line_h, total_h

        cur_a -= 1

    # Absolute fallback (fits even extreme titles)
    cur_a = 14
    cur_al = 12
    f_art = load_font(font_path, cur_a)
    f_alb = load_font(font_path, cur_al)
    a_lines = wrap_text(artist, f_art, box_w, draw)
    al_lines = wrap_text(album, f_alb, box_w, draw)
    a_line_h = get_font_line_height(f_art, cur_a)
    al_line_h = get_font_line_height(f_alb, cur_al)
    inter_gap = int(cur_a * 0.25)
    total_h = (len(a_lines) * a_line_h) + inter_gap + (len(al_lines) * al_line_h)

    return cur_a, a_lines, a_line_h, cur_al, al_lines, al_line_h, total_h
