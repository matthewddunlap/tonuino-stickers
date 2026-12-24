"""ReportLab PDF sheet layout engine for 3x2 CR80 grid imposition."""

from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
import config

def build_pdf_sheets(
    card_images: list[Image.Image],
    output_pdf_path: str | Path,
    reg_marks_image_path: str | None = None
):
    """Lays out card images onto a Letter PDF, 6 per page, matching SVG cutlines."""
    page_w_pt = config.mm_to_pt(config.SHEET_WIDTH_MM)
    page_h_pt = config.mm_to_pt(config.SHEET_HEIGHT_MM)
    
    c = canvas.Canvas(str(output_pdf_path), pagesize=(page_w_pt, page_h_pt))
    cards_per_page = config.GRID_COLS * config.GRID_ROWS
    
    # Temporary directory to store card bitmaps for ReportLab embedding
    temp_dir = Path("./.temp_cards")
    temp_dir.mkdir(exist_ok=True)
    
    total_cards = len(card_images)
    total_pages = (total_cards + cards_per_page - 1) // cards_per_page
    
    card_idx = 0
    for page_num in range(total_pages):
        # 1. Draw optional registration marks background first
        if reg_marks_image_path and Path(reg_marks_image_path).is_file():
            c.drawImage(
                reg_marks_image_path,
                0, 0,
                width=page_w_pt,
                height=page_h_pt,
                preserveAspectRatio=True
            )
            
        # 2. Draw 3x2 Grid
        for r in range(config.GRID_ROWS):
            for col in range(config.GRID_COLS):
                if card_idx >= total_cards:
                    break
                
                # ReportLab (0,0) is bottom-left; convert from top-left SVG coordinates
                x_mm = config.GRID_OFFSET_X_MM + (col * (config.CARD_WIDTH_MM + config.GRID_GAP_X_MM))
                y_from_top_mm = config.GRID_OFFSET_Y_MM + (r * (config.CARD_HEIGHT_MM + config.GRID_GAP_Y_MM))
                
                # Adjust for bleed extension
                draw_x_pt = config.mm_to_pt(x_mm - config.BLEED_MM)
                draw_y_top_pt = page_h_pt - config.mm_to_pt(y_from_top_mm - config.BLEED_MM)
                card_w_pt = config.mm_to_pt(config.CARD_WIDTH_MM + (2 * config.BLEED_MM))
                card_h_pt = config.mm_to_pt(config.CARD_HEIGHT_MM + (2 * config.BLEED_MM))
                draw_y_pt = draw_y_top_pt - card_h_pt
                
                # Save temp image for reportlab
                temp_card_path = temp_dir / f"card_{card_idx}.png"
                card_images[card_idx].save(temp_card_path, format="PNG")
                
                c.drawImage(
                    str(temp_card_path),
                    draw_x_pt,
                    draw_y_pt,
                    width=card_w_pt,
                    height=card_h_pt
                )
                card_idx += 1
                
        c.showPage()
        
    c.save()
    
    # Cleanup temp cards
    for f in temp_dir.glob("card_*.png"):
        f.unlink()
    temp_dir.rmdir()
    
    print(f"[PDF] Saved {total_pages} page(s) -> {output_pdf_path}")
