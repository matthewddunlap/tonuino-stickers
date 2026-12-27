# CR80 Album Cover Sticker Generator

A Python tool that turns a list of albums into printable sticker sheets and matching cutlines designed for standard **CR80 cards** (credit card size: 54 mm × 85.6 mm). 

Outputs a high-resolution printable **PDF** (with optional Silhouette optical registration marks) and a pixel-perfect **SVG cut file** ready for Inkscape and the `inkscape-silhouette` Cameo plugin.

---

## Features

- **CR80 Geometry & Full Bleed:** Renders cards with 1.5 mm bleed on all sides and produces SVG cutlines with exact standard CR80 rounded corners (r = 3.18 mm / 0.125 in).
- **Flipped Portrait Layout:** Artist and Album title are styled at the top (31.62 mm), with square 1:1 album cover art filling the bottom (53.98 mm).
- **Intelligent Typography:**
  - **Single-Line Preference:** Automatically scales text down to fit on a single line before resorting to wrapping.
  - **Balanced Line Wrapping:** When wrapping is unavoidable, splits words evenly (`text-wrap: balance`) to prevent single-word orphans (e.g., prevents "Of" on its own line).
  - **Independent Field Sizing:** Sizing for the Artist and Album title operate independently.
- **Smart Adaptive Background (`--smart-bg`):** Optionally samples the top boundary of the album art to color the text header, automatically switching between light and dark text based on perceived luminance.
- **Silhouette Cameo Ready:** Imposes a 3 × 2 grid (6 cards per page) centered on US Letter, matching registration marks and cutlines 1:1.

---

## Installation

Ensure you have Python 3.10+ installed, then install the required packages:

```bash
pip install -r requirements.txt
```

### `requirements.txt`
```text
Pillow>=10.0.0
reportlab>=4.0.0
```

---

## CSV Input Options

The script accepts a CSV file via `--csv`. You can control typography in three different ways depending on how much manual control you want:

### Option 1: Fully Automatic (Recommended)
Let the auto-sizer and balanced wrapping handle all scaling. Titles will shrink to stay on one line where possible, or wrap into balanced halves if too long.

```csv
artist,album,image_path
Tom Petty,Wildflowers,covers/tom_petty-wildflowers.jpg
Fleetwood Mac,The Very Best Of,covers/fleetwood-mac_the-very-best-of.jpg
Pink Floyd,The Dark Side of the Moon,covers/dark_side.jpg
```

---

### Option 2: Per-Album General Font Bounds
Set global minimum and maximum font sizes (in points) per card. Both artist and album will scale within these bounds.

```csv
artist,album,image_path,max_font,min_font
Tom Petty,Wildflowers,covers/tom_petty-wildflowers.jpg,24,14
Fleetwood Mac,The Very Best Of,covers/fleetwood-mac_the-very-best-of.jpg,20,12
King Crimson,In the Court of the Crimson King,covers/crimson.jpg,16,10
```
*Note: Any row left blank in `max_font` or `min_font` automatically falls back to runtime CLI arguments.*

---

### Option 3: Per-Field Fine Control
Independently control font constraints for the artist name and the album title on a specific card.

```csv
artist,album,image_path,max_font_artist,min_font_artist,max_font_album,min_font_album
Tom Petty,Wildflowers,covers/tom_petty-wildflowers.jpg,24,14,24,14
Fleetwood Mac,The Very Best Of,covers/fleetwood-mac_the-very-best-of.jpg,24,14,18,12
Crosby Stills Nash & Young,So Far,covers/csny-so-far.jpg,18,11,24,14
```

> **Font Resolution Hierarchy:**  
> `Per-Field CSV Columns` → `Per-Album CSV Columns` → `Runtime CLI Flags` → `Default Built-ins`

---

## CLI Usage & Options

```bash
python main.py --csv <path_to_csv> [options]
```

### Command-Line Arguments

| Flag | Type | Default | Description |
| :--- | :---: | :---: | :--- |
| `--csv` | `str` | *Required* | Path to input CSV file. |
| `--font` | `str` | `None` | Path to a `.ttf` or `.otf` font file. Uses PIL default if omitted. |
| `--smart-bg` | `flag` | `False` | Samples the top strip of the album art for a matching text background. Default is clean white. |
| `--reg-marks` | `str` | `None` | Path to a full-page registration mark JPG image to overlay onto each page. |
| `--out-pdf` | `str` | `stickers.pdf` | Destination path for the generated PDF. |
| `--out-svg` | `str` | `cutlines.svg` | Destination path for the matching cutlines SVG. |
| `--max-font` | `float` | `12.0` | Default maximum font size in typographic points (pt). |
| `--min-font` | `float` | `6.5` | Default minimum font size in typographic points (pt). |

---

## Examples

### 1. Basic Run (Default White Card Background)
```bash
python main.py --csv albums.csv --font fonts/Inter-Medium.ttf
```

### 2. Using Smart Background & Registration Marks
```bash
python main.py \
  --csv albums.csv \
  --font fonts/Roboto-Bold.ttf \
  --smart-bg \
  --reg-marks assets/reg_marks.jpg \
  --out-pdf print_output.pdf \
  --out-svg cut_output.svg
```

### 3. Custom Global Font Sizing
```bash
python main.py --csv albums.csv --max-font 18 --min-font 10
```

---

## Print & Cut Instructions (Silhouette Cameo)

1. **Generate the Files:** Run the script to produce `stickers.pdf` and `cutlines.svg`.
2. **Print the PDF:** Open `stickers.pdf` in your PDF viewer and print to your sticker paper at **100% Scale / Actual Size** (do **not** use "Fit to Page").
3. **Open Cutlines in Inkscape:**
   * Open `cutlines.svg` in Inkscape.
   * Verify the cut paths (red rounded rectangles) align with your mat layout.
4. **Send to Silhouette:**
   * Load the printed sheet onto your cutting mat.
   * In Inkscape, open the `inkscape-silhouette` extension (**Extensions → Silhouette → Send to Silhouette...**).
   * Ensure registration mark detection is enabled and execute the cut.

---

## Project Structure

```text
cr80_stickers/
├── config.py           # Physical dimensions (CR80, US Letter, bleed, grid offsets)
├── color_utils.py      # Top-strip color extraction and luminance/contrast checks
├── typography.py       # Balanced wrapping, orphan prevention, and dynamic sizer
├── composer.py         # Pillow: renders 300 DPI card bitmap with bleed
├── pdf_builder.py      # ReportLab: multi-page PDF generator with 3x2 grid
├── svg_builder.py      # Inkscape-compatible CR80 rounded rectangle cutline SVG
├── main.py             # CLI parser and CSV orchestration
├── requirements.txt    # Dependencies
└── README.md
```

## Managing Files

# 1. Dry-run first
./sync_tonuino.sh --source /path/to/music --destination /mnt/sd --dry-run

# 2. Sync to SD card (creates 01..99/, albums.csv, and tracks.csv on SD card)
./sync_tonuino.sh --source /path/to/music --destination /mnt/sd

# 3. Print album or track report straight from the SD card
./report_albums.sh /mnt/sd
./report_albums.sh --tracks /mnt/sd
