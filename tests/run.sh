#!/bin/sh
# Tests for serial-link.sh, probe-cfg.sh and uninstall.sh against a fake sysfs
# tree, /dev and config folder. POSIX sh; run with the shell to test, e.g.
#   busybox sh tests/run.sh      dash tests/run.sh

root=$(cd "$(dirname "$0")/.." && pwd)
bin="$root/bin"
stock="$root/tests/printer.probe.cfg"
SH=   # may be several words, e.g. "busybox sh"

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
fails=0
passes=0

pass() { passes=$((passes + 1)); }
fail() { fails=$((fails + 1)); echo "FAIL: $*"; }
check() {   # check DESCRIPTION COMMAND...
    desc=$1; shift
    if "$@"; then pass; else fail "$desc"; fi
}

# ---- fake sysfs -----------------------------------------------------------------

export SYSFS="$T/sys" DEV="$T/dev"

reset_tree() {
    rm -rf "$SYSFS" "$DEV"
    mkdir -p "$SYSFS/class/tty" "$SYSFS/devices/usb1" "$DEV"
}

# add_acm N USBDEV MANUFACTURER: a CDC-ACM port ttyACMN on USB device USBDEV,
# laid out as the kernel does: class/tty/ttyACMN is a link into the
# interface's tty folder, whose "device" links back to the interface.
add_acm() {
    usb="$SYSFS/devices/usb1/$2"
    iface="$usb/$2:1.0"
    mkdir -p "$iface/tty/ttyACM$1"
    printf '%s\n' "$3" > "$usb/manufacturer"
    ln -s "../../../$2:1.0" "$iface/tty/ttyACM$1/device"
    ln -s "../../devices/usb1/$2/$2:1.0/tty/ttyACM$1" "$SYSFS/class/tty/ttyACM$1"
    : > "$DEV/ttyACM$1"
}

remove_acm() {   # remove_acm N USBDEV
    rm -f "$SYSFS/class/tty/ttyACM$1" "$DEV/ttyACM$1"
    rm -rf "$SYSFS/devices/usb1/$2"
}

link_once() { out=$( "$bin/serial-link.sh" --once 2>&1); }
link_is() { [ -L "$DEV/cartographer" ] && [ "$(readlink "$DEV/cartographer")" = "$DEV/$1" ]; }
no_link() { [ ! -e "$DEV/cartographer" ] && [ ! -L "$DEV/cartographer" ]; }
out_is() { [ "$out" = "$1" ]; }

# ---- serial-link.sh ---------------------------------------------------------------

reset_tree
link_once
check "no ports: no link" no_link
check "no ports: silent" out_is ""

add_acm 0 1-1 Cartographer
link_once
check "plugged: linked to ttyACM0" link_is ttyACM0
check "plugged: logged" out_is "linked $DEV/cartographer -> $DEV/ttyACM0"
link_once
check "steady: link kept" link_is ttyACM0
check "steady: silent" out_is ""

remove_acm 0 1-1
link_once
check "unplugged: link removed" no_link
check "unplugged: logged" out_is "removed $DEV/cartographer: no Cartographer connected"
link_once
check "still unplugged: silent" out_is ""

# replugged after another ACM device took ttyACM0
add_acm 0 1-2 Klipper
add_acm 1 1-1 Cartographer
link_once
check "replugged as ttyACM1: relinked" link_is ttyACM1
check "replugged: logged" out_is "linked $DEV/cartographer -> $DEV/ttyACM1"

# the link was left behind pointing at the old port
reset_tree
add_acm 2 1-1 Cartographer
ln -s "$DEV/ttyACM0" "$DEV/cartographer"
link_once
check "stale link: moved to ttyACM2" link_is ttyACM2

reset_tree
add_acm 0 1-2 Klipper
add_acm 1 1-3 Cartographer3D
add_acm 2 1-4 cartographer
link_once
check "other ACM devices: no link" no_link
check "other ACM devices: silent" out_is ""

# a port whose USB device has no manufacturer string
reset_tree
mkdir -p "$SYSFS/devices/usb1/1-5/1-5:1.0/tty/ttyACM0"
ln -s "../../../1-5:1.0" "$SYSFS/devices/usb1/1-5/1-5:1.0/tty/ttyACM0/device"
ln -s "../../devices/usb1/1-5/1-5:1.0/tty/ttyACM0" "$SYSFS/class/tty/ttyACM0"
add_acm 1 1-1 Cartographer
link_once
check "port without manufacturer skipped" link_is ttyACM1

reset_tree
add_acm 0 1-1 Cartographer
printf 'mine\n' > "$DEV/cartographer"
link_once
check "regular file: left alone" [ ! -L "$DEV/cartographer" ]
check "regular file: content kept" [ "$(cat "$DEV/cartographer")" = mine ]
check "regular file: said so" out_is "not touching $DEV/cartographer: it isn't a symlink"
rm -f "$DEV/cartographer"
remove_acm 0 1-1
mkdir "$DEV/cartographer"
link_once
real_dir() { [ -d "$DEV/cartographer" ] && [ ! -L "$DEV/cartographer" ]; }
check "directory: left alone" real_dir

# the service: follows a replug, logs each change once
reset_tree
add_acm 0 1-1 Cartographer
INTERVAL=0.1  "$bin/serial-link.sh" > "$T/service.log" 2>&1 &
service=$!
sleep 1
check "service: linked" link_is ttyACM0
remove_acm 0 1-1
sleep 1
check "service: unlinked" no_link
add_acm 3 1-1 Cartographer
sleep 1
check "service: relinked to ttyACM3" link_is ttyACM3
kill "$service"
wait "$service" 2>/dev/null
expected="linked $DEV/cartographer -> $DEV/ttyACM0
removed $DEV/cartographer: no Cartographer connected
linked $DEV/cartographer -> $DEV/ttyACM3"
check "service: one line per change" [ "$(cat "$T/service.log")" = "$expected" ]

# ---- probe-cfg.sh -------------------------------------------------------------------

cfg="$T/printer.probe.cfg"
probe() { out=$( "$bin/probe-cfg.sh" "$1" "$cfg" 2>&1); code=$?; }
same() { cmp -s "$1" "$2"; }
no_active() { ! grep -q '^\[probe\]' "$cfg"; }

cp "$stock" "$cfg"
probe disable
check "stock: disable exits 0" [ "$code" = 0 ]
check "stock: [probe] gone" no_active
check "stock: every line marked" [ "$(grep -vc '^#cartographer# ' "$cfg")" = 0 ]
cp "$cfg" "$T/once"
probe disable
check "stock: second disable changes nothing" same "$cfg" "$T/once"
check "stock: second disable says so" out_is "[probe] in $cfg is already commented out"
probe restore
check "stock: restore is byte-identical" same "$cfg" "$stock"
probe restore
check "stock: second restore changes nothing" same "$cfg" "$stock"

# a section in the middle, a look-alike section and a header with a comment
printf '%s\n' "[mcu]" "serial: /dev/x" "" "[probe] # stock pin" "pin: ^!eboard:PG0" "#x_offset: 1" "" \
    "[probe_eddy_current e]" "z_offset: 1" "[stepper_z]" "endstop_pin: probe:z_virtual_endstop" > "$cfg"
cp "$cfg" "$T/orig"
probe disable
printf '%s\n' "[mcu]" "serial: /dev/x" "" "#cartographer# [probe] # stock pin" "#cartographer# pin: ^!eboard:PG0" \
    "#cartographer# #x_offset: 1" "#cartographer# " "[probe_eddy_current e]" "z_offset: 1" "[stepper_z]" \
    "endstop_pin: probe:z_virtual_endstop" > "$T/want"
check "middle: only [probe] commented" same "$cfg" "$T/want"
probe restore
check "middle: restore is byte-identical" same "$cfg" "$T/orig"

# no newline at the end of the file
printf '[a]\nx: 1\n[probe]\npin: PG0' > "$cfg"
cp "$cfg" "$T/orig"
probe disable
check "no final newline: commented" [ "$(tail -n 1 "$cfg")" = "#cartographer# pin: PG0" ]
probe restore
check "no final newline: restore is byte-identical" same "$cfg" "$T/orig"

# CRLF line ends
printf '[probe]\r\npin: PG0\r\n[b]\r\n' > "$cfg"
cp "$cfg" "$T/orig"
probe disable
check "CRLF: commented" no_active
probe restore
check "CRLF: restore is byte-identical" same "$cfg" "$T/orig"

printf '%s\n' "[mcu]" "serial: /dev/x" "[probe_eddy_current e]" > "$cfg"
cp "$cfg" "$T/orig"
probe disable
check "no section: exits 0" [ "$code" = 0 ]
check "no section: unchanged" same "$cfg" "$T/orig"
check "no section: says so" out_is "note: no [probe] section in $cfg; nothing to comment out"
probe restore
check "no section: restore leaves it alone" same "$cfg" "$T/orig"

rm -f "$cfg"
probe disable
check "no file: exits 0" [ "$code" = 0 ]
check "no file: not created" [ ! -e "$cfg" ]

cp "$stock" "$cfg"
chmod 640 "$cfg"
probe disable
check "mode kept" [ "$(ls -l "$cfg" | cut -c1-10)" = "-rw-r-----" ]

# ---- uninstall.sh ---------------------------------------------------------------------

reset_tree
mkdir -p "$T/config"
cp "$stock" "$T/config/printer.probe.cfg"
 "$bin/probe-cfg.sh" disable "$T/config/printer.probe.cfg" > /dev/null
ln -s "$DEV/ttyACM0" "$DEV/cartographer"
OC_CONFIG_DIR="$T/config"  "$bin/uninstall.sh" > /dev/null
check "uninstall: probe restored" same "$T/config/printer.probe.cfg" "$stock"
check "uninstall: link removed" no_link
ln -s "$T/elsewhere" "$DEV/cartographer"
OC_CONFIG_DIR="$T/config"  "$bin/uninstall.sh" > /dev/null
check "uninstall: someone else's link kept" [ -L "$DEV/cartographer" ]

# ---- install.sh checks (stopping before anything is downloaded or changed) -------------

# A Klippy layout whose Python is python3 with stub modules first on its path:
# numpy (present or failing to import) and a pip that records being run and
# fails, so nothing is downloaded.
oc="$T/oc"
stubs="$T/stubs"
mkdir -p "$oc/klipper/klipper/klippy/extras" "$oc/klipper/klippy-env/bin" "$oc/config" "$stubs/pip"
printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 "$@"\n' "$stubs" > "$oc/klipper/klippy-env/bin/python"
chmod +x "$oc/klipper/klippy-env/bin/python"
: > "$stubs/pip/__init__.py"
printf 'import sys\nif "--version" in sys.argv:\n    sys.exit(0)\nopen("%s", "w").close()\nsys.exit(3)\n' \
    "$T/pip-ran" > "$stubs/pip/__main__.py"
toolchanger="$oc/klipper/klipper/klippy/extras/creator5_toolchanger.py"
probe_cfg="$oc/config/printer.probe.cfg"

install() {
    rm -f "$T/pip-ran"
    cp "$stock" "$probe_cfg"
    out=$(OC_KLIPPER_DIR="$oc/klipper/klipper" OC_CONFIG_DIR="$oc/config" OC_PLUGIN_DATA="$oc/data" \
        $SH "$bin/install.sh" 2>&1)
    code=$?
}
has() { case $out in *"$1"*) return 0;; esac; return 1; }
probe_untouched() { same "$probe_cfg" "$stock"; }
pip_not_run() { [ ! -e "$T/pip-ran" ]; }

: > "$stubs/numpy.py"
install
check "no toolchanger module: fails" [ "$code" != 0 ]
check "no toolchanger module: says why" has "has no [creator5_toolchanger] z_reference option"
check "no toolchanger module: nothing downloaded" pip_not_run
check "no toolchanger module: [probe] left on" probe_untouched

printf 'class Toolchanger:\n    safe_z = 10\n' > "$toolchanger"
install
check "old Kalico: fails" [ "$code" != 0 ]
check "old Kalico: says why" has "has no [creator5_toolchanger] z_reference option"
check "old Kalico: nothing downloaded" pip_not_run
check "old Kalico: [probe] left on" probe_untouched

printf "z_reference = config.getchoice('z_reference', ['station', 't0'])\n" > "$toolchanger"
printf 'raise ImportError("no numpy here")\n' > "$stubs/numpy.py"
install
check "no numpy: fails" [ "$code" != 0 ]
check "no numpy: says why" has "has no numpy, which Cartographer needs"
check "no numpy: nothing downloaded" pip_not_run
check "no numpy: [probe] left on" probe_untouched

printf '' > "$stubs/numpy.py"
printf '[probe]\npin: PA1\n' > "$oc/config/printer.extra.cfg"
printf '[mcu]\n#[probe]\n' > "$oc/config/printer.other.cfg"
install
check "checks pass: reaches pip" [ -e "$T/pip-ran" ]
check "other [probe]: warned" has "warning: printer.extra.cfg has a [probe] section too"
check "commented [probe] and printer.probe.cfg: not warned" [ "$(printf '%s\n' "$out" | grep -c 'section too')" = 1 ]
check "pip failure: fails" [ "$code" != 0 ]
check "pip failure: [probe] left on" probe_untouched

echo "$passes passed, $fails failed"
[ "$fails" = 0 ]
