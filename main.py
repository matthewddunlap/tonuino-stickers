"""CLI entry point for CR80 Album Cover Sticker Generator."""

import argparse
import csv
from pathlib import Path
from composer import compose_card
from pdf_builder import build_pdf_sheets
from svg_builder import generate_cutline_svg

DEFAULT_MAX_FONT_PT = 11.0
DEFAULT_MIN_FONT_PT = 6.5

def parse_optional_float(val: str | None) -> float | None:
    """Safely parses a string to float; returns None if empty or invalid."""
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    try:
        return float(val_str)
    except ValueError:
        print(f"[Warning] Invalid numeric value '{val_str}' found in CSV. Ignoring.")
        return None

def parse_args():
    parser = argparse.ArgumentParser(description="Generate CR80 Album Stickers (PDF + Cutline SVG)")
    parser.add_argument("--csv", required=True, help="Path to input CSV (columns: artist, album, image_path, [max_font], [min_font])")
    parser.add_argument("--font", default=None, help="Path to TTF/OTF font file")
    parser.add_argument("--smart-bg", action="store_true", help="Sample album art top strip for background color")
    parser.add_argument("--reg-marks", default=None, help="Path to registration mark JPG image")
    parser.add_argument("--out-pdf", default="stickers.pdf", help="Output PDF file path")
    parser.add_argument("--out-svg", default="cutlines.svg", help="Output SVG cutline file path")
    
    # Runtime font controls (defaults used if neither CLI nor CSV specifies them)
    parser.add_argument("--max-font", type=float, default=DEFAULT_MAX_FONT_PT,
                        help=f"Runtime maximum font size in points (default: {DEFAULT_MAX_FONT_PT})")
    parser.add_argument("--min-font", type=float, default=DEFAULT_MIN_FONT_PT,
                        help=f"Runtime minimum font size in points (default: {DEFAULT_MIN_FONT_PT})")
    
    return parser.parse_args()

def main():
    args = parse_args()
    csv_path = Path(args.csv)
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    # 1. Read CSV records with optional font size overrides
    records = []
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Check for 'max_font' or 'max_font_size', and 'min_font' or 'min_font_size'
            csv_max = parse_optional_float(row.get("max_font") or row.get("max_font_size"))
            csv_min = parse_optional_float(row.get("min_font") or row.get("min_font_size"))

            # Fall back to CLI argument (which itself falls back to DEFAULT_*)
            effective_max = csv_max if csv_max is not None else args.max_font
            effective_min = csv_min if csv_min is not None else args.min_font

            # Ensure min does not exceed max
            if effective_min > effective_max:
                effective_min = effective_max

            records.append({
                "artist": row.get("artist", "Unknown Artist").strip(),
                "album": row.get("album", "Unknown Album").strip(),
                "image_path": row.get("image_path", "").strip(),
                "max_font": effective_max,
                "min_font": effective_min
            })

    print(f"[Loaded] {len(records)} album entries from CSV.")

    # 2. Render Card Bitmaps (Text on Top, Cover on Bottom)
    rendered_cards = []
    for idx, item in enumerate(records, start=1):
        print(
            f"[{idx}/{len(records)}] Rendering: {item['artist']} - {item['album']} "
            f"(Font Bounds: {item['min_font']}pt - {item['max_font']}pt)"
        )
        card_img = compose_card(
            artist=item["artist"],
            album=item["album"],
            image_path=item["image_path"],
            smart_bg=args.smart_bg,
            font_path=args.font,
            max_font_pt=item["max_font"],
            min_font_pt=item["min_font"]
        )
        rendered_cards.append(card_img)

    # 3. Build Print PDF
    build_pdf_sheets(rendered_cards, args.out_pdf, reg_marks_image_path=args.reg_marks)

    # 4. Build Cutline SVG
    generate_cutline_svg(args.out_svg)
    print("[Done] Ready to print PDF and cut with Inkscape Silhouette plugin!")

if __name__ == "__main__":
    main()
