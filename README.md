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

- downloads the package into the plugin's data folder (`/usr/data/opencreator/plugins/.data/cartographer/site`); Klippy's own Python is not changed,
- **turns the stock probe off** by commenting out the `[probe]` section in `printer.probe.cfg`. Each line gets `#cartographer# ` in front, so you can see what was changed. Kalico won't start with both probes,
- adds `config/cartographer.cfg` as `plugins/cartographer.cfg`. It sets `[mcu cartographer]`, `[cartographer]`, `[stepper_z] homing_retract_dist: 0`, `[bed_mesh] zero_reference_position: 130, 130` (the bed centre, where `G28 Z` homes; Cartographer requires one) and `[creator5_toolchanger] z_reference: t0`,
- starts the `serial-link` service, which keeps `/dev/cartographer` linked to the probe's port. The printer has no `/dev/serial/by-id`, and the port's number depends on what else is plugged in. The service checks every 2 seconds for a `ttyACM` port whose USB manufacturer is `Cartographer`, and removes the link while the probe is unplugged. It never replaces a file at `/dev/cartographer` that isn't a symlink. `oc-plugin logs cartographer serial-link` shows what it did.

If you calibrated the stock probe with `SAVE_CONFIG`, `printer.cfg` has a `#*# [probe]` section at the bottom. Delete those `#*#` lines: they would bring `[probe]` back. The install says so if it finds one.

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

In this order, with T0 picked up (`AFC_SELECT_TOOL TOOL=extruder`), its nozzle clean and below 150 C:

1. Scan calibration: `G28 X Y`, `CARTOGRAPHER_SCAN_CALIBRATE`, lower the nozzle to paper height with `TESTZ Z=-0.01`, `ACCEPT`, `SAVE_CONFIG`.
2. Touch calibration: `G28`, `CARTOGRAPHER_TOUCH_CALIBRATE`, `SAVE_CONFIG`. Keep a hand on the power switch the first time. This sets Z=0 for T0.
3. Tool offsets: `C5_CALIBRATE_ALL_OFFSETS`, as usual. With `z_reference: t0` each tool's Z offset is measured from T0's height on the levelboard.
4. Bed mesh: `BED_MESH_CALIBRATE`.

Set the mesh area (`mesh_min`, `mesh_max` in `[bed_mesh]`) once the offsets are checked: OpenCreator's 0,0 to 250,250 is where the probe goes, not the nozzle.

## Not supported

The printer has no scipy, so these Cartographer features don't work:

- `CARTOGRAPHER_TEMPERATURE_CALIBRATE` (coil temperature compensation) stops with an error.
- `faulty_region_*` options in `[bed_mesh]`: meshing stops with an error when they're set.

The accelerometer isn't configured: its pins differ between V4 versions, and the wrong one stops Klipper from starting. See Cartographer's [Klipper setup](https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/) if you want it.

## Uninstall

`oc-plugin remove cartographer` comments `[probe]` back in (it removes exactly the `#cartographer# ` prefixes), removes `/dev/cartographer`, and deletes the downloaded package with the rest of the plugin's data (`--keep-data` keeps it). The scan and touch models saved at the bottom of `printer.cfg` stay; delete the `#*# [cartographer ...]` sections if you don't reinstall. The stock probe pin needs to be refitted for the stock probe to work again.

## Tests

```sh
busybox sh tests/run.sh                         # serial-link, probe-cfg and uninstall scripts
python3 tests/loader_test.py                    # klippy/cartographer.py
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```

`SH="busybox sh"` (or `SH=dash`) picks the shell that runs the scripts under test.
