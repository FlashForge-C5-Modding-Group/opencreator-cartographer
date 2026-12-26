#!/bin/sh
# Uninstall script: removes /dev/cartographer.
#
# The Python package in OC_PLUGIN_DATA/site is left for oc-plugin, which deletes
# the plugin's data folder on `oc-plugin remove` (and keeps it with
# --keep-data, so a reinstall doesn't need to download it again).

DEV=${DEV:-/dev}

link="$DEV/cartographer"
if [ -L "$link" ]; then
    case $(readlink "$link") in
    "$DEV"/ttyACM*)
        rm -f "$link" && echo "Removed $link"
        ;;
    esac
fi
exit 0
