"""Intelligent balanced typography engine for CR80 cards."""

from pathlib import Path
from PIL import ImageDraw, ImageFont
import config

def load_font(font_path: str | None, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Loads a TTF/OTF font at specified pixel size."""
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, size_px)
        except OSError:
            pass
    return ImageFont.load_default()

def get_text_w(text: str, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]

def balance_wrap_2_lines(words: list[str], font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> list[str]:
    """
    Finds the cleanest word split across 2 lines by minimizing 
    the max line width and penalizing single-word orphans.
    """
    if len(words) <= 1:
        return [" ".join(words)]
    
    best_split = 1
    best_score = float("inf")
    
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        w1 = get_text_w(l1, font, draw)
        w2 = get_text_w(l2, font, draw)
        
        # Penalize leaving only 1 word on the second line if line 1 has multiple words
        orphan_penalty = 150 if (len(words[i:]) == 1 and len(words[:i]) > 1) else 0
        score = max(w1, w2) + orphan_penalty
        
        if score < best_score:
            best_score = score
            best_split = i
            
    return [" ".join(words[:best_split]), " ".join(words[best_split:])]

def fit_field(
    text: str,
    max_w: int,
    max_h: int,
    max_sz_px: int,
    min_sz_px: int,
    font_path: str | None,
    draw: ImageDraw.ImageDraw,
    prefer_single_line: bool = True
) -> tuple[int, list[str], int]:
    """
    Fits a single text field (Artist or Album):
    1. Tries single line from max_sz down to min_sz (or 75% max if prefer_single_line).
    2. If it won't fit on 1 line, balance-wraps into 2 lines.
    Returns (chosen_size_px, lines, total_height_px).
    """
    words = text.split()
    if not words:
        return min_sz_px, [""], 0

    # 1. Try single line first
    single_line_floor = min_sz_px if prefer_single_line else int(max_sz_px * 0.8)
    for sz in range(max_sz_px, single_line_floor - 1, -1):
        f = load_font(font_path, sz)
        w = get_text_w(text, f, draw)
        bb = draw.textbbox((0, 0), text, font=f)
        h = bb[3] - bb[1]
        if w <= max_w and h <= max_h:
            return sz, [text], h

    # 2. If it couldn't fit on 1 line, balance-wrap into 2 lines
    for sz in range(max_sz_px, min_sz_px - 1, -1):
        f = load_font(font_path, sz)
        lines = balance_wrap_2_lines(words, f, draw)
        
        w1 = get_text_w(lines[0], f, draw)
        w2 = get_text_w(lines[1], f, draw) if len(lines) > 1 else 0
        
        spacing = int(sz * 0.2)
        h1 = draw.textbbox((0, 0), lines[0], font=f)[3] - draw.textbbox((0, 0), lines[0], font=f)[1]
        h2 = (draw.textbbox((0, 0), lines[1], font=f)[3] - draw.textbbox((0, 0), lines[1], font=f)[1]) if len(lines) > 1 else 0
        total_h = h1 + h2 + spacing
        
        if max(w1, w2) <= max_w and total_h <= max_h:
            return sz, lines, total_h

    # 3. Fallback to minimum size wrapped
    f = load_font(font_path, min_sz_px)
    lines = balance_wrap_2_lines(words, f, draw)
    return min_sz_px, lines, int(min_sz_px * 2.2)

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
) -> tuple[int, list[str], int, list[str]]:
    """Sizes Artist and Album independently while ensuring they both fit within box_h."""
    # Allocate rough heights: Artist usually 1 line (35-40%), Album 1-2 lines (60-65%)
    artist_alloc_h = int(box_h * 0.42)
    album_alloc_h = box_h - artist_alloc_h
    
    a_sz, a_lines, a_h = fit_field(
        artist, box_w, artist_alloc_h, artist_max_px, artist_min_px, font_path, draw, prefer_single_line=True
    )
    
    # Remaining height dynamically given to Album
    remaining_h = box_h - a_h - int(a_sz * 0.25)
    
    al_sz, al_lines, al_h = fit_field(
        album, box_w, remaining_h, album_max_px, album_min_px, font_path, draw, prefer_single_line=True
    )
    
    return a_sz, a_lines, al_sz, al_lines
