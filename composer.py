"""Card bitmap compositor with bleed, art scaling, and typography."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import config
from color_utils import sample_bottom_strip_color, get_text_colors
from typography import fit_text_block, load_font

def compose_card(
    artist: str,
    album: str,
    image_path: str,
    smart_bg: bool = False,
    font_path: str | None = None
) -> Image.Image:
    """Builds a single CR80 card image including bleed at 300 DPI."""
    total_w_px = config.mm_to_px(config.CARD_WIDTH_MM + (2 * config.BLEED_MM))
    total_h_px = config.mm_to_px(config.CARD_HEIGHT_MM + (2 * config.BLEED_MM))
    bleed_px = config.mm_to_px(config.BLEED_MM)
    
    # 1. Load & square-crop artwork
    try:
        cover_raw = Image.open(image_path).convert("RGB")
    except Exception as e:
        print(f"[Warning] Could not load image '{image_path}': {e}. Using placeholder.")
        cover_raw = Image.new("RGB", (600, 600), (200, 200, 200))
        
    art_w_px = total_w_px
    art_h_px = config.mm_to_px(config.ARTWORK_SIZE_MM + config.BLEED_MM)
    cover_cropped = ImageOps.fit(cover_raw, (art_w_px, art_h_px), Image.Resampling.LANCZOS)
    
    # 2. Determine background color
    if smart_bg:
        bg_rgb = sample_bottom_strip_color(cover_raw)
    else:
        bg_rgb = (255, 255, 255)  # Clean white default
        
    primary_rgb, secondary_rgb = get_text_colors(bg_rgb)
    
    # 3. Canvas base
    card_img = Image.new("RGB", (total_w_px, total_h_px), bg_rgb)
    draw = ImageDraw.Draw(card_img)
    
    # Paste album art (top + top/left/right bleeds)
    card_img.paste(cover_cropped, (0, 0))
    
    # 4. Text Area Boundary
    margin_px = config.mm_to_px(config.TEXT_SAFE_MARGIN_MM)
    text_box_x = bleed_px + margin_px
    text_box_y = art_h_px + margin_px
    text_box_w = total_w_px - (2 * (bleed_px + margin_px))
    text_box_h = total_h_px - art_h_px - bleed_px - (2 * margin_px)
    
    # Auto-fit typography
    a_size, al_size, a_lines, al_lines = fit_text_block(
        artist, album, text_box_w, text_box_h, font_path, draw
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
