"""Configuration constants for CR80 stickers and US Letter print layout."""

# Resolution
DPI = 300
MM_TO_INCH = 1.0 / 25.4
PT_PER_MM = 72.0 / 25.4

# Sheet Dimensions: US Letter (mm)
SHEET_WIDTH_MM = 215.9
SHEET_HEIGHT_MM = 279.4

# CR80 Card Dimensions (mm)
CARD_WIDTH_MM = 53.98
CARD_HEIGHT_MM = 85.60
CARD_CORNER_RADIUS_MM = 3.18

# --- Sticker Inset (0.5mm all around) ---
STICKER_INSET_MM = 0.5
STICKER_WIDTH_MM = CARD_WIDTH_MM - (2 * STICKER_INSET_MM)          # 52.98 mm
STICKER_HEIGHT_MM = CARD_HEIGHT_MM - (2 * STICKER_INSET_MM)        # 84.60 mm
STICKER_CORNER_RADIUS_MM = CARD_CORNER_RADIUS_MM - STICKER_INSET_MM  # 2.68 mm

# --- Physical Attachment Tabs (mm) ---
# Physical uncut gap at the center of each of the 4 edges
TAB_GAP_MM = 0.8  # 0.8mm is sturdy on sheet but peels effortlessly

# Album Artwork Dimensions (1:1 square, fills bottom of card)
ARTWORK_SIZE_MM = CARD_WIDTH_MM
TEXT_AREA_HEIGHT_MM = CARD_HEIGHT_MM - ARTWORK_SIZE_MM

# Bleed & Inset Margins (mm)
BLEED_MM = 1.5
TEXT_SAFE_MARGIN_MM = 3.0

# Grid Imposition (3 columns x 2 rows = 6 cards)
GRID_COLS = 3
GRID_ROWS = 2
GRID_GAP_X_MM = 6.0
GRID_GAP_Y_MM = 8.0

TOTAL_GRID_W_MM = (GRID_COLS * CARD_WIDTH_MM) + ((GRID_COLS - 1) * GRID_GAP_X_MM)
TOTAL_GRID_H_MM = (GRID_ROWS * CARD_HEIGHT_MM) + ((GRID_ROWS - 1) * GRID_GAP_Y_MM)
GRID_OFFSET_X_MM = (SHEET_WIDTH_MM - TOTAL_GRID_W_MM) / 2.0
GRID_OFFSET_Y_MM = (SHEET_HEIGHT_MM - TOTAL_GRID_H_MM) / 2.0

def mm_to_px(mm: float, dpi: int = DPI) -> int:
    return int(round(mm * MM_TO_INCH * dpi))

def mm_to_pt(mm: float) -> float:
    return mm * PT_PER_MM
