#!/bin/sh
# Verify the site is publish-ready:
#   1. every local href/src reference resolves to a real file
#   2. no JPEG carries EXIF/IPTC metadata (privacy + bytes)
# HTML comments are ignored. Run by `make check`.
set -u
cd "$(dirname "$0")/.." || exit 1

fail=0
for page in $(find site -name '*.html' | sort); do
    dir=$(dirname "$page")
    refs=$(sed '/<!--/,/-->/d' "$page" |
           grep -oE '(src|href)="[^"]*"' |
           sed -E 's/^(src|href)="//; s/"$//' |
           grep -vE '^(https?:|mailto:|//|#)' || true)
    for ref in $refs; do
        path=${ref%%\?*}
        path=${path%%#*}
        [ -n "$path" ] || continue
        case $path in
            /*) target="site$path" ;;
            *)  target="$dir/$path" ;;
        esac
        if [ ! -f "$target" ] && [ ! -f "$target/index.html" ]; then
            echo "$page: missing local reference: $ref" >&2
            fail=1
        fi
    done
done
[ "$fail" -eq 0 ] && echo "check: all local references resolve."

# JPEGs must ship without EXIF/IPTC metadata; `make exif` strips it.
python3 scripts/strip-exif.py --check || fail=1

exit "$fail"
