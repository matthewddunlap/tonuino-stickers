#!/usr/bin/env bash
set -eo pipefail

root=""
tsv=0

usage() {
  cat <<EOF
Usage: $(basename "$0") [--tsv] [--source] <directory>

Recursively finds two-digit directories (00..99) under <directory> and prints
a report of the directory number, artist name (parent directory), and album
name (symlink pointing to the two-digit directory).
EOF
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --source)
      [ "$#" -ge 2 ] || { echo "Error: --source requires a path." >&2; usage; }
      root="$2"
      shift 2
      ;;
    --source=*)
      root="${1#--source=}"
      shift
      ;;
    -t|--tsv)
      tsv=1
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
      [ -z "$root" ] || { echo "Error: Unexpected argument '$1'." >&2; usage; }
      root="$1"
      shift
      ;;
  esac
done

if [ -z "$root" ] && [ "$#" -eq 1 ]; then
  root="$1"
fi

[ -n "$root" ] || usage

root="${root%/}"
[ -z "$root" ] && root="/"
case "$root" in
  /*|./*|../*|.|..) ;;
  *) root="./$root" ;;
esac

if [ ! -d "$root" ]; then
  echo "Error: '$root' is not a directory." >&2
  exit 1
fi

all_dirs=()
buckets=()
i=0

while IFS= read -r -d '' dir; do
  all_dirs+=("$dir")
  name="$(basename -- "$dir")"
  idx=$((10#$name))
  buckets[idx]="${buckets[idx]:+${buckets[idx]} }$i"
  i=$((i + 1))
done < <(find -H "$root" -mindepth 1 -type d -name '[0-9][0-9]' -prune -print0 | LC_ALL=C sort -z)

if [ "${#all_dirs[@]}" -eq 0 ]; then
  echo "No two-digit directories found under '$root'."
  exit 0
fi

row_nums=()
row_artists=()
row_albums=()
max_artist=6

for (( idx = 0; idx <= 99; idx++ )); do
  [ -n "${buckets[idx]}" ] || continue
  for dir_idx in ${buckets[idx]}; do
    dir="${all_dirs[dir_idx]}"
    num="$(basename -- "$dir")"
    parent="$(dirname -- "$dir")"
    artist="$(cd -- "$parent" && basename -- "$PWD")"
    dir_abs="$(cd -- "$dir" && pwd -P)"

    albums=()
    while IFS= read -r -d '' link; do
      if ( cd -- "$link" 2>/dev/null && [ "$(pwd -P)" = "$dir_abs" ] ); then
        albums+=("$(basename -- "$link")")
      fi
    done < <(find -H "$parent" -maxdepth 1 -type l -print0 | LC_ALL=C sort -z)

    if [ "${#albums[@]}" -eq 0 ]; then
      album="(no symlink)"
    else
      album="${albums[0]}"
      for (( a = 1; a < ${#albums[@]}; a++ )); do
        album="$album, ${albums[a]}"
      done
    fi

    row_nums+=("$num")
    row_artists+=("$artist")
    row_albums+=("$album")

    if [ "${#artist}" -gt "$max_artist" ]; then
      max_artist="${#artist}"
    fi
  done
done

if [ "$tsv" -eq 1 ]; then
  printf 'NUM\tARTIST\tALBUM\n'
  for (( r = 0; r < ${#row_nums[@]}; r++ )); do
    printf '%s\t%s\t%s\n' "${row_nums[r]}" "${row_artists[r]}" "${row_albums[r]}"
  done
else
  sep="$(printf '%*s' "$max_artist" '' | tr ' ' '-')"
  printf "%-4s  %-${max_artist}s  %s\n" "NUM" "ARTIST" "ALBUM"
  printf "%-4s  %-${max_artist}s  %s\n" "---" "$sep" "-----"
  for (( r = 0; r < ${#row_nums[@]}; r++ )); do
    printf "%-4s  %-${max_artist}s  %s\n" "${row_nums[r]}" "${row_artists[r]}" "${row_albums[r]}"
  done
fi
