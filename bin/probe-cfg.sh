#!/bin/sh
# Turns the stock probe's [probe] section off and back on.
#
#   probe-cfg.sh disable FILE   comment out the [probe] section in FILE
#   probe-cfg.sh restore FILE   undo it
#
# Kalico refuses a [probe] section next to a Cartographer that registers as the
# printer's probe. Each line of the section, from its header up to the next
# section header or the end of the file, gets the MARK prefix; restoring takes
# exactly that prefix off again, so the file is back byte for byte. Both are
# safe to run again.

MARK='#cartographer# '
HEADER='^\[probe\][[:space:]]*\([#;].*\)\{0,1\}$'

usage() {
    echo "usage: $0 disable|restore FILE" >&2
    exit 2
}

[ $# -eq 2 ] || usage
action=$1
file=$2

if [ ! -f "$file" ]; then
    echo "note: $file doesn't exist; nothing to do"
    exit 0
fi

# Write the sed output over FILE, keeping its mode, only when it changes.
rewrite() {
    tmp="$file.cartographer.$$"
    cp -p "$file" "$tmp" || exit 1
    if ! sed "$1" "$file" > "$tmp"; then
        rm -f "$tmp"
        exit 1
    fi
    if cmp -s "$file" "$tmp"; then
        rm -f "$tmp"
        return 1
    fi
    mv -f "$tmp" "$file"
}

case $action in
disable)
    if ! grep -q "$HEADER" "$file"; then
        if grep -q "^$MARK" "$file"; then
            echo "[probe] in $file is already commented out"
        else
            echo "note: no [probe] section in $file; nothing to comment out"
        fi
        exit 0
    fi
    rewrite "/$HEADER/,/^\[/{
/^\[/{
/$HEADER/!b
}
s/^/$MARK/
}" && echo "Commented out [probe] in $file (stock probe off)"
    ;;
restore)
    if ! grep -q "^$MARK" "$file"; then
        echo "note: nothing of ours to restore in $file"
        exit 0
    fi
    rewrite "s/^$MARK//" && echo "Restored [probe] in $file"
    ;;
*)
    usage
    ;;
esac
exit 0
