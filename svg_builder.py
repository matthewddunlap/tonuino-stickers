"""Cutline SVG generator compatible with Inkscape and inkscape-silhouette."""

from pathlib import Path
import config

def generate_cutline_svg(output_path: str | Path):
    """Generates an SVG file with a 3x2 grid of CR80 rounded cut rectangles."""
    svg_elements = []
    
    for r in range(config.GRID_ROWS):
        for c in range(config.GRID_COLS):
            x = config.GRID_OFFSET_X_MM + (c * (config.CARD_WIDTH_MM + config.GRID_GAP_X_MM))
            y = config.GRID_OFFSET_Y_MM + (r * (config.CARD_HEIGHT_MM + config.GRID_GAP_Y_MM))
            
            rect = (
                f'  <rect x="{x:.3f}mm" y="{y:.3f}mm" '
                f'width="{config.CARD_WIDTH_MM:.3f}mm" '
                f'height="{config.CARD_HEIGHT_MM:.3f}mm" '
                f'rx="{config.CARD_CORNER_RADIUS_MM:.3f}mm" '
                f'ry="{config.CARD_CORNER_RADIUS_MM:.3f}mm" '
                f'fill="none" stroke="#FF0000" stroke-width="0.1mm" />'
            )
            svg_elements.append(rect)
            
    svg_content = f"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg xmlns="http://www.w3.org/2000/svg"
     width="{config.SHEET_WIDTH_MM}mm"
     height="{config.SHEET_HEIGHT_MM}mm"
     viewBox="0 0 {config.SHEET_WIDTH_MM} {config.SHEET_HEIGHT_MM}"
     version="1.1">
  <g id="cutlines">
{chr(10).join(svg_elements)}
  </g>
</svg>
"""
    Path(output_path).write_text(svg_content, encoding="utf-8")
    print(f"[SVG] Saved cutlines template -> {output_path}")
