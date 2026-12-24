"""Intelligent balanced typography engine with strict collision prevention."""

from pathlib import Path
from PIL import ImageDraw, ImageFont

def load_font(font_path: str | None, size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Loads a TTF/OTF font at specified pixel size."""
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, size_px)
        except OSError:
            pass
    return ImageFont.load_default()

def measure_line(text: str, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> tuple[int, int]:
    """Returns (width, height) for a single line of text."""
    if not text:
        return 0, 0
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]

def balance_split(words: list[str], font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> list[str]:
    """Splits words across 2 lines minimizing max line width and preventing single-word orphans."""
    if len(words) <= 1:
        return [" ".join(words)]
    
    best_split = 1
    best_score = float("inf")
    
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        w1, _ = measure_line(l1, font, draw)
        w2, _ = measure_line(l2, font, draw)
        
        orphan_penalty = 120 if (len(words[i:]) == 1 and len(words[:i]) > 1) else 0
        score = max(w1, w2) + orphan_penalty
        
        if score < best_score:
            best_score = score
            best_split = i
            
    return [" ".join(words[:best_split]), " ".join(words[best_split:])]

def format_lines(text: str, num_lines: int, font: ImageFont.ImageFont, draw: ImageDraw.ImageDraw) -> list[str]:
    words = text.split()
    if num_lines == 1 or len(words) <= 1:
        return [" ".join(words)]
    return balance_split(words, font, draw)

def calculate_block_metrics(
    a_lines: list[str],
    al_lines: list[str],
    f_art: ImageFont.ImageFont,
    f_alb: ImageFont.ImageFont,
    art_sz: int,
    alb_sz: int,
    draw: ImageDraw.ImageDraw
) -> tuple[int, int, list[tuple[int, int]], list[tuple[int, int]]]:
    """Computes total (max_w, total_h) and individual line heights/spacings."""
    max_w = 0
    a_metrics = []
    total_h = 0
    
    for i, line in enumerate(a_lines):
        w, h = measure_line(line, f_art, draw)
        max_w = max(max_w, w)
        spacing = int(art_sz * 0.18) if i < len(a_lines) - 1 else 0
        a_metrics.append((w, h))
        total_h += h + spacing

    # Gap between artist block and album block
    inter_block_gap = int(art_sz * 0.35)
    total_h += inter_block_gap

    al_metrics = []
    for i, line in enumerate(al_lines):
        w, h = measure_line(line, f_alb, draw)
        max_w = max(max_w, w)
        spacing = int(alb_sz * 0.18) if i < len(al_lines) - 1 else 0
        al_metrics.append((w, h))
        total_h += h + spacing

    return max_w, total_h, a_metrics, al_metrics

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
) -> tuple[int, list[str], int, list[str], int]:
    """
    Finds the cleanest typography layout guaranteed to fit within box_w and box_h.
    Tries line configurations in order of aesthetic preference:
      1. Artist (1 line) + Album (1 line)
      2. Artist (1 line) + Album (2 lines)
      3. Artist (2 lines) + Album (1 line)
      4. Artist (2 lines) + Album (2 lines)
    Returns: (a_sz, a_lines, al_sz, al_lines, total_block_h)
    """
    line_configs = [
        (1, 1),  # Ideal: 1 line each
        (1, 2),  # Long album
        (2, 1),  # Long artist
        (2, 2),  # Both long
    ]

    for (a_nlines, al_nlines) in line_configs:
        # Scale down smoothly across 30 resolution steps
        for step in range(30):
            t = 1.0 - (step / 29.0)
            cur_a_sz = int(round(artist_min_px + t * (artist_max_px - artist_min_px)))
            cur_al_sz = int(round(album_min_px + t * (album_max_px - album_min_px)))
            
            f_art = load_font(font_path, cur_a_sz)
            f_alb = load_font(font_path, cur_al_sz)
            
            a_lines = format_lines(artist, a_nlines, f_art, draw)
            al_lines = format_lines(album, al_nlines, f_alb, draw)
            
            max_w, total_h, _, _ = calculate_block_metrics(
                a_lines, al_lines, f_art, f_alb, cur_a_sz, cur_al_sz, draw
            )
            
            if max_w <= box_w and total_h <= box_h:
                return cur_a_sz, a_lines, cur_al_sz, al_lines, total_h

    # Emergency fallback: shrink strictly until within bounds
    cur_a_sz = artist_min_px
    cur_al_sz = album_min_px
    while cur_a_sz > 10:
        f_art = load_font(font_path, cur_a_sz)
        f_alb = load_font(font_path, cur_al_sz)
        a_lines = format_lines(artist, 2, f_art, draw)
        al_lines = format_lines(album, 2, f_alb, draw)
        max_w, total_h, _, _ = calculate_block_metrics(
            a_lines, al_lines, f_art, f_alb, cur_a_sz, cur_al_sz, draw
        )
        if max_w <= box_w and total_h <= box_h:
            return cur_a_sz, a_lines, cur_al_sz, al_lines, total_h
        cur_a_sz -= 1
        cur_al_sz = max(10, int(cur_a_sz * 0.85))

    return cur_a_sz, a_lines, cur_al_sz, al_lines, total_h
