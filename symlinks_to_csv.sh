#!/usr/bin/env bash
set -eo pipefail

source=""
output="."
restore=0
dry_run=0

usage() {
  cat <<EOF
Usage: $(basename "$0") --source <music_dir> [--output <dir>] [--restore] [-n|--dry-run]

Scans an existing symlinked music tree (e.g. Artist/Wildflowers -> 12 and
12/01 - Wildflowers.mp3 -> 001.mp3) and generates albums.csv and tracks.csv
compatible with sync_tonuino.sh and report_albums.sh.

Options:
  --source <dir>   Root of the existing symlinked music directory (required)
  --output <dir>   Directory where albums.csv and tracks.csv are written (default: '.')
  --restore        Also remove symlinks and restore original album/track names in --source
                   (sets source_path in albums.csv to the restored Artist/Album path)
  -n, --dry-run    Preview CSV rows (and restore actions if --restore) without writing
  -h, --help       Show this help
EOF
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --source)
      [ "$#" -ge 2 ] || { echo "Error: --source requires a path." >&2; usage; }
      source="$2"
      shift 2
      ;;
    --source=*)
      source="${1#--source=}"
      shift
      ;;
    --output)
      [ "$#" -ge 2 ] || { echo "Error: --output requires a path." >&2; usage; }
      output="$2"
      shift 2
      ;;
    --output=*)
      output="${1#--output=}"
      shift
      ;;
    --restore)
      restore=1
      shift
      ;;
    -n|--dry-run)
      dry_run=1
      shift
      ;;
    -h|--help)
      usage
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage
      ;;
  esac
done

[ -n "$source" ] || { echo "Error: --source is required." >&2; usage; }
[ -d "$source" ] || { echo "Error: Source '$source' is not a directory." >&2; exit 1; }
[ -d "$output" ] || { echo "Error: Output '$output' is not a directory." >&2; exit 1; }

root_abs="$(cd -- "$source" && pwd -P)"
out_abs="$(cd -- "$output" && pwd -P)"

csv_escape() {
  local val="$1"
  val="${val//\"/\"\"}"
  printf '"%s"' "$val"
}

find_audio_in_dir() {
  local dir="$1"
  find -H "$dir" -maxdepth 1 -type f ! -name '.*' \( \
    -iname '*.mp3' -o -iname '*.flac' -o -iname '*.m4a' -o \
    -iname '*.aac' -o -iname '*.ogg'  -o -iname '*.opus' -o \
    -iname '*.wav' -o -iname '*.wma'  -o -iname '*.alac' -o \
    -iname '*.aiff' \
  \) -print0
}

# Find all two-digit directories (00..99) under --source and bucket by numeric index
all_dirs=()
buckets=()
seen_nums=()
i=0

while IFS= read -r -d '' dir; do
  all_dirs+=("$dir")
  name="$(basename -- "$dir")"
  idx=$((10#$name))
  if [ -n "${seen_nums[idx]}" ]; then
    echo "Warning: Duplicate folder number '$name' found:" >&2
    echo "  1) ${seen_nums[idx]}" >&2
    echo "  2) $dir" >&2
  else
    seen_nums[idx]="$dir"
  fi
  buckets[idx]="${buckets[idx]:+${buckets[idx]} }$i"
  i=$((i + 1))
done < <(find -H "$root_abs" -mindepth 1 \( -name '.*' -prune \) -o \( -type d -name '[0-9][0-9]' -prune -print0 \) | LC_ALL=C sort -z)

if [ "${#all_dirs[@]}" -eq 0 ]; then
  echo "No two-digit directories found under '$source'."
  exit 0
fi

album_rows=()
track_rows=()

for (( idx = 0; idx <= 99; idx++ )); do
  [ -n "${buckets[idx]}" ] || continue
  for dir_idx in ${buckets[idx]}; do
    dir="${all_dirs[dir_idx]}"
    num="$(basename -- "$dir")"
    parent="$(dirname -- "$dir")"
    artist="$(basename -- "$parent")"

    # Find symlink(s) in parent pointing to this two-digit directory
    album_links=()
    while IFS= read -r -d '' link; do
      if [ "$link" -ef "$dir" ]; then
        album_links+=("$(basename -- "$link")")
      fi
    done < <(find -H "$parent" -maxdepth 1 -type l -print0 | LC_ALL=C sort -z)

    if [ "${#album_links[@]}" -eq 1 ]; then
      album="${album_links[0]}"
      can_restore_dir=1
    elif [ "${#album_links[@]}" -gt 1 ]; then
      album="${album_links[0]}"
      can_restore_dir=0
      echo "Warning: Multiple symlinks point to '$dir'; will not restore directory name." >&2
    else
      album="(no symlink)"
      can_restore_dir=0
      echo "Warning: No symlink found for '$dir'." >&2
    fi

    # Collect regular audio files in numeric/sorted order
    tracks=()
    while IFS= read -r -d '' f; do
      tracks+=("$f")
    done < <(find_audio_in_dir "$dir" | LC_ALL=C sort -z)

    # Collect all symlinks inside the album directory once
    t_links=()
    t_targets=()
    while IFS= read -r -d '' link; do
      t_links+=("$link")
      lt="$(readlink -- "$link")"
      t_targets+=("${lt#./}")
    done < <(find -H "$dir" -maxdepth 1 -type l -print0 | LC_ALL=C sort -z)

    track_count="${#tracks[@]}"
    restore_tracks_orig=()
    restore_tracks_target=()

    for (( t = 0; t < track_count; t++ )); do
      file="${tracks[t]}"
      target_name="$(basename -- "$file")"

      if [[ "$target_name" =~ ^([0-9]{3}) ]]; then
        track_str="${BASH_REMATCH[1]}"
      else
        track_str="$(printf '%03d' "$((t + 1))")"
      fi

      matched_links=()
      for (( k = 0; k < ${#t_links[@]}; k++ )); do
        if [ "${t_targets[k]}" = "$target_name" ] || [ "${t_links[k]}" -ef "$file" ]; then
          matched_links+=("$(basename -- "${t_links[k]}")")
        fi
      done

      if [ "${#matched_links[@]}" -eq 1 ]; then
        orig_name="${matched_links[0]}"
        restore_tracks_orig+=("$orig_name")
        restore_tracks_target+=("$target_name")
      elif [ "${#matched_links[@]}" -gt 1 ]; then
        orig_name="${matched_links[0]}"
        echo "Warning: Multiple symlinks point to '$file'; skipping restore for this track." >&2
      else
        orig_name="$target_name"
      fi

      track_rows+=(
        "$(csv_escape "$num"),$(csv_escape "$track_str"),$(csv_escape "$orig_name"),$(csv_escape "$target_name")"
      )
    done

    # Determine source_path (relative to root_abs)
    if [ "$restore" -eq 1 ] && [ "$can_restore_dir" -eq 1 ]; then
      restored_dir="$parent/$album"
      source_path="${restored_dir#$root_abs/}"
    else
      source_path="${dir#$root_abs/}"
    fi

    album_rows+=(
      "$(csv_escape "$num"),$(csv_escape "$artist"),$(csv_escape "$album"),$(csv_escape "$track_count"),$(csv_escape "$source_path")"
    )

    if [ "$dry_run" -eq 1 ]; then
      echo "[DRY-RUN] [$num] $artist - $album ($track_count tracks) -> source_path: $source_path"
    fi

    # Restore symlinks -> original filenames and directory name if requested
    if [ "$restore" -eq 1 ]; then
      for (( r = 0; r < ${#restore_tracks_orig[@]}; r++ )); do
        r_orig="${restore_tracks_orig[r]}"
        r_targ="${restore_tracks_target[r]}"
        [ "$r_orig" = "$r_targ" ] && continue
        if [ "$dry_run" -eq 1 ]; then
          echo "  [DRY-RUN] Restore track: '$dir/$r_targ' -> '$r_orig'"
        else
          (
            cd -- "$dir"
            if [ -L "$r_orig" ] && [ -f "$r_targ" ] && [ ! -L "$r_targ" ]; then
              rm -- "$r_orig"
              mv -- "$r_targ" "$r_orig"
            fi
          )
        fi
      done

      if [ "$can_restore_dir" -eq 1 ] && [ "$album" != "$num" ]; then
        if [ "$dry_run" -eq 1 ]; then
          echo "  [DRY-RUN] Restore dir: '$dir' -> '$parent/$album'"
        else
          (
            cd -- "$parent"
            if [ -L "$album" ] && [ -d "$num" ] && [ ! -L "$num" ]; then
              rm -- "$album"
              mv -- "$num" "$album"
            fi
          )
        fi
      fi
    fi
  done
done

albums_csv="$out_abs/albums.csv"
tracks_csv="$out_abs/tracks.csv"

if [ "$dry_run" -eq 1 ]; then
  echo ""
  echo "[DRY-RUN] Would write: $albums_csv (${#album_rows[@]} albums)"
  echo "[DRY-RUN] Would write: $tracks_csv (${#track_rows[@]} tracks)"
else
  {
    printf 'folder,artist,album,tracks,source_path\n'
    for row in "${album_rows[@]}"; do
      printf '%s\n' "$row"
    done
  } > "$albums_csv"

  {
    printf 'folder,track,original_filename,target_filename\n'
    for row in "${track_rows[@]}"; do
      printf '%s\n' "$row"
    done
  } > "$tracks_csv"

  echo "Wrote $albums_csv (${#album_rows[@]} albums)"
  echo "Wrote $tracks_csv (${#track_rows[@]} tracks)"
fi
