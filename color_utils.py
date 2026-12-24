"""Color analysis and smart background palette generation."""

from PIL import Image

def get_perceived_luminance(rgb: tuple[int, int, int]) -> float:
    """Calculates relative perceived luminance using standard Rec. 601 formula."""
    r, g, b = rgb[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b

def sample_bottom_strip_color(img: Image.Image, strip_percent: float = 0.08) -> tuple[int, int, int]:
    """Samples the bottom strip of the image and returns its average RGB color."""
    w, h = img.size
    strip_h = max(2, int(h * strip_percent))
    strip = img.crop((0, h - strip_h, w, h)).convert("RGB")
    
    # Scale down to 1x1 to compute average pixel value fast
    pixel = strip.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    return pixel[:3]

def get_text_colors(bg_rgb: tuple[int, int, int]) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """Returns (primary_text_rgb, secondary_text_rgb) with sufficient contrast."""
    lum = get_perceived_luminance(bg_rgb)
    if lum > 140:
        # Dark text on light background
        primary = (26, 26, 26)       # Off-black
        secondary = (85, 85, 85)     # Charcoal / Muted
    else:
        # Light text on dark background
        primary = (245, 245, 245)    # Off-white
        secondary = (190, 190, 190)  # Light gray / Muted
    return primary, secondary
