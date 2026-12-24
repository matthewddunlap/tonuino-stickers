"""Card bitmap compositor with bleed, art scaling, and typography."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import config
from color_utils import sample_top_strip_color, get_text_colors
from typography import fit_text_block, load_font

def compose_card(
    artist: str,
    album: str,
    image_path: str,
    smart_bg: bool = False,
    font_path: str | None = None,
    max_font_pt: float = 11.0,
    min_font_pt: float = 6.5
) -> Image.Image:
    """
    Builds a single CR80 card image (Text on Top, Cover on Bottom) at 300 DPI.
    Font sizes are specified in typographic points (pt).
    """
    total_w_px = config.mm_to_px(config.CARD_WIDTH_MM + (2 * config.BLEED_MM))
    total_h_px = config.mm_to_px(config.CARD_HEIGHT_MM + (2 * config.BLEED_MM))
    bleed_px = config.mm_to_px(config.BLEED_MM)
    
    # Boundary split between text and art
    text_unbled_h_px = config.mm_to_px(config.TEXT_AREA_HEIGHT_MM)
    dividing_y_px = bleed_px + text_unbled_h_px
    
    # 1. Load cover art & square crop
    try:
        cover_raw = Image.open(image_path).convert("RGB")
    except Exception as e:
        print(f"[Warning] Could not load image '{image_path}': {e}. Using placeholder.")
        cover_raw = Image.new("RGB", (600, 600), (200, 200, 200))

    # Art fills from the dividing line to the bottom bleed
    art_w_px = total_w_px
    art_h_px = total_h_px - dividing_y_px
    cover_cropped = ImageOps.fit(cover_raw, (art_w_px, art_h_px), Image.Resampling.LANCZOS)
    
    # 2. Background color selection
    if smart_bg:
        # Sample TOP strip of art touching the text zone
        bg_rgb = sample_top_strip_color(cover_raw)
    else:
        bg_rgb = (255, 255, 255)  # Clean white default
        
    primary_rgb, secondary_rgb = get_text_colors(bg_rgb)
    
    # 3. Canvas base & draw cover on bottom
    card_img = Image.new("RGB", (total_w_px, total_h_px), bg_rgb)
    card_img.paste(cover_cropped, (0, dividing_y_px))
    
    draw = ImageDraw.Draw(card_img)
    
    # 4. Text Area Boundary (Top of card)
    margin_px = config.mm_to_px(config.TEXT_SAFE_MARGIN_MM)
    text_box_x = bleed_px + margin_px
    text_box_y = bleed_px + margin_px
    text_box_w = total_w_px - (2 * (bleed_px + margin_px))
    text_box_h = text_unbled_h_px - (2 * margin_px)
    
    # Convert pt to 300 DPI pixels (1 pt = DPI / 72 pixels)
    px_per_pt = config.DPI / 72.0
    max_font_px = int(round(max_font_pt * px_per_pt))
    min_font_px = int(round(min_font_pt * px_per_pt))
    
    # Auto-fit typography
    a_size, al_size, a_lines, al_lines = fit_text_block(
        artist=artist,
        album=album,
        box_w=text_box_w,
        box_h=text_box_h,
        font_path=font_path,
        draw=draw,
        max_font_size=max_font_px,
        min_font_size=min_font_px
    )
    
    f_artist = load_font(font_path, a_size)
    f_album = load_font(font_path, al_size)
    
    # 5. Render Text
    cursor_y = text_box_y
    for line in a_lines:
        bb = draw.textbbox((0, 0), line, font=f_artist)
        line_h = bb[3] - bb[1]
        draw.text((text_box_x, cursor_y), line, font=f_artist, fill=primary_rgb)
        cursor_y += line_h + int(a_size * 0.25)
        
    cursor_y += int(a_size * 0.15)  # Visual gap
    
    for line in al_lines:
        bb = draw.textbbox((0, 0), line, font=f_album)
        line_h = bb[3] - bb[1]
        draw.text((text_box_x, cursor_y), line, font=f_album, fill=secondary_rgb)
        cursor_y += line_h + int(al_size * 0.25)
        
    return card_img
