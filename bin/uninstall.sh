#!/bin/sh
# Uninstall script: turns the stock probe back on and removes /dev/cartographer.
#
# The Python package in OC_PLUGIN_DATA/site is left for oc-plugin, which deletes
# the plugin's data folder on `oc-plugin remove` (and keeps it with
# --keep-data, so a reinstall doesn't need to download it again).

here=$(cd "$(dirname "$0")" && pwd)
OC_CONFIG_DIR=${OC_CONFIG_DIR:-/usr/data/opencreator/klipper/config}
DEV=${DEV:-/dev}

sh "$here/probe-cfg.sh" restore "$OC_CONFIG_DIR/printer.probe.cfg"

link="$DEV/cartographer"
if [ -L "$link" ]; then
    case $(readlink "$link") in
    "$DEV"/ttyACM*)
        rm -f "$link" && echo "Removed $link"
        ;;
    esac
fi
exit 0
