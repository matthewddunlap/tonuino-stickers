"""CLI entry point for CR80 Album Cover Sticker Generator."""

import argparse
import csv
from pathlib import Path
from composer import compose_card
from pdf_builder import build_pdf_sheets
from svg_builder import generate_cutline_svg

DEFAULT_MAX_FONT_PT = 12.0
DEFAULT_MIN_FONT_PT = 6.5

def parse_optional_float(val: str | None) -> float | None:
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    try:
        return float(val_str)
    except ValueError:
        return None

def parse_args():
    parser = argparse.ArgumentParser(description="Generate CR80 Album Stickers (PDF + Cutline SVG)")
    parser.add_argument("--csv", required=True, help="Path to input CSV")
    parser.add_argument("--font", default=None, help="Path to TTF/OTF font file")
    parser.add_argument("--smart-bg", action="store_true", help="Sample album art top strip for background color")
    parser.add_argument("--reg-marks", default=None, help="Path to registration mark JPG image")
    parser.add_argument("--out-pdf", default="stickers.pdf", help="Output PDF file path")
    parser.add_argument("--out-svg", default="cutlines.svg", help="Output SVG cutline file path")
    
    # Runtime defaults
    parser.add_argument("--max-font", type=float, default=DEFAULT_MAX_FONT_PT, help=f"Default max font size in pt (default: {DEFAULT_MAX_FONT_PT})")
    parser.add_argument("--min-font", type=float, default=DEFAULT_MIN_FONT_PT, help=f"Default min font size in pt (default: {DEFAULT_MIN_FONT_PT})")
    return parser.parse_args()

def main():
    args = parse_args()
    csv_path = Path(args.csv)
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    records = []
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        # Strip potential whitespace around header field names
        reader = csv.DictReader(f)
        reader.fieldnames = [name.strip() if name else "" for name in reader.fieldnames]
        
        for row in reader:
            # Check for per-field columns, then general columns, then CLI argument
            c_max = parse_optional_float(row.get("max_font"))
            c_min = parse_optional_float(row.get("min_font"))
            
            art_max = parse_optional_float(row.get("max_font_artist")) or c_max or args.max_font
            art_min = parse_optional_float(row.get("min_font_artist")) or c_min or args.min_font
            alb_max = parse_optional_float(row.get("max_font_album")) or c_max or args.max_font
            alb_min = parse_optional_float(row.get("min_font_album")) or c_min or args.min_font

            records.append({
                "artist": row.get("artist", "Unknown Artist").strip(),
                "album": row.get("album", "Unknown Album").strip(),
                "image_path": row.get("image_path", "").strip(),
                "art_max": max(art_max, art_min),
                "art_min": min(art_max, art_min),
                "alb_max": max(alb_max, alb_min),
                "alb_min": min(alb_max, alb_min),
            })

    print(f"[Loaded] {len(records)} album entries from CSV.")

    rendered_cards = []
    for idx, item in enumerate(records, start=1):
        print(
            f"[{idx}/{len(records)}] Rendering: {item['artist']} - {item['album']} "
            f"[Artist: {item['art_min']}-{item['art_max']}pt | Album: {item['alb_min']}-{item['alb_max']}pt]"
        )
        card_img = compose_card(
            artist=item["artist"],
            album=item["album"],
            image_path=item["image_path"],
            smart_bg=args.smart_bg,
            font_path=args.font,
            artist_max_pt=item["art_max"],
            artist_min_pt=item["art_min"],
            album_max_pt=item["alb_max"],
            album_min_pt=item["alb_min"],
        )
        rendered_cards.append(card_img)

    build_pdf_sheets(rendered_cards, args.out_pdf, reg_marks_image_path=args.reg_marks)
    generate_cutline_svg(args.out_svg)
    print("[Done] Ready to print PDF and cut with Inkscape Silhouette plugin!")

if __name__ == "__main__":
    main()
