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

# --- Sticker Inset (Cutline dimensions) ---
STICKER_INSET_MM = 0.5
STICKER_WIDTH_MM = CARD_WIDTH_MM - (2 * STICKER_INSET_MM)          # 52.98 mm
STICKER_HEIGHT_MM = CARD_HEIGHT_MM - (2 * STICKER_INSET_MM)        # 84.60 mm
STICKER_CORNER_RADIUS_MM = CARD_CORNER_RADIUS_MM - STICKER_INSET_MM  # 2.68 mm

# --- Content Frame & Inset ---
# Insets art and text 2.0mm inside the cutline so the blade never clips the art
CONTENT_INSET_MM = 2.0
CONTENT_WIDTH_MM = STICKER_WIDTH_MM - (2 * CONTENT_INSET_MM)        # 48.98 mm
CONTENT_HEIGHT_MM = STICKER_HEIGHT_MM - (2 * CONTENT_INSET_MM)      # 80.60 mm

# Album Artwork is a true 1:1 square fitting the content width
ARTWORK_SIZE_MM = CONTENT_WIDTH_MM                                  # 48.98 x 48.98 mm
TEXT_AREA_HEIGHT_MM = CONTENT_HEIGHT_MM - ARTWORK_SIZE_MM          # 31.62 mm

# Physical Attachment Tabs (mm)
TAB_GAP_MM = 0.8

# Bleed Margins (mm)
BLEED_MM = 1.5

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
