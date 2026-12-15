#!/bin/sh
# Install and update script: installs the Cartographer Python package for
# Klippy, turns the stock probe off and links /dev/cartographer.
#
# oc-plugin runs it with the OC_* variables set. It can also be run by hand,
# `sh /usr/data/opencreator/plugins/cartographer/bin/install.sh`, for example to
# reinstall the package: the paths then default to the printer's.

PACKAGE="cartographer3d-plugin"
VERSION="1.11.0"

here=$(cd "$(dirname "$0")" && pwd)
OC_PLUGIN_DIR=${OC_PLUGIN_DIR:-$(dirname "$here")}
OC_PLUGIN_ID=${OC_PLUGIN_ID:-$(basename "$OC_PLUGIN_DIR")}
OC_PLUGIN_DATA=${OC_PLUGIN_DATA:-$(dirname "$OC_PLUGIN_DIR")/.data/$OC_PLUGIN_ID}
OC_KLIPPER_DIR=${OC_KLIPPER_DIR:-/usr/data/opencreator/klipper/klipper}
OC_CONFIG_DIR=${OC_CONFIG_DIR:-/usr/data/opencreator/klipper/config}

python="$(dirname "$OC_KLIPPER_DIR")/klippy-env/bin/python"
site="$OC_PLUGIN_DATA/site"

fail() {
    echo "error: $*" >&2
    exit 1
}

[ -x "$python" ] || fail "no Klippy Python at $python"

# Checked before anything is downloaded or changed: Klipper wouldn't start
# with the plugin's config on a Kalico without z_reference, and Cartographer
# doesn't load without numpy
toolchanger="$OC_KLIPPER_DIR/klippy/extras/creator5_toolchanger.py"
grep -q z_reference "$toolchanger" 2>/dev/null ||
    fail "this Kalico ($OC_KLIPPER_DIR) has no [creator5_toolchanger] z_reference option; update OpenCreator first"
"$python" -c 'import numpy' 2>/dev/null || fail "Klippy's Python ($python) has no numpy, which Cartographer needs"
for cfg in "$OC_CONFIG_DIR"/*.cfg; do
    [ "${cfg##*/}" = printer.probe.cfg ] && continue
    grep -q '^\[probe\]' "$cfg" 2>/dev/null &&
        echo "warning: ${cfg##*/} has a [probe] section too; comment it out or Klipper won't start"
done

mkdir -p "$OC_PLUGIN_DATA" || fail "can't create $OC_PLUGIN_DATA"

# A swap cut short by a power cut left the old package aside: put it back
if [ ! -e "$site" ] && [ -d "$site.old" ]; then
    mv "$site.old" "$site"
fi

# pip: Klippy's own if it has one, else the copy bundled with Python's
# ensurepip, run straight from its wheel
if "$python" -m pip --version >/dev/null 2>&1; then
    set -- "$python" -m pip
else
    wheel=$("$python" -c '
import ensurepip, glob, os
found = sorted(glob.glob(os.path.join(os.path.dirname(ensurepip.__file__), "_bundled", "pip-*.whl")))
print(found[-1] if found else "")
' 2>/dev/null)
    [ -n "$wheel" ] || fail "Klippy's Python has no pip and no bundled pip wheel"
    set -- "$python" "$wheel/pip"
fi

echo "Installing $PACKAGE $VERSION into $site"
rm -rf "$site.new"
# Wheels only: nothing can be built on the printer. No cache: the root
# filesystem is small and the package is only downloaded on install and update.
"$@" install --target "$site.new" --upgrade --only-binary=:all: --no-cache-dir \
    --disable-pip-version-check --no-input --root-user-action=ignore \
    "$PACKAGE==$VERSION" || { rm -rf "$site.new"; fail "pip couldn't install $PACKAGE $VERSION"; }

# cartographer.extra needs Klippy's modules, so only the package itself and its
# dependency can be checked here
got=$("$python" -c '
import sys
sys.path.insert(0, sys.argv[1])
import numpy, typing_extensions, cartographer
print(cartographer.__version__)
' "$site.new") || { rm -rf "$site.new"; fail "the installed package doesn't import"; }
[ "$got" = "$VERSION" ] || { rm -rf "$site.new"; fail "installed version is $got, expected $VERSION"; }

rm -rf "$site.old"
if [ -e "$site" ]; then
    mv "$site" "$site.old" || fail "can't move the old package aside"
fi
mv "$site.new" "$site" || fail "can't move the new package into place"
rm -rf "$site.old"
echo "Installed $PACKAGE $got"

sh "$here/probe-cfg.sh" disable "$OC_CONFIG_DIR/printer.probe.cfg" || fail "couldn't turn the stock probe off"

# A probe calibration saved with SAVE_CONFIG brings [probe] back from printer.cfg
if grep -q '^#\*# \[probe\]' "$OC_CONFIG_DIR/printer.cfg" 2>/dev/null; then
    echo "warning: printer.cfg's SAVE_CONFIG block has a [probe] section; delete its #*# lines or Klipper won't start"
fi

sh "$here/serial-link.sh" --once
exit 0
