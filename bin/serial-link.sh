#!/bin/sh
# Keeps /dev/cartographer pointing at the Cartographer probe's USB serial port.
#
# The printer has no udev, so there is no /dev/serial/by-id, and the probe's
# ttyACM number depends on what else is plugged in. Every 2 s this looks at
# each ttyACM port's USB device and links /dev/cartographer to the one whose
# manufacturer is "Cartographer", or removes the link while none is connected.
# It only ever replaces or removes a symlink: a real file or device at that
# path is left alone.
#
#   serial-link.sh          keep the link up to date (the plugin's service)
#   serial-link.sh --once   update it once and exit (used by the install script)
#
# SYSFS, DEV and INTERVAL override /sys, /dev and the 2 s period (for tests).

SYSFS=${SYSFS:-/sys}
DEV=${DEV:-/dev}
INTERVAL=${INTERVAL:-2}
LINK="$DEV/cartographer"
MANUFACTURER=Cartographer

last=

# Print a message only when it differs from the last one printed.
note() {
    [ "$1" = "$last" ] && return
    last=$1
    echo "$1"
}

# The /dev path of the first ttyACM port whose USB device is a Cartographer.
# The tty's "device" is the USB interface; its parent is the USB device.
find_port() {
    for tty in "$SYSFS"/class/tty/ttyACM*; do
        [ -e "$tty/device/../manufacturer" ] || continue
        IFS= read -r maker < "$tty/device/../manufacturer" || [ -n "$maker" ] || continue
        if [ "$maker" = "$MANUFACTURER" ]; then
            echo "$DEV/${tty##*/}"
            return
        fi
    done
}

sync_link() {
    port=$(find_port)
    if [ -e "$LINK" ] && [ ! -L "$LINK" ]; then
        note "not touching $LINK: it isn't a symlink"
        return
    fi
    current=
    [ -L "$LINK" ] && current=$(readlink "$LINK")
    if [ -z "$port" ]; then
        if [ -n "$current" ]; then
            rm -f "$LINK" && note "removed $LINK: no Cartographer connected"
        else
            last=
        fi
        return
    fi
    [ "$current" = "$port" ] && return
    tmp="$DEV/.cartographer.$$"
    rm -f "$tmp"
    if ln -s "$port" "$tmp" && mv -f "$tmp" "$LINK"; then
        note "linked $LINK -> $port"
    else
        rm -f "$tmp"
        note "couldn't link $LINK -> $port"
    fi
}

if [ "$1" = "--once" ]; then
    sync_link
    exit 0
fi

while :; do
    sync_link
    sleep "$INTERVAL"
done
