"""Card bitmap compositor with inset art protection, bleed, and typography."""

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
    artist_max_pt: float = 12.0,
    artist_min_pt: float = 7.0,
    album_max_pt: float = 11.0,
    album_min_pt: float = 6.5
) -> Image.Image:
    """
    Builds a CR80 card image at 300 DPI:
      - Album art & text are inset 2.0mm inside the cutline (100% uncropped).
      - Background color floods the 2.0mm margin and extends outward as bleed.
    """
    total_w_px = config.mm_to_px(config.CARD_WIDTH_MM + (2 * config.BLEED_MM))
    total_h_px = config.mm_to_px(config.CARD_HEIGHT_MM + (2 * config.BLEED_MM))
    
    # Distance from outer bitmap edge to content frame:
    # Bleed (1.5mm) + Sticker Inset (0.5mm) + Content Inset (2.0mm) = 4.0mm
    margin_x_px = config.mm_to_px(config.BLEED_MM + config.STICKER_INSET_MM + config.CONTENT_INSET_MM)
    margin_y_px = config.mm_to_px(config.BLEED_MM + config.STICKER_INSET_MM + config.CONTENT_INSET_MM)
    
    content_w_px = config.mm_to_px(config.CONTENT_WIDTH_MM)
    art_size_px = config.mm_to_px(config.ARTWORK_SIZE_MM)
    text_h_px = config.mm_to_px(config.TEXT_AREA_HEIGHT_MM)

    # 1. Load cover art & square crop to 1:1 (preserves 100% of the image)
    try:
        cover_raw = Image.open(image_path).convert("RGB")
    except Exception as e:
        print(f"[Warning] Could not load image '{image_path}': {e}. Using placeholder.")
        cover_raw = Image.new("RGB", (600, 600), (200, 200, 200))

    cover_resized = ImageOps.fit(cover_raw, (art_size_px, art_size_px), Image.Resampling.LANCZOS)

    # 2. Background color selection
    bg_rgb = sample_top_strip_color(cover_raw) if smart_bg else (255, 255, 255)
    primary_rgb, secondary_rgb = get_text_colors(bg_rgb)

    # 3. Canvas base (floods entire card + 2mm margin + bleed with bg color)
    card_img = Image.new("RGB", (total_w_px, total_h_px), bg_rgb)
    
    # Paste square album cover at the bottom of the content frame
    art_y_px = margin_y_px + text_h_px
    card_img.paste(cover_resized, (margin_x_px, art_y_px))

    draw = ImageDraw.Draw(card_img)

    # 4. Text Area Boundary (Top of content frame)
    px_per_pt = config.DPI / 72.0
    
    # Internal text padding (1.5mm) so text does not press against the content boundary
    inner_pad_px = config.mm_to_px(1.5)
    text_box_x = margin_x_px + inner_pad_px
    text_box_y = margin_y_px + inner_pad_px
    text_box_w = content_w_px - (2 * inner_pad_px)
    text_box_h = text_h_px - (2 * inner_pad_px)

    # Fit artist and album independently with balanced wrapping
    a_size, a_lines, al_size, al_lines = fit_card_text(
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

    f_artist = load_font(font_path, a_size)
    f_album = load_font(font_path, al_size)

    # 5. Render Text
    cursor_y = text_box_y
    for line in a_lines:
        bb = draw.textbbox((0, 0), line, font=f_artist)
        line_h = bb[3] - bb[1]
        draw.text((text_box_x, cursor_y), line, font=f_artist, fill=primary_rgb)
        cursor_y += line_h + int(a_size * 0.20)

    cursor_y += int(a_size * 0.15)

    for line in al_lines:
        bb = draw.textbbox((0, 0), line, font=f_album)
        line_h = bb[3] - bb[1]
        draw.text((text_box_x, cursor_y), line, font=f_album, fill=secondary_rgb)
        cursor_y += line_h + int(al_size * 0.20)

    return card_img
