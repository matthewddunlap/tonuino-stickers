"""Dynamic font loading, line wrapping, and step-down text auto-fitting."""

import textwrap
from pathlib import Path
from PIL import ImageDraw, ImageFont

def load_font(font_path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Loads a TTF/OTF font at specified size, with fallback to default."""
    if font_path and Path(font_path).is_file():
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            pass
    return ImageFont.load_default()

def wrap_and_measure(
    text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw
) -> list[str]:
    """Wraps text so no line exceeds max_w."""
    words = text.split()
    if not words:
        return [""]
    
    lines = []
    current_line = []
    
    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) <= max_w:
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
    return lines

def fit_text_block(
    artist: str,
    album: str,
    box_w: int,
    box_h: int,
    font_path: str | None,
    draw: ImageDraw.ImageDraw,
    max_font_size: int = 42,
    min_font_size: int = 16,
) -> tuple[int, int, list[str], list[str]]:
    """Step-down font sizing until artist and album text fit inside box_w x box_h."""
    for artist_sz in range(max_font_size, min_font_size - 1, -2):
        album_sz = max(min_font_size, int(artist_sz * 0.85))
        
        f_artist = load_font(font_path, artist_sz)
        f_album = load_font(font_path, album_sz)
        
        artist_lines = wrap_and_measure(artist, f_artist, box_w, draw)
        album_lines = wrap_and_measure(album, f_album, box_w, draw)
        
        line_spacing = int(artist_sz * 0.25)
        
        # Calculate total height
        total_h = 0
        for line in artist_lines:
            bb = draw.textbbox((0, 0), line, font=f_artist)
            total_h += (bb[3] - bb[1]) + line_spacing
            
        total_h += int(artist_sz * 0.2)  # Extra gap between artist and album
        
        for line in album_lines:
            bb = draw.textbbox((0, 0), line, font=f_album)
            total_h += (bb[3] - bb[1]) + line_spacing
            
        if total_h <= box_h:
            return artist_sz, album_sz, artist_lines, album_lines

    # Fallback to minimums
    return min_font_size, min_font_size, [artist], [album]
