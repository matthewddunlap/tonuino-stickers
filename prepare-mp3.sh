#!/usr/bin/env bash
set -eo pipefail

dry_run=0

usage() {
  cat <<EOF
Usage: $(basename "$0") [-n|--dry-run] <directory>

Recursively finds directories containing audio files, renames tracks inside
each to 001.<ext>, 002.<ext>, ... with relative symlinks from the original
filenames, and renames each album directory to sequential non-overlapping
numbers (01, 02, ...) with relative symlinks from the original directory names.
EOF
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    -n|--dry-run)
      dry_run=1
      shift
      ;;
    -h|--help)
      usage
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "Unknown option: $1" >&2
      usage
      ;;
    *)
      break
      ;;
  esac
done

[ "$#" -eq 1 ] || usage

root="${1%/}"
[ -z "$root" ] && root="/"

# Prevent paths starting with '-' from being parsed as flags
case "$root" in
  /*|./*|../*|.|..) ;;
  *) root="./$root" ;;
esac

if [ ! -d "$root" ]; then
  echo "Error: '$root' is not a directory." >&2
  exit 1
fi

find_audio_in_dir() {
  local dir="$1"
  find -H "$dir" -maxdepth 1 -type f \( \
    -iname '*.mp3' -o -iname '*.flac' -o -iname '*.m4a' -o \
    -iname '*.aac' -o -iname '*.ogg'  -o -iname '*.opus' -o \
    -iname '*.wav' -o -iname '*.wma'  -o -iname '*.alac' -o \
    -iname '*.aiff' \
  \) -print0
}

process_tracks() {
  local dir="$1"
  local -a tracks=()
  local file

  while IFS= read -r -d '' file; do
    tracks+=("$file")
  done < <(find_audio_in_dir "$dir" | LC_ALL=C sort -z)

  [ "${#tracks[@]}" -gt 0 ] || return 0

  local i old_name ext new_name track_num
  for (( i = 0; i < ${#tracks[@]}; i++ )); do
    old_name="$(basename -- "${tracks[i]}")"
    track_num=$(( i + 1 ))

    if [[ "$old_name" == *.* && "$old_name" != .* ]]; then
      ext=".${old_name##*.}"
    elif [[ "${old_name#.}" == *.* ]]; then
      ext=".${old_name##*.}"
    else
      ext=""
    fi

    new_name="$(printf '%03d%s' "$track_num" "$ext")"

    if [ "$old_name" = "$new_name" ]; then
      continue
    fi

    if [ -e "$dir/$new_name" ] || [ -L "$dir/$new_name" ]; then
      echo "Warning: skipping '$dir/$old_name' -> '$new_name' (target already exists)" >&2
      continue
    fi

    if [ "$dry_run" -eq 1 ]; then
      echo "[DRY-RUN] $dir: '$old_name' -> '$new_name' (symlink '$old_name' -> '$new_name')"
    else
      (
        cd -- "$dir"
        mv -- "$old_name" "$new_name"
        ln -s -- "$new_name" "$old_name"
      )
    fi
  done
}

album_dirs=()
while IFS= read -r -d '' dir; do
  if IFS= read -r -d '' _ < <(find_audio_in_dir "$dir"); then
    album_dirs+=("$dir")
  fi
done < <(find -H "$root" -mindepth 1 -type d -print0 | LC_ALL=C sort -z)

if [ "${#album_dirs[@]}" -eq 0 ]; then
  echo "No directories containing audio files found under '$root'."
  exit 0
fi

target_dir_names=()

# 1. Assign directory numbers and rename tracks inside each album directory
for (( i = 0; i < ${#album_dirs[@]}; i++ )); do
  album_num=$(( i + 1 ))
  target_dir_names+=("$(printf '%02d' "$album_num")")
  process_tracks "${album_dirs[i]}"
done

# 2. Rename album directories in reverse order so nested parent paths remain valid
for (( i = ${#album_dirs[@]} - 1; i >= 0; i-- )); do
  dir="${album_dirs[i]}"
  parent="$(dirname -- "$dir")"
  old_name="$(basename -- "$dir")"
  new_name="${target_dir_names[i]}"

  if [ "$old_name" = "$new_name" ]; then
    continue
  fi

  if [ -e "$parent/$new_name" ] || [ -L "$parent/$new_name" ]; then
    echo "Warning: skipping '$dir' -> '$new_name' (target already exists)" >&2
    continue
  fi

  if [ "$dry_run" -eq 1 ]; then
    echo "[DRY-RUN] $parent: '$old_name' -> '$new_name' (symlink '$old_name' -> '$new_name')"
  else
    (
      cd -- "$parent"
      mv -- "$old_name" "$new_name"
      ln -s -- "$new_name" "$old_name"
    )
  fi
done
