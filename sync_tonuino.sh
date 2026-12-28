#!/usr/bin/env bash
set -eo pipefail

source=""
destination=""
temp_base="."
dry_run=0
transcode_mode="non-mp3" # non-mp3 | all | none
level_mode="none"        # none | album | track
target_lufs=-18
max_folders=99
max_tracks=255

usage() {
  cat <<EOF
Usage: $(basename "$0") --source <music_dir> --destination <sd_card_dir> [options]

Options:
  --source <dir>         Source music library (left untouched)
  --destination <dir>    FAT destination directory (e.g. mounted TonUINO SD card)
  --temp-dir <dir>       Base directory for staging/transcoding (default: current dir '.')
  --level [album|track]  Analyze loudness with rsgain (without modifying source files)
                         and apply gain during ffmpeg encode (default mode: album)
  --target-lufs <n>      Target loudness in LUFS for rsgain (-30 to -5, default: -18)
  --transcode-all        Also run existing .mp3 files through ffmpeg (-vn -ac 1)
  --no-transcode         Disable ffmpeg transcoding and keep original extensions
  -n, --dry-run          Preview actions without transcoding or writing to destination
  -h, --help             Show this help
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
    --temp-dir)
      [ "$#" -ge 2 ] || { echo "Error: --temp-dir requires a path." >&2; usage; }
      temp_base="$2"
      shift 2
      ;;
    --temp-dir=*)
      temp_base="${1#--temp-dir=}"
      shift
      ;;
    --level)
      if [ "$#" -ge 2 ] && { [ "$2" = "album" ] || [ "$2" = "track" ]; }; then
        level_mode="$2"
        shift 2
      else
        level_mode="album"
        shift
      fi
      ;;
    --level=*)
      level_mode="${1#--level=}"
      if [ "$level_mode" != "album" ] && [ "$level_mode" != "track" ]; then
        echo "Error: --level must be 'album' or 'track' (got '$level_mode')." >&2
        usage
      fi
      shift
      ;;
    --target-lufs)
      [ "$#" -ge 2 ] || { echo "Error: --target-lufs requires an integer (-30 to -5)." >&2; usage; }
      target_lufs="$2"
      shift 2
      ;;
    --target-lufs=*)
      target_lufs="${1#--target-lufs=}"
      shift
      ;;
    --transcode-all)
      transcode_mode="all"
      shift
      ;;
    --no-transcode)
      transcode_mode="none"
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

if ! [[ "$target_lufs" =~ ^-[0-9]+$ ]] || [ "$target_lufs" -lt -30 ] || [ "$target_lufs" -gt -5 ]; then
  echo "Error: --target-lufs must be an integer between -30 and -5 (got '$target_lufs')." >&2
  exit 1
fi

if [ "$level_mode" != "none" ] && [ "$transcode_mode" = "none" ]; then
  echo "Error: --level cannot be combined with --no-transcode." >&2
  exit 1
fi

if [ "$level_mode" = "none" ]; then
  level_tag="none"
else
  level_tag="${level_mode}:${target_lufs}"
fi

command -v rsync >/dev/null 2>&1 || {
  echo "Error: rsync is not installed." >&2
  exit 1
}

[ -d "$source" ] || { echo "Error: Source '$source' is not a directory." >&2; exit 1; }
[ -d "$destination" ] || { echo "Error: Destination '$destination' is not a directory." >&2; exit 1; }
[ -d "$temp_base" ] || { echo "Error: Temp base directory '$temp_base' does not exist." >&2; exit 1; }

root_abs="$(cd -- "$source" && pwd -P)"
dest_abs="$(cd -- "$destination" && pwd -P)"
temp_base_abs="$(cd -- "$temp_base" && pwd -P)"

stage_dir="$(mktemp -d "$temp_base_abs/.tonuino_stage.XXXXXX")"
cleanup() {
  [ -n "${stage_dir:-}" ] && [ -d "$stage_dir" ] && rm -rf -- "$stage_dir"
}
trap cleanup EXIT INT TERM

get_mtime() {
  if stat -c '%Y' "$1" 2>/dev/null; then
    return 0
  fi
  stat -f '%m' "$1"
}

csv_escape() {
  local val="$1"
  val="${val//\"/\"\"}"
  printf '"%s"' "$val"
}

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

should_transcode() {
  local filename="$1"
  local ext_lower
  ext_lower="$(printf '%s' "${filename##*.}" | tr '[:upper:]' '[:lower:]')"
  case "$transcode_mode" in
    none)
      return 1
      ;;
    all)
      return 0
      ;;
    non-mp3)
      [ "$ext_lower" != "mp3" ]
      return $?
      ;;
  esac
}

write_csv_files() {
  local a_tmp="$stage_dir/albums.csv.tmp"
  local t_tmp="$stage_dir/tracks.csv.tmp"
  local idx folder_name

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
  } > "$a_tmp"

  {
    printf 'folder,track,original_filename,target_filename,level_mode\n'
    for (( idx = 1; idx <= max_folders; idx++ )); do
      [ "${folder_used[idx]:-0}" -eq 1 ] || continue
      folder_name="$(printf '%02d' "$idx")"
      if [ -f "$stage_dir/tracks_${folder_name}.csv" ]; then
        cat -- "$stage_dir/tracks_${folder_name}.csv"
      fi
    done
  } > "$t_tmp"

  cp -- "$a_tmp" "$albums_csv"
  cp -- "$t_tmp" "$tracks_csv"
}

# Folder state (1..99)
declare -a folder_used=()
declare -a folder_artist=()
declare -a folder_album=()
declare -a folder_tracks=()
declare -a folder_relpath=()

albums_csv="$dest_abs/albums.csv"
tracks_csv="$dest_abs/tracks.csv"

# 1. Load existing albums.csv for incremental mapping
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

# Mark any existing 01..99 folders on destination not listed in albums.csv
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

# Split existing tracks.csv by folder for O(1) incremental transcode checks
if [ -f "$tracks_csv" ]; then
  awk -v stage="$stage_dir" '
    function parse_csv(line, arr,    n, i, len, ch, nextch, field, inq) {
      sub(/\r$/, "", line)
      n = 0; field = ""; inq = 0; len = length(line)
      for (i = 1; i <= len; i++) {
        ch = substr(line, i, 1)
        if (inq) {
          if (ch == "\"") {
            nextch = (i < len) ? substr(line, i + 1, 1) : ""
            if (nextch == "\"") {
              field = field "\""
              i++
            } else {
              inq = 0
            }
          } else {
            field = field ch
          }
        } else {
          if (ch == "\"") {
            inq = 1
          } else if (ch == ",") {
            n++; arr[n] = field; field = ""
          } else {
            field = field ch
          }
        }
      }
      n++; arr[n] = field
      return n
    }
    NR > 1 && length($0) > 0 {
      n = parse_csv($0, a)
      f = a[1]
      lm = (n >= 5 && length(a[5]) > 0) ? a[5] : "none"
      if (f ~ /^[0-9][0-9]$/) {
        cf = stage "/tracks_" f ".csv"
        pf = stage "/prev_" f ".tsv"
        print $0 >> cf
        print a[2] "\t" a[4] "\t" a[3] "\t" lm >> pf
        close(cf)
        close(pf)
      }
    }
  ' "$tracks_csv"
fi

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

# 3. Preflight pass: validate folder/track caps, assign folder numbers, check tools
plan_folders=()
plan_dirs=()
max_tracks_seen=0
needs_ffmpeg=0

for dir in "${album_dirs[@]}"; do
  if [ "$dir" = "$root_abs" ]; then
    relpath="."
  else
    relpath="${dir#$root_abs/}"
  fi

  parent="$(dirname -- "$dir")"
  artist="$(basename -- "$parent")"
  album="$(basename -- "$dir")"

  track_count=0
  while IFS= read -r -d '' file; do
    track_count=$((track_count + 1))
    if [ "$needs_ffmpeg" -eq 0 ] && should_transcode "$(basename -- "$file")"; then
      needs_ffmpeg=1
    fi
  done < <(find_audio_in_dir "$dir")

  if [ "$track_count" -gt "$max_tracks" ]; then
    echo "Error: Album '$relpath' has $track_count tracks (exceeds TonUINO limit of $max_tracks)." >&2
    exit 1
  fi
  [ "$track_count" -gt "$max_tracks_seen" ] && max_tracks_seen="$track_count"

  assigned_idx=0
  for (( idx = 1; idx <= max_folders; idx++ )); do
    if [ "${folder_used[idx]:-0}" -eq 1 ] && [ "${folder_relpath[idx]}" = "$relpath" ]; then
      assigned_idx="$idx"
      break
    fi
  done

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

  plan_folders+=("$(printf '%02d' "$assigned_idx")")
  plan_dirs+=("$dir")
done

if [ "$needs_ffmpeg" -eq 1 ] && [ "$dry_run" -eq 0 ]; then
  command -v ffmpeg >/dev/null 2>&1 || {
    echo "Error: ffmpeg is required for transcoding but was not found in PATH." >&2
    exit 1
  }
  if [ "$level_mode" != "none" ]; then
    command -v rsgain >/dev/null 2>&1 || {
      echo "Error: rsgain is required when --level is enabled but was not found in PATH." >&2
      exit 1
    }
  fi
fi

# 4. Process one album at a time
dest_slash="${dest_abs%/}/"
rsync_opts=(-rtOL --modify-window=1 --delete --exclude='.*' -v --progress)

for (( i = 0; i < ${#plan_folders[@]}; i++ )); do
  folder_name="${plan_folders[i]}"
  dir="${plan_dirs[i]}"
  idx=$((10#$folder_name))

  echo "=== [$folder_name] ${folder_artist[idx]} - ${folder_album[idx]} (${folder_tracks[idx]} tracks) ==="

  declare -a prev_target=()
  declare -a prev_orig=()
  declare -a prev_lmode=()
  if [ -f "$stage_dir/prev_${folder_name}.tsv" ]; then
    while IFS=$'\t' read -r p_num p_target p_orig p_lmode; do
      [ -n "$p_num" ] || continue
      p_idx=$((10#$p_num))
      prev_target[p_idx]="$p_target"
      prev_orig[p_idx]="$p_orig"
      prev_lmode[p_idx]="${p_lmode:-none}"
    done < "$stage_dir/prev_${folder_name}.tsv"
  fi

  tracks=()
  while IFS= read -r -d '' file; do
    tracks+=("$file")
  done < <(find_audio_in_dir "$dir" | sort_tracks_nul)

  # Determine up-to-date status per track first so we skip rsgain for untouched albums
  declare -a track_uptodate=()
  need_rsgain=0

  for (( t = 0; t < ${#tracks[@]}; t++ )); do
    src_file="${tracks[t]}"
    orig_name="$(basename -- "$src_file")"
    track_num=$(( t + 1 ))
    track_str="$(printf '%03d' "$track_num")"
    track_uptodate[t]=0

    if should_transcode "$orig_name"; then
      target_name="${track_str}.mp3"
      dest_track="$dest_abs/$folder_name/$target_name"
      lmode_match=0
      if [ "${prev_lmode[track_num]}" = "$level_tag" ] || { [ "$target_lufs" -eq -18 ] && [ "${prev_lmode[track_num]}" = "$level_mode" ]; }; then
        lmode_match=1
      fi

      if [ -f "$dest_track" ] \
        && [ "${prev_target[track_num]}" = "$target_name" ] \
        && [ "${prev_orig[track_num]}" = "$orig_name" ] \
        && [ "$lmode_match" -eq 1 ]; then
        src_mtime="$(get_mtime "$src_file")"
        dest_mtime="$(get_mtime "$dest_track")"
        if [ "$dest_mtime" -ge $(( src_mtime - 2 )) ]; then
          track_uptodate[t]=1
        fi
      fi
      if [ "${track_uptodate[t]}" -eq 0 ] && [ "$level_mode" != "none" ]; then
        need_rsgain=1
      fi
    fi
  done

  # Run rsgain on source tracks (scan-only, never modifies source files) if needed
  rsgain_album_gain=""
  rg_files=()
  rg_gains=()
  if [ "$need_rsgain" -eq 1 ] && [ "$dry_run" -eq 0 ]; then
    echo "  Analyzing loudness with rsgain ($level_mode mode, target: ${target_lufs} LUFS)..."
    rsgain_out="$stage_dir/rsgain_${folder_name}.tsv"
    rsgain custom -a -l "$target_lufs" -c p -s s -q -O "${tracks[@]}" > "$rsgain_out"

    r_line=0
    while IFS=$'\t' read -r col_file col_lufs col_gain _rest; do
      r_line=$((r_line + 1))
      col_file="${col_file%$'\r'}"
      col_gain="${col_gain%$'\r'}"
      [ "$r_line" -eq 1 ] && [ "$col_file" = "Filename" ] && continue
      [ -n "$col_file" ] || continue

      col_gain="${col_gain% dB}"
      col_gain="${col_gain// /}"
      if [ "$col_file" = "Album" ]; then
        rsgain_album_gain="$col_gain"
      else
        rg_files+=("$col_file")
        rg_gains+=("$col_gain")
      fi
    done < "$rsgain_out"
  fi

  album_stage="$stage_dir/$folder_name"
  mkdir -p -- "$album_stage"
  : > "$stage_dir/tracks_${folder_name}.csv.new"

  for (( t = 0; t < ${#tracks[@]}; t++ )); do
    src_file="${tracks[t]}"
    orig_name="$(basename -- "$src_file")"
    track_num=$(( t + 1 ))
    track_str="$(printf '%03d' "$track_num")"
    recorded_lmode="none"

    if should_transcode "$orig_name"; then
      target_name="${track_str}.mp3"
      dest_track="$dest_abs/$folder_name/$target_name"
      recorded_lmode="$level_tag"

      if [ "$dry_run" -eq 1 ]; then
        if [ "${track_uptodate[t]}" -eq 1 ]; then
          echo "  [DRY-RUN] $target_name <- up-to-date (skip transcode/sync) [$orig_name]"
        elif [ "$level_mode" != "none" ]; then
          echo "  [DRY-RUN] $target_name <- rsgain ($level_tag) + transcode '$orig_name'"
        else
          echo "  [DRY-RUN] $target_name <- transcode '$orig_name'"
        fi
      else
        if [ "${track_uptodate[t]}" -eq 1 ]; then
          ln -s -- "$dest_track" "$album_stage/$target_name"
        else
          ff_args=(
            -nostdin -hide_banner -loglevel fatal -y
            -i "$src_file"
            -map_metadata 0
          )

          if [ "$level_mode" != "none" ]; then
            gain_db=""
            if [ "$level_mode" = "album" ]; then
              gain_db="${rsgain_album_gain:-${rg_gains[0]}}"
            else
              for (( g = 0; g < ${#rg_files[@]}; g++ )); do
                if [ "${rg_files[g]}" = "$orig_name" ]; then
                  gain_db="${rg_gains[g]}"
                  break
                fi
              done
            fi

            if ! [[ "$gain_db" =~ ^[+-]?[0-9]+(\.[0-9]+)?$ ]]; then
              echo "Error: Could not determine rsgain value for '$orig_name' (got '$gain_db')." >&2
              exit 1
            fi

            echo "  Transcoding $target_name <- $orig_name (gain: ${gain_db} dB, $level_tag)"
            ff_args+=(
              -af "volume=${gain_db}dB"
              -metadata REPLAYGAIN_ALGORITHM=
              -metadata REPLAYGAIN_REFERENCE_LOUDNESS=
              -metadata REPLAYGAIN_TRACK_GAIN=
              -metadata REPLAYGAIN_TRACK_PEAK=
              -metadata REPLAYGAIN_ALBUM_GAIN=
              -metadata REPLAYGAIN_ALBUM_PEAK=
            )
          else
            echo "  Transcoding $target_name <- $orig_name"
          fi

          ff_args+=(
            -vn -ac 1 -codec:a libmp3lame -q:a 2
            "$album_stage/$target_name"
          )

          ffmpeg "${ff_args[@]}"
          touch -r "$src_file" -- "$album_stage/$target_name"
        fi
      fi
    else
      if [[ "$orig_name" == *.* && "$orig_name" != .* ]]; then
        ext=".${orig_name##*.}"
      elif [[ "${orig_name#.}" == *.* ]]; then
        ext=".${orig_name##*.}"
      else
        ext=""
      fi
      target_name="${track_str}${ext}"

      if [ "$dry_run" -eq 1 ]; then
        echo "  [DRY-RUN] $target_name <- copy '$orig_name'"
      else
        ln -s -- "$src_file" "$album_stage/$target_name"
      fi
    fi

    printf '%s,%s,%s,%s,%s\n' \
      "$(csv_escape "$folder_name")" \
      "$(csv_escape "$track_str")" \
      "$(csv_escape "$orig_name")" \
      "$(csv_escape "$target_name")" \
      "$(csv_escape "$recorded_lmode")" >> "$stage_dir/tracks_${folder_name}.csv.new"
  done

  if [ "$dry_run" -eq 0 ]; then
    rsync "${rsync_opts[@]}" -- "$album_stage" "$dest_slash"
    mv -- "$stage_dir/tracks_${folder_name}.csv.new" "$stage_dir/tracks_${folder_name}.csv"
    write_csv_files
  fi

  rm -rf -- "$album_stage"
done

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
