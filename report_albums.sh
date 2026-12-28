#!/usr/bin/env bash
set -eo pipefail

target=""
show_tracks=0
tsv=0

usage() {
  cat <<EOF
Usage: $(basename "$0") [--tracks] [--tsv] <sd_card_dir>

Reads albums.csv (or tracks.csv with --tracks) from <sd_card_dir> and prints
a formatted report without needing access to the source music directory.
EOF
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tracks)
      show_tracks=1
      shift
      ;;
    -t|--tsv)
      tsv=1
      shift
      ;;
    -h|--help)
      usage
      ;;
    -*)
      echo "Unknown option: $1" >&2
      usage
      ;;
    *)
      [ -z "$target" ] || { echo "Error: Unexpected argument '$1'." >&2; usage; }
      target="$1"
      shift
      ;;
  esac
done

[ -n "$target" ] || usage
[ -d "$target" ] || { echo "Error: '$target' is not a directory." >&2; exit 1; }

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

if [ "$show_tracks" -eq 1 ]; then
  csv_file="${target%/}/tracks.csv"
  [ -f "$csv_file" ] || { echo "Error: '$csv_file' not found." >&2; exit 1; }

  row_folders=()
  row_tracks=()
  row_targets=()
  row_origs=()
  max_target=6

  line_no=0
  while IFS= read -r line || [ -n "$line" ]; do
    line_no=$((line_no + 1))
    [ "$line_no" -eq 1 ] && continue
    [ -n "$line" ] || continue
    parse_csv_line "$line"
    row_folders+=("${CSV_FIELDS[0]}")
    row_tracks+=("${CSV_FIELDS[1]}")
    row_origs+=("${CSV_FIELDS[2]}")
    row_targets+=("${CSV_FIELDS[3]}")
    [ "${#CSV_FIELDS[3]}" -gt "$max_target" ] && max_target="${#CSV_FIELDS[3]}"
  done < "$csv_file"

  if [ "$tsv" -eq 1 ]; then
    printf 'FOLDER\tTRACK\tTARGET\tORIGINAL\n'
    for (( r = 0; r < ${#row_folders[@]}; r++ )); do
      printf '%s\t%s\t%s\t%s\n' "${row_folders[r]}" "${row_tracks[r]}" "${row_targets[r]}" "${row_origs[r]}"
    done
  else
    sep_t="$(printf '%*s' "$max_target" '' | tr ' ' '-')"
    printf "%-6s  %-5s  %-${max_target}s  %s\n" "FOLDER" "TRACK" "TARGET" "ORIGINAL"
    printf "%-6s  %-5s  %-${max_target}s  %s\n" "------" "-----" "$sep_t" "--------"
    for (( r = 0; r < ${#row_folders[@]}; r++ )); do
      printf "%-6s  %-5s  %-${max_target}s  %s\n" "${row_folders[r]}" "${row_tracks[r]}" "${row_targets[r]}" "${row_origs[r]}"
    done
  fi
else
  csv_file="${target%/}/albums.csv"
  [ -f "$csv_file" ] || { echo "Error: '$csv_file' not found." >&2; exit 1; }

  row_folders=()
  row_artists=()
  row_albums=()
  row_counts=()
  max_artist=6

  line_no=0
  while IFS= read -r line || [ -n "$line" ]; do
    line_no=$((line_no + 1))
    [ "$line_no" -eq 1 ] && continue
    [ -n "$line" ] || continue
    parse_csv_line "$line"
    row_folders+=("${CSV_FIELDS[0]}")
    row_artists+=("${CSV_FIELDS[1]}")
    row_albums+=("${CSV_FIELDS[2]}")
    row_counts+=("${CSV_FIELDS[3]}")
    [ "${#CSV_FIELDS[1]}" -gt "$max_artist" ] && max_artist="${#CSV_FIELDS[1]}"
  done < "$csv_file"

  if [ "$tsv" -eq 1 ]; then
    printf 'FOLDER\tTRACKS\tARTIST\tALBUM\n'
    for (( r = 0; r < ${#row_folders[@]}; r++ )); do
      printf '%s\t%s\t%s\t%s\n' "${row_folders[r]}" "${row_counts[r]}" "${row_artists[r]}" "${row_albums[r]}"
    done
  else
    sep_a="$(printf '%*s' "$max_artist" '' | tr ' ' '-')"
    printf "%-6s  %-6s  %-${max_artist}s  %s\n" "FOLDER" "TRACKS" "ARTIST" "ALBUM"
    printf "%-6s  %-6s  %-${max_artist}s  %s\n" "------" "------" "$sep_a" "-----"
    for (( r = 0; r < ${#row_folders[@]}; r++ )); do
      printf "%-6s  %-6s  %-${max_artist}s  %s\n" "${row_folders[r]}" "${row_counts[r]}" "${row_artists[r]}" "${row_albums[r]}"
    done
  fi
fi
