"""Cutline SVG generator with 4 hard-coded attachment tabs per card."""

from pathlib import Path
import config

def get_tabbed_card_path(
    x_min: float,
    y_min: float,
    x_max: float,
    y_max: float,
    r: float,
    gap: float = config.TAB_GAP_MM
) -> str:
    """
    Constructs an SVG path string for a rounded rectangle with 4 physical attachment
    tabs (uncut gaps) centered on the top, right, bottom, and left edges.
    Corners are rendered as smooth cubic Bezier curves.
    """
    center_x = (x_min + x_max) / 2.0
    center_y = (y_min + y_max) / 2.0
    half_gap = gap / 2.0
    
    # Cubic Bezier control point constant for circular arcs: (4/3)*(sqrt(2)-1) ≈ 0.55228475
    k = r * 0.55228475

    # 1. Top-Right Section (from top-center past tab, around TR corner, to right-center before tab)
    s1 = (
        f"M {center_x + half_gap:.4f},{y_min:.4f} "
        f"L {x_max - r:.4f},{y_min:.4f} "
        f"C {x_max - r + k:.4f},{y_min:.4f} {x_max:.4f},{y_min + r - k:.4f} {x_max:.4f},{y_min + r:.4f} "
        f"L {x_max:.4f},{center_y - half_gap:.4f}"
    )

    # 2. Bottom-Right Section (from right-center past tab, around BR corner, to bottom-center before tab)
    s2 = (
        f"M {x_max:.4f},{center_y + half_gap:.4f} "
        f"L {x_max:.4f},{y_max - r:.4f} "
        f"C {x_max:.4f},{y_max - r + k:.4f} {x_max - r + k:.4f},{y_max:.4f} {x_max - r:.4f},{y_max:.4f} "
        f"L {center_x + half_gap:.4f},{y_max:.4f}"
    )

    # 3. Bottom-Left Section (from bottom-center past tab, around BL corner, to left-center before tab)
    s3 = (
        f"M {center_x - half_gap:.4f},{y_max:.4f} "
        f"L {x_min + r:.4f},{y_max:.4f} "
        f"C {x_min + r - k:.4f},{y_max:.4f} {x_min:.4f},{y_max - r + k:.4f} {x_min:.4f},{y_max - r:.4f} "
        f"L {x_min:.4f},{center_y + half_gap:.4f}"
    )

    # 4. Top-Left Section (from left-center past tab, around TL corner, to top-center before tab)
    s4 = (
        f"M {x_min:.4f},{center_y - half_gap:.4f} "
        f"L {x_min:.4f},{y_min + r:.4f} "
        f"C {x_min:.4f},{y_min + r - k:.4f} {x_min + r - k:.4f},{y_min:.4f} {x_min + r:.4f},{y_min:.4f} "
        f"L {center_x - half_gap:.4f},{y_min:.4f}"
    )

    return f"{s1} {s2} {s3} {s4}"

def generate_cutline_svg(output_path: str | Path, reg_offset_mm: float = 10.0, tab_gap_mm: float = config.TAB_GAP_MM):
    """
    Generates an Inkscape-native SVG with:
      - 4 physical attachment tabs per card (no stroke-dasharray needed).
      - Dedicated 'Cut' layer with clean linecap and joins.
      - Dedicated 'Registration' layer recognized by inkscape-silhouette.
    """
    cut_paths = []
    card_id = 0

    for r in range(config.GRID_ROWS):
        for c in range(config.GRID_COLS):
            # Calculate coordinates with 0.5mm inset
            x_min = config.GRID_OFFSET_X_MM + (c * (config.CARD_WIDTH_MM + config.GRID_GAP_X_MM)) + config.STICKER_INSET_MM
            y_min = config.GRID_OFFSET_Y_MM + (r * (config.CARD_HEIGHT_MM + config.GRID_GAP_Y_MM)) + config.STICKER_INSET_MM
            x_max = x_min + config.STICKER_WIDTH_MM
            y_max = y_min + config.STICKER_HEIGHT_MM

            d = get_tabbed_card_path(
                x_min=x_min,
                y_min=y_min,
                x_max=x_max,
                y_max=y_max,
                r=config.STICKER_CORNER_RADIUS_MM,
                gap=tab_gap_mm
            )

            path_elem = (
                f'    <path id="Path{card_id}" d="{d}" '
                f'style="fill:none;fill-opacity:0;stroke:#ff0000;stroke-width:0.1;'
                f'stroke-linecap:round;stroke-linejoin:round;stroke-opacity:1" />'
            )
            cut_paths.append(path_elem)
            card_id += 1

    # Silhouette Type-1 Registration Marks
    mark_len = 20.0
    square_sz = 5.0
    x_left = reg_offset_mm
    x_right = config.SHEET_WIDTH_MM - reg_offset_mm
    y_top = reg_offset_mm
    y_bottom = config.SHEET_HEIGHT_MM - reg_offset_mm

    reg_marks = [
        f'    <rect x="{x_left:.4f}" y="{y_top:.4f}" width="{square_sz:.4f}" height="{square_sz:.4f}" fill="#000000" stroke="none" />',
        f'    <path d="M {x_right - mark_len:.4f},{y_top:.4f} L {x_right:.4f},{y_top:.4f} L {x_right:.4f},{y_top + mark_len:.4f}" fill="none" stroke="#000000" stroke-width="0.5" stroke-linecap="square" />',
        f'    <path d="M {x_left:.4f},{y_bottom - mark_len:.4f} L {x_left:.4f},{y_bottom:.4f} L {x_left + mark_len:.4f},{y_bottom:.4f}" fill="none" stroke="#000000" stroke-width="0.5" stroke-linecap="square" />'
    ]

    svg_content = f"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
     width="{config.SHEET_WIDTH_MM}mm"
     height="{config.SHEET_HEIGHT_MM}mm"
     viewBox="0 0 {config.SHEET_WIDTH_MM} {config.SHEET_HEIGHT_MM}"
     version="1.1">

  <!-- Registration Marks Layer (Recognized by inkscape-silhouette) -->
  <g inkscape:groupmode="layer" inkscape:label="Registration" id="layer_registration">
{chr(10).join(reg_marks)}
  </g>

  <!-- Cut Layer with 4 Attachment Tabs per Card -->
  <g inkscape:groupmode="layer" inkscape:label="Cut" id="layer_cut">
{chr(10).join(cut_paths)}
  </g>
</svg>
"""
    Path(output_path).write_text(svg_content, encoding="utf-8")
    print(f"[SVG] Saved tabbed cutlines (4 tabs/card, {tab_gap_mm}mm gap) -> {output_path}")
