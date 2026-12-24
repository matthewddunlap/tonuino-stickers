"""Configuration constants for CR80 stickers and US Letter print layout."""

# Resolution
DPI = 300
MM_TO_INCH = 1.0 / 25.4
PT_PER_MM = 72.0 / 25.4  # ReportLab points per mm

# Sheet Dimensions: US Letter (mm)
SHEET_WIDTH_MM = 215.9
SHEET_HEIGHT_MM = 279.4

# CR80 Card Dimensions (mm)
CARD_WIDTH_MM = 53.98
CARD_HEIGHT_MM = 85.60
CARD_CORNER_RADIUS_MM = 3.18  # 1/8 inch standard corner radius

# Album Artwork Dimensions (1:1 square, fills top of card)
ARTWORK_SIZE_MM = CARD_WIDTH_MM  # 53.98 x 53.98 mm
TEXT_AREA_HEIGHT_MM = CARD_HEIGHT_MM - ARTWORK_SIZE_MM  # 31.62 mm

# Bleed & Inset Margins (mm)
BLEED_MM = 1.5           # Extra printed border outside the cutline
TEXT_SAFE_MARGIN_MM = 3.0 # Inset from card edge to avoid rounded corners

# Grid Imposition (3 columns x 2 rows = 6 cards)
GRID_COLS = 3
GRID_ROWS = 2
GRID_GAP_X_MM = 6.0
GRID_GAP_Y_MM = 8.0

# Center the 3x2 grid on the sheet
TOTAL_GRID_W_MM = (GRID_COLS * CARD_WIDTH_MM) + ((GRID_COLS - 1) * GRID_GAP_X_MM)
TOTAL_GRID_H_MM = (GRID_ROWS * CARD_HEIGHT_MM) + ((GRID_ROWS - 1) * GRID_GAP_Y_MM)
GRID_OFFSET_X_MM = (SHEET_WIDTH_MM - TOTAL_GRID_W_MM) / 2.0
GRID_OFFSET_Y_MM = (SHEET_HEIGHT_MM - TOTAL_GRID_H_MM) / 2.0

# Helper unit converters
def mm_to_px(mm: float, dpi: int = DPI) -> int:
    return int(round(mm * MM_TO_INCH * dpi))

def mm_to_pt(mm: float) -> float:
    return mm * PT_PER_MM
