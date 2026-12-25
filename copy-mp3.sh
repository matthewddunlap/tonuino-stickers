#!/usr/bin/env bash
set -eo pipefail

source=""
destination=""
dry_run=0

usage() {
  cat <<EOF
Usage: $(basename "$0") --source <dir> --destination <dir> [-n|--dry-run]

Recursively finds two-digit directories (00..99) under --source and rsyncs
them into --destination using FAT-compatible options (skips symlinks, omits
Unix permissions/ownership/directory times, and uses --modify-window=1).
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

normalize_path() {
  local p="${1%/}"
  [ -z "$p" ] && p="/"
  case "$p" in
    /*|./*|../*|.|..) ;;
    *) p="./$p" ;;
  esac
  printf '%s' "$p"
}

source="$(normalize_path "$source")"
destination="$(normalize_path "$destination")"

if [ ! -d "$source" ]; then
  echo "Error: Source '$source' is not a directory." >&2
  exit 1
fi

if [ ! -d "$destination" ]; then
  echo "Error: Destination '$destination' is not a directory (is the FAT drive mounted?)." >&2
  exit 1
fi

declare -a by_num=()
found=0

while IFS= read -r -d '' dir; do
  name="$(basename -- "$dir")"
  idx=$((10#$name))
  if [ -n "${by_num[idx]}" ]; then
    echo "Error: Duplicate directory name '$name' found:" >&2
    echo "  1) ${by_num[idx]}" >&2
    echo "  2) $dir" >&2
    exit 1
  fi
  by_num[idx]="$dir"
  found=1
done < <(find -H "$source" -mindepth 1 -type d -name '[0-9][0-9]' -prune -print0)

if [ "$found" -eq 0 ]; then
  echo "No two-digit directories found under '$source'."
  exit 0
fi

dest_slash="${destination%/}/"
rsync_opts=(-rtO --modify-window=1 -v --progress)
if [ "$dry_run" -eq 1 ]; then
  rsync_opts+=(-n)
fi

for (( idx = 0; idx <= 99; idx++ )); do
  dir="${by_num[idx]}"
  [ -n "$dir" ] || continue
  echo "Syncing '$dir' -> '$dest_slash$(basename -- "$dir")/'"
  rsync "${rsync_opts[@]}" -- "$dir" "$dest_slash"
done
