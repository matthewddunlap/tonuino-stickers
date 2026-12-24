"""Card bitmap compositor with tight intra-section leading and boundary enforcement."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import config
from color_utils import sample_top_strip_color, get_text_colors
from typography import fit_card_text, load_font

def compose_card(
    artist: str,
    album: str,
    image_path: str,
    smart_bg: bool = False,
    font_path: str | None = None,
    artist_max_pt: float = 20.0,
    artist_min_pt: float = 8.0,
    album_max_pt: float = 17.0,
    album_min_pt: float = 7.0
) -> Image.Image:
    total_w_px = config.mm_to_px(config.CARD_WIDTH_MM + (2 * config.BLEED_MM))
    total_h_px = config.mm_to_px(config.CARD_HEIGHT_MM + (2 * config.BLEED_MM))
    
    margin_x_px = config.mm_to_px(config.BLEED_MM + config.STICKER_INSET_MM + config.CONTENT_INSET_MM)
    margin_y_px = config.mm_to_px(config.BLEED_MM + config.STICKER_INSET_MM + config.CONTENT_INSET_MM)
    
    content_w_px = config.mm_to_px(config.CONTENT_WIDTH_MM)
    art_size_px = config.mm_to_px(config.ARTWORK_SIZE_MM)
    text_h_px = config.mm_to_px(config.TEXT_AREA_HEIGHT_MM)

    # 1. Load cover art & square crop (100% intact)
    try:
        cover_raw = Image.open(image_path).convert("RGB")
    except Exception as e:
        print(f"[Warning] Could not load image '{image_path}': {e}. Using placeholder.")
        cover_raw = Image.new("RGB", (600, 600), (200, 200, 200))

    cover_resized = ImageOps.fit(cover_raw, (art_size_px, art_size_px), Image.Resampling.LANCZOS)

    # 2. Background color selection
    bg_rgb = sample_top_strip_color(cover_raw) if smart_bg else (255, 255, 255)
    primary_rgb, secondary_rgb = get_text_colors(bg_rgb)

    # 3. Canvas base & paste cover art at the bottom
    card_img = Image.new("RGB", (total_w_px, total_h_px), bg_rgb)
    art_y_px = margin_y_px + text_h_px
    card_img.paste(cover_resized, (margin_x_px, art_y_px))

    draw = ImageDraw.Draw(card_img)

    # 4. Text Area Boundary
    pad_x_px = config.mm_to_px(2.0)
    pad_y_px = config.mm_to_px(2.0)

    text_box_x = margin_x_px + pad_x_px
    text_box_y = margin_y_px + pad_y_px
    text_box_w = content_w_px - (2 * pad_x_px)
    text_box_h = text_h_px - (2 * pad_y_px)

    px_per_pt = config.DPI / 72.0

    # Fit typography inside text_box_w and text_box_h
    (
        a_sz, a_lines, a_intra_h, a_last_h,
        al_sz, al_lines, al_intra_h, al_last_h,
        total_h
    ) = fit_card_text(
        artist=artist,
        album=album,
        box_w=text_box_w,
        box_h=text_box_h,
        font_path=font_path,
        draw=draw,
        artist_max_px=int(round(artist_max_pt * px_per_pt)),
        artist_min_px=int(round(artist_min_pt * px_per_pt)),
        album_max_px=int(round(album_max_pt * px_per_pt)),
        album_min_px=int(round(album_min_pt * px_per_pt)),
    )

    f_artist = load_font(font_path, a_sz)
    f_album = load_font(font_path, al_sz)

    # 5. Render Text with True Vertical Centering
    vertical_offset = max(0, (text_box_h - total_h) // 2)
    cursor_y = text_box_y + vertical_offset

    # Draw artist lines (tight intra-line advance)
    for i, line in enumerate(a_lines):
        draw.text((text_box_x, cursor_y), line, font=f_artist, fill=primary_rgb, anchor="lt")
        if i < len(a_lines) - 1:
            cursor_y += a_intra_h
        else:
            cursor_y += a_last_h

    # Spacious gap between Artist and Album
    cursor_y += int(a_sz * 0.35)

    # Draw album lines (tight intra-line advance)
    for i, line in enumerate(al_lines):
        draw.text((text_box_x, cursor_y), line, font=f_album, fill=secondary_rgb, anchor="lt")
        if i < len(al_lines) - 1:
            cursor_y += al_intra_h
        else:
            cursor_y += al_last_h

    return card_img
