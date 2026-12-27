#!/usr/bin/env bash
set -eo pipefail

source=""
destination=""
dry_run=0
max_folders=99
max_tracks=255

usage() {
  cat <<EOF
Usage: $(basename "$0") --source <music_dir> --destination <sd_card_dir> [-n|--dry-run]

Syncs albums from an untouched --source music library to a FAT --destination
(e.g. TonUINO SD card) as 01..99/001..255.<ext>, excluding dotfiles, enforcing
99-folder and 255-track limits, supporting multi-disc prefixes (e.g. 1-25, 2-01),
and maintaining incremental mappings in albums.csv and tracks.csv on --destination.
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
    --destination)
      [ "$#" -ge 2 ] || { echo "Error: --destination requires a path." >&2; usage; }
      destination="$2"
      shift 2
      ;;
    --destination=*)
      destination="${1#--destination=}"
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

[ -n "$source" ] && [ -n "$destination" ] || {
  echo "Error: Both --source and --destination are required." >&2
  usage
}

command -v rsync >/dev/null 2>&1 || {
  echo "Error: rsync is not installed." >&2
  exit 1
}

[ -d "$source" ] || { echo "Error: Source '$source' is not a directory." >&2; exit 1; }
[ -d "$destination" ] || { echo "Error: Destination '$destination' is not a directory." >&2; exit 1; }

root_abs="$(cd -- "$source" && pwd -P)"
dest_abs="$(cd -- "$destination" && pwd -P)"

stage_dir="$(mktemp -d "${TMPDIR:-/tmp}/tonuino_stage.XXXXXX")"
cleanup() {
  [ -n "${stage_dir:-}" ] && [ -d "$stage_dir" ] && rm -rf -- "$stage_dir"
}
trap cleanup EXIT

csv_escape() {
  local val="$1"
  val="${val//\"/\"\"}"
  printf '"%s"' "$val"
}

# RFC 4180 CSV line parser -> populates global CSV_FIELDS array
parse_csv_line() {
  local line="$1"
  line="${line%$'\r'}"
  CSV_FIELDS=()
  local field="" in_quotes=0 i=0 len=${#line} ch next
  while [ "$i" -lt "$len" ]; do
    ch="${line:i:1}"
    if [ "$in_quotes" -eq 1 ]; then
      if [ "$ch" = '"' ]; then
        next="${line:i+1:1}"
        if [ "$next" = '"' ]; then
          field+='"'
          i=$((i + 2))
          continue
        else
          in_quotes=0
        fi
      else
        field+="$ch"
      fi
    else
      if [ "$ch" = '"' ]; then
        in_quotes=1
      elif [ "$ch" = ',' ]; then
        CSV_FIELDS+=("$field")
        field=""
      else
        field+="$ch"
      fi
    fi
    i=$((i + 1))
  done
  CSV_FIELDS+=("$field")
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

# Sorts NUL-delimited file paths with support for D-TT multi-disc prefixes (e.g. 1-25, 2-01)
sort_tracks_nul() {
  local file name disc track key entry
  while IFS= read -r -d '' file; do
    name="$(basename -- "$file")"
    if [[ "$name" =~ ^([0-9]{1,3})-([0-9]{1,4})([^0-9]|$) ]]; then
      disc=$((10#${BASH_REMATCH[1]}))
      track=$((10#${BASH_REMATCH[2]}))
      key="$(printf '%06d-%09d-%s' "$disc" "$track" "$name")"
    elif [[ "$name" =~ ^([0-9]{1,4})([^0-9]|$) ]]; then
      track=$((10#${BASH_REMATCH[1]}))
      key="$(printf '000000-%09d-%s' "$track" "$name")"
    else
      key="$(printf '999999-999999999-%s' "$name")"
    fi
    printf '%s\t%s\0' "$key" "$file"
  done | LC_ALL=C sort -z | while IFS= read -r -d '' entry; do
    printf '%s\0' "${entry#*$'\t'}"
  done
}

# Track state of folders 01..99
declare -a folder_used=()
declare -a folder_artist=()
declare -a folder_album=()
declare -a folder_tracks=()
declare -a folder_relpath=()
declare -a folder_synced=()

# 1. Load existing albums.csv on destination (if present) for incremental mapping
albums_csv="$dest_abs/albums.csv"
tracks_csv="$dest_abs/tracks.csv"

if [ -f "$albums_csv" ]; then
  line_no=0
  while IFS= read -r line || [ -n "$line" ]; do
    line_no=$((line_no + 1))
    [ "$line_no" -eq 1 ] && continue
    [ -n "$line" ] || continue
    parse_csv_line "$line"
    f_num="${CSV_FIELDS[0]}"
    if [[ "$f_num" =~ ^[0-9][0-9]$ ]] && [ "$((10#$f_num))" -ge 1 ] && [ "$((10#$f_num))" -le "$max_folders" ]; then
      idx=$((10#$f_num))
      if [ -d "$dest_abs/$f_num" ]; then
        folder_used[idx]=1
        folder_artist[idx]="${CSV_FIELDS[1]}"
        folder_album[idx]="${CSV_FIELDS[2]}"
        folder_tracks[idx]="${CSV_FIELDS[3]}"
        folder_relpath[idx]="${CSV_FIELDS[4]}"
      fi
    fi
  done < "$albums_csv"
fi

# Also mark any existing 01..99 folders on destination not listed in albums.csv
while IFS= read -r -d '' d; do
  b="$(basename -- "$d")"
  idx=$((10#$b))
  if [ "$idx" -ge 1 ] && [ "$idx" -le "$max_folders" ] && [ "${folder_used[idx]:-0}" -eq 0 ]; then
    folder_used[idx]=1
    folder_artist[idx]="(unknown)"
    folder_album[idx]="(existing unmapped folder)"
    folder_tracks[idx]=""
    folder_relpath[idx]=""
  fi
done < <(find -H "$dest_abs" -mindepth 1 -maxdepth 1 -type d -name '[0-9][0-9]' -print0)

# 2. Discover non-hidden album directories in --source
album_dirs=()
while IFS= read -r -d '' dir; do
  if IFS= read -r -d '' _ < <(find_audio_in_dir "$dir"); then
    album_dirs+=("$dir")
  fi
done < <(find -H "$root_abs" -mindepth 1 \( -name '.*' -prune \) -o \( -type d -print0 \) | LC_ALL=C sort -z)

if [ "${#album_dirs[@]}" -eq 0 ]; then
  echo "No directories containing audio files found under '$source'."
  exit 0
fi

# 3. Validate limits and assign folder numbers BEFORE modifying destination
staged_folders=()
staged_tracks_lines=()
max_tracks_seen=0

for dir in "${album_dirs[@]}"; do
  if [ "$dir" = "$root_abs" ]; then
    relpath="."
  else
    relpath="${dir#$root_abs/}"
  fi

  parent="$(dirname -- "$dir")"
  artist="$(basename -- "$parent")"
  album="$(basename -- "$dir")"

  # Collect and sort tracks
  tracks=()
  while IFS= read -r -d '' file; do
    tracks+=("$file")
  done < <(find_audio_in_dir "$dir" | sort_tracks_nul)

  track_count="${#tracks[@]}"
  if [ "$track_count" -gt "$max_tracks" ]; then
    echo "Error: Album '$relpath' has $track_count tracks (exceeds TonUINO limit of $max_tracks)." >&2
    exit 1
  fi
  [ "$track_count" -gt "$max_tracks_seen" ] && max_tracks_seen="$track_count"

  # Reuse existing folder number if this relpath is already mapped
  assigned_idx=0
  for (( idx = 1; idx <= max_folders; idx++ )); do
    if [ "${folder_used[idx]:-0}" -eq 1 ] && [ "${folder_relpath[idx]}" = "$relpath" ]; then
      assigned_idx="$idx"
      break
    fi
  done

  # Otherwise find lowest unused slot in 01..99
  if [ "$assigned_idx" -eq 0 ]; then
    for (( idx = 1; idx <= max_folders; idx++ )); do
      if [ "${folder_used[idx]:-0}" -eq 0 ]; then
        assigned_idx="$idx"
        break
      fi
    done
  fi

  if [ "$assigned_idx" -eq 0 ]; then
    echo "Error: Exceeded maximum of $max_folders folders (01..99) while adding '$relpath'." >&2
    exit 1
  fi

  folder_used[assigned_idx]=1
  folder_artist[assigned_idx]="$artist"
  folder_album[assigned_idx]="$album"
  folder_tracks[assigned_idx]="$track_count"
  folder_relpath[assigned_idx]="$relpath"
  folder_synced[assigned_idx]=1

  folder_name="$(printf '%02d' "$assigned_idx")"
  mkdir -p -- "$stage_dir/$folder_name"
  staged_folders+=("$folder_name")

  for (( t = 0; t < track_count; t++ )); do
    src_file="${tracks[t]}"
    orig_name="$(basename -- "$src_file")"
    track_num=$(( t + 1 ))

    if [[ "$orig_name" == *.* && "$orig_name" != .* ]]; then
      ext=".${orig_name##*.}"
    elif [[ "${orig_name#.}" == *.* ]]; then
      ext=".${orig_name##*.}"
    else
      ext=""
    fi

    target_name="$(printf '%03d%s' "$track_num" "$ext")"
    ln -s -- "$src_file" "$stage_dir/$folder_name/$target_name"

    staged_tracks_lines+=(
      "$(csv_escape "$folder_name"),$(csv_escape "$(printf '%03d' "$track_num")"),$(csv_escape "$orig_name"),$(csv_escape "$target_name")"
    )
  done
done

# 4. Sync staged folders to FAT destination
dest_slash="${dest_abs%/}/"
rsync_opts=(-rtOL --modify-window=1 --delete --exclude='.*' -v --progress)
[ "$dry_run" -eq 1 ] && rsync_opts+=(-n)

for folder_name in "${staged_folders[@]}"; do
  idx=$((10#$folder_name))
  echo "Syncing [$folder_name] ${folder_artist[idx]} - ${folder_album[idx]} (${folder_tracks[idx]} tracks)"
  rsync "${rsync_opts[@]}" -- "$stage_dir/$folder_name" "$dest_slash"
done

# 5. Update albums.csv and tracks.csv on destination
if [ "$dry_run" -eq 0 ]; then
  {
    printf 'folder,artist,album,tracks,source_path\n'
    for (( idx = 1; idx <= max_folders; idx++ )); do
      [ "${folder_used[idx]:-0}" -eq 1 ] || continue
      folder_name="$(printf '%02d' "$idx")"
      printf '%s,%s,%s,%s,%s\n' \
        "$(csv_escape "$folder_name")" \
        "$(csv_escape "${folder_artist[idx]}")" \
        "$(csv_escape "${folder_album[idx]}")" \
        "$(csv_escape "${folder_tracks[idx]}")" \
        "$(csv_escape "${folder_relpath[idx]}")"
    done
  } > "$stage_dir/albums.csv"

  # Preserve tracks.csv rows for folders that weren't part of this run (still on SD)
  {
    printf 'folder,track,original_filename,target_filename\n'
    if [ -f "$tracks_csv" ]; then
      line_no=0
      while IFS= read -r line || [ -n "$line" ]; do
        line_no=$((line_no + 1))
        [ "$line_no" -eq 1 ] && continue
        [ -n "$line" ] || continue
        parse_csv_line "$line"
        f_num="${CSV_FIELDS[0]}"
        if [[ "$f_num" =~ ^[0-9][0-9]$ ]]; then
          idx=$((10#$f_num))
          if [ "${folder_used[idx]:-0}" -eq 1 ] && [ "${folder_synced[idx]:-0}" -eq 0 ]; then
            printf '%s\n' "$line"
          fi
        fi
      done < "$tracks_csv"
    fi
    for row in "${staged_tracks_lines[@]}"; do
      printf '%s\n' "$row"
    done
  } > "$stage_dir/tracks.csv"

  cp -- "$stage_dir/albums.csv" "$albums_csv"
  cp -- "$stage_dir/tracks.csv" "$tracks_csv"
fi

used_count=0
for (( idx = 1; idx <= max_folders; idx++ )); do
  [ "${folder_used[idx]:-0}" -eq 1 ] && used_count=$((used_count + 1))
done

echo ""
echo "Done. Folders on card: $used_count/$max_folders | Max tracks in a synced album: $max_tracks_seen/$max_tracks"
if [ "$used_count" -ge 90 ]; then
  echo "Warning: Approaching the $max_folders-folder TonUINO limit ($used_count/$max_folders used)." >&2
fi
if [ "$max_tracks_seen" -ge 230 ]; then
  echo "Warning: At least one album is approaching the $max_tracks-track TonUINO limit ($max_tracks_seen/$max_tracks)." >&2
fi
