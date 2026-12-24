"""CLI entry point for CR80 Album Cover Sticker Generator."""

import argparse
import csv
from pathlib import Path
from composer import compose_card
from pdf_builder import build_pdf_sheets
from svg_builder import generate_cutline_svg

DEFAULT_MAX_FONT_PT = 20.0
DEFAULT_MIN_FONT_PT = 8.0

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
    parser.add_argument("--max-font", type=float, default=DEFAULT_MAX_FONT_PT, help=f"Default max font size (pt)")
    parser.add_argument("--min-font", type=float, default=DEFAULT_MIN_FONT_PT, help=f"Default min font size (pt)")
    return parser.parse_args()

def main():
    args = parse_args()
    csv_path = Path(args.csv)
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    records = []
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        raw_rows = list(reader)
        if not raw_rows:
            return

        first_row = [c.strip().lower() for c in raw_rows[0]]
        has_headers = any(h in first_row for h in ["artist", "album", "image_path"])
        header = [c.strip() for c in raw_rows[0]] if has_headers else []
        data_rows = raw_rows[1:] if has_headers else raw_rows

        for row in data_rows:
            if not row or len(row) < 3:
                continue

            artist = row[0].strip()
            album = row[1].strip()
            image_path = row[2].strip()

            # Positional fallback if row has extra columns: 3=art_max, 4=art_min, 5=alb_max, 6=alb_min
            art_max = parse_optional_float(row[3]) if len(row) > 3 else None
            art_min = parse_optional_float(row[4]) if len(row) > 4 else None
            alb_max = parse_optional_float(row[5]) if len(row) > 5 else None
            alb_min = parse_optional_float(row[6]) if len(row) > 6 else None

            eff_art_max = art_max or args.max_font
            eff_art_min = art_min or args.min_font
            eff_alb_max = alb_max or art_max or args.max_font
            eff_alb_min = alb_min or art_min or args.min_font

            records.append({
                "artist": artist,
                "album": album,
                "image_path": image_path,
                "art_max": max(eff_art_max, eff_art_min),
                "art_min": min(eff_art_max, eff_art_min),
                "alb_max": max(eff_alb_max, eff_alb_min),
                "alb_min": min(eff_alb_max, eff_alb_min),
            })

    print(f"[Loaded] {len(records)} album entries from CSV.")

    rendered_cards = []
    for idx, item in enumerate(records, start=1):
        print(f"[{idx}/{len(records)}] Rendering: {item['artist']} - {item['album']}")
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
