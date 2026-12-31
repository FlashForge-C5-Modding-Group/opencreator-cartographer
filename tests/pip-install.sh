#!/bin/sh
# Runs bin/install.sh for real (it downloads the package from PyPI) against a
# throwaway Klippy layout: a venv made --without-pip from $PYTHON, and a fake
# /dev and /sys. Then runs it again (the update path).
#
#   PYTHON=/path/to/python3.13 sh tests/pip-install.sh
#
# Without --system-site-packages the venv has no pip, so install.sh has to use
# the pip wheel bundled with $PYTHON's ensurepip, as on the printer. Set
# VENV_ARGS=--system-site-packages to test `python -m pip` instead (when
# $PYTHON has pip installed).

root=$(cd "$(dirname "$0")/.." && pwd)
VERSION=$(cat "$root/package-version")
PYTHON=${PYTHON:-python3}
SH=${SH:-sh}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
fails=0
check() {
    desc=$1; shift
    if "$@"; then echo "ok: $desc"; else fails=$((fails + 1)); echo "FAIL: $desc"; fi
}

export OC_KLIPPER_DIR="$T/klipper/klipper" \
    OC_PLUGIN_ID=cartographer OC_PLUGIN_DIR="$root" OC_PLUGIN_DATA="$T/plugins/.data/cartographer" \
    DEV="$T/dev" SYSFS="$T/sys"
mkdir -p "$OC_KLIPPER_DIR/klippy/extras" "$DEV" "$SYSFS/class/tty" "$T/stubs"
# a Kalico that supports several probes
printf 'class ProbeList:\n    pass\n' > "$OC_KLIPPER_DIR/klippy/extras/probe.py"
"$PYTHON" -m venv --without-pip $VENV_ARGS "$T/klipper/klippy-env" || exit 1
py="$T/klipper/klippy-env/bin/python"
if "$py" -m pip --version >/dev/null 2>&1; then echo "venv has pip"; else echo "venv has no pip"; fi
# Klippy's numpy comes from the system site on the printer; a stub stands in
# for it here when the venv has none (only importing it is checked)
if ! "$py" -c 'import numpy' 2>/dev/null; then
    : > "$T/stubs/numpy.py"
    echo "$T/stubs" > "$("$py" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')/stubs.pth"
fi

out=$($SH "$root/bin/install.sh" 2>&1)
code=$?
echo "$out"
check "install exits 0" [ $code = 0 ]
version() { "$py" -c 'import sys; sys.path.insert(0, sys.argv[1]); import cartographer; print(cartographer.__version__, cartographer.__file__)' "$OC_PLUGIN_DATA/site"; }
got=$(version)
echo "imported: $got"
check "package $VERSION imports from site" [ "${got%% *}" = "$VERSION" ]
check "typing_extensions installed alongside" [ -f "$OC_PLUGIN_DATA/site/typing_extensions.py" ]

$SH "$root/bin/install.sh"
check "second run (update) exits 0" [ $? = 0 ]
clean() { [ ! -e "$OC_PLUGIN_DATA/site.new" ] && [ ! -e "$OC_PLUGIN_DATA/site.old" ]; }
check "second run: no leftovers" clean
got=$(version)
check "second run: package still imports" [ "${got%% *}" = "$VERSION" ]

[ "$fails" = 0 ] && echo "all ok"
[ "$fails" = 0 ]
