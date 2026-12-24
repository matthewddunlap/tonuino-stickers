"""CLI entry point for CR80 Album Cover Sticker Generator."""

import argparse
import csv
from pathlib import Path
from composer import compose_card
from pdf_builder import build_pdf_sheets
from svg_builder import generate_cutline_svg

def parse_args():
    parser = argparse.ArgumentParser(description="Generate CR80 Album Stickers (PDF + Cutline SVG)")
    parser.add_argument("--csv", required=True, help="Path to input CSV (columns: artist, album, image_path)")
    parser.add_argument("--font", default=None, help="Path to TTF/OTF font file")
    parser.add_argument("--smart-bg", action="store_true", help="Sample album art top strip for background color")
    parser.add_argument("--reg-marks", default=None, help="Path to registration mark JPG image")
    parser.add_argument("--out-pdf", default="stickers.pdf", help="Output PDF file path")
    parser.add_argument("--out-svg", default="cutlines.svg", help="Output SVG cutline file path")
    
    # Font controls (in points)
    parser.add_argument("--max-font", type=float, default=11.0, help="Maximum font size in points (default: 11.0)")
    parser.add_argument("--min-font", type=float, default=6.5, help="Minimum font size in points (default: 6.5)")
    
    return parser.parse_args()

def main():
    args = parse_args()
    csv_path = Path(args.csv)
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    # 1. Read CSV records
    records = []
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append({
                "artist": row.get("artist", "Unknown Artist").strip(),
                "album": row.get("album", "Unknown Album").strip(),
                "image_path": row.get("image_path", "").strip()
            })

    print(f"[Loaded] {len(records)} album entries from CSV.")

    # 2. Render Card Bitmaps (Text on Top, Cover on Bottom)
    rendered_cards = []
    for idx, item in enumerate(records, start=1):
        print(f"[{idx}/{len(records)}] Rendering: {item['artist']} - {item['album']}")
        card_img = compose_card(
            artist=item["artist"],
            album=item["album"],
            image_path=item["image_path"],
            smart_bg=args.smart_bg,
            font_path=args.font,
            max_font_pt=args.max_font,
            min_font_pt=args.min_font
        )
        rendered_cards.append(card_img)

    # 3. Build Print PDF
    build_pdf_sheets(rendered_cards, args.out_pdf, reg_marks_image_path=args.reg_marks)

    # 4. Build Cutline SVG
    generate_cutline_svg(args.out_svg)
    print("[Done] Ready to print PDF and cut with Inkscape Silhouette plugin!")

if __name__ == "__main__":
    main()
