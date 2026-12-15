# Cartographer probe for OpenCreator

An OpenCreator plugin that makes a Cartographer V4 eddy probe, connected by USB, the Creator 5's Z probe in place of the stock carriage probe pin. Z homes with Cartographer's scan mode, Z=0 comes from a touch calibration with T0, and the other tools' Z offsets are measured from T0 on the levelboard.

It installs Cartographer's Klipper plugin ([cartographer3d-plugin](https://pypi.org/project/cartographer3d-plugin/) 1.11.0) for Kalico and adds its config.

## Requirements

- OpenCreator CFW with Klipper on the printer (SoC mode) and a 512 MB printer.
- A Kalico whose `[creator5_toolchanger]` has the `z_reference` option.
- Internet on the printer while installing and updating: the package is downloaded from PyPI.
- A Cartographer V4 on USB. It shows up as a `ttyACM` serial port.
- The coil 2.6 to 3 mm above T0's nozzle tip (Cartographer's touch needs that).

## Install

```sh
oc-plugin install https://github.com/<owner>/opencreator-cartographer
```

or from a copy on the printer: `oc-plugin install /usr/data/opencreator-cartographer`. Klipper restarts afterwards.

Installing:

- first checks that Kalico has the `z_reference` option and Klippy's Python has numpy, and stops without changing anything if not,
- downloads the package into the plugin's data folder (`/usr/data/opencreator/plugins/.data/cartographer/site`); Klippy's own Python is not changed,
- **turns the stock probe off** by commenting out the `[probe]` section in `printer.probe.cfg`. Each line gets `#cartographer# ` in front, so you can see what was changed. Kalico won't start with both probes,
- adds `config/cartographer.cfg` as `plugins/cartographer.cfg`. It sets `[mcu cartographer]`, `[cartographer]`, `[stepper_z] homing_retract_dist: 0`, `[bed_mesh] zero_reference_position: 130, 130` (the bed centre, where `G28 Z` homes; Cartographer requires one) and `mesh_max: 244.5, 250`, and `[creator5_toolchanger] z_reference: t0`. It also makes Cartographer's touch and scan calibration commands refuse to run unless T0 is on the carriage,
- starts the `serial-link` service, which keeps `/dev/cartographer` linked to the probe's port. The printer has no `/dev/serial/by-id`, and the port's number depends on what else is plugged in. The service checks every 2 seconds for a `ttyACM` port whose USB manufacturer is `Cartographer`, and removes the link while the probe is unplugged. It never replaces a file at `/dev/cartographer` that isn't a symlink. `oc-plugin logs cartographer serial-link` shows what it did.

If you calibrated the stock probe with `SAVE_CONFIG`, `printer.cfg` has a `#*# [probe]` section at the bottom. Delete those `#*#` lines: they would bring `[probe]` back. The install warns about that, and about a `[probe]` section in any other config file next to `printer.cfg`.

`oc-plugin update cartographer` runs the install again when there's a new version of the plugin. To reinstall the package by hand, run `sh /usr/data/opencreator/plugins/cartographer/bin/install.sh` and restart Klipper. Klipper says the same if the package is missing.

## Probe offsets

`x_offset: -16.9` and `y_offset: 0` come from the CAD of the mount: the coil is 16.9 mm left of T0's nozzle. Check them on your printer before meshing:

1. Pick up T0, put a small mark on the bed (tape and a fine pen) under the nozzle, and note the position: X1, Y1.
2. Jog until the centre of Cartographer's board is over the mark, and note the position: X2, Y2.
3. `x_offset` = X1 - X2 and `y_offset` = Y1 - Y2.

To change them, create `cartographer-override.cfg` next to `printer.cfg` with your values:

```ini
[cartographer]
x_offset: -17.2
y_offset: 0.3
```

The plugin's config reads that file last, so it can change any of its settings, and plugin updates leave it alone. Restart Klipper afterwards.

## Calibration

The touch commands press T0's nozzle onto the bed. Before you start, clean T0's nozzle (no filament on the tip). Touch at 120 C: OpenCreator's per-tool Z temperature correction measures from 120 C, and Cartographer won't touch above 150 C. The first time, keep a hand on the power switch.

Don't start with `G28`: it docks the tool before homing Z, and touch calibration needs T0 on the carriage. The plugin refuses the touch and scan calibration commands without T0.

First-time setup, in this order:

1. `G28 X Y`
2. `AFC_SELECT_TOOL TOOL=extruder` picks up T0.
3. `SET_HEATER_TEMPERATURE HEATER=extruder TARGET=120`, then `TEMPERATURE_WAIT SENSOR=extruder MINIMUM=119 MAXIMUM=121`.
4. `CARTOGRAPHER_TOUCH_CALIBRATE` finds the touch threshold. Watch that the nozzle reaches the bed.
5. `CARTOGRAPHER_TOUCH_HOME` homes Z by touching at the bed centre. This sets Z=0 for T0.
6. `CARTOGRAPHER_SCAN_CALIBRATE METHOD=touch` makes the scan model from that touch, with no paper test.
7. `SAVE_CONFIG` saves both models and restarts Klipper. The heater goes off.
8. `G28` docks T0 and homes everything, Z by scan.
9. Back up the tool offsets made with the stock pin, once, before the first calibration with this plugin: `[ -e /usr/data/extruder.json.stock-pin ] || cp /usr/data/firmwareRes/config/extruder.json /usr/data/extruder.json.stock-pin`
10. `C5_LIST_BABYSTEP`. Saved per-tool babysteps carry over, and T0's becomes its whole Z offset. If T0's is noticeably negative, clear it with `C5_CLEAR_BABYSTEP` first.
11. Remove the build plate, then `C5_CALIBRATE_ALL_OFFSETS BUILDPLATE_REMOVED=1`. With `z_reference: t0` each tool's Z offset is measured from T0's height on the levelboard.
12. Put the build plate back, then `BED_MESH_CALIBRATE`.

After any later touch or scan recalibration, Z=0 can move: run `C5_CALIBRATE_ALL_OFFSETS` again, not a single tool, so every tool is measured in the same frame.

## Going back to the stock pin

1. Refit the stock probe pin.
2. `oc-plugin remove cartographer`. Don't use `oc-plugin disable`: it leaves `[probe]` commented out while dropping Cartographer, so Klipper has no probe and won't start.
3. Tool offsets calibrated with this plugin are measured from T0, and are wrong for the stock pin. Put back the backup from step 9 above, `cp /usr/data/extruder.json.stock-pin /usr/data/firmwareRes/config/extruder.json`, or calibrate the offsets again with the pin.

## Not supported

The printer has no scipy, so these Cartographer features don't work:

- `CARTOGRAPHER_TEMPERATURE_CALIBRATE` (coil temperature compensation) stops with an error.
- `faulty_region_*` options in `[bed_mesh]`: meshing stops with an error when they're set.

The accelerometer isn't configured: its pins differ between V4 versions, and the wrong one stops Klipper from starting. See Cartographer's [Klipper setup](https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/) if you want it.

## Uninstall

`oc-plugin remove cartographer` comments `[probe]` back in (it removes exactly the `#cartographer# ` prefixes), removes `/dev/cartographer`, and deletes the downloaded package with the rest of the plugin's data (`--keep-data` keeps it). The scan and touch models saved at the bottom of `printer.cfg` stay; delete the `#*# [cartographer ...]` sections if you don't reinstall. See [Going back to the stock pin](#going-back-to-the-stock-pin) for the tool offsets.

## Tests

```sh
busybox sh tests/run.sh                         # serial-link, probe-cfg and uninstall scripts
python3 tests/loader_test.py                    # klippy/cartographer.py
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```

`SH="busybox sh"` (or `SH=dash`) picks the shell that runs the scripts under test.
