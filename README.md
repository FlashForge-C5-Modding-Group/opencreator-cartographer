# Cartographer bed mesh for OpenCreator

An OpenCreator plugin that makes bed meshes with a Cartographer V4 eddy probe, connected by USB, on the Creator 5. The stock probe pin stays the printer's probe: it homes Z, measures the tool offsets and checks for the build plate. The Cartographer only scans the bed, with no tool on the carriage.

It installs Cartographer's Klipper plugin ([cartographer3d-plugin](https://pypi.org/project/cartographer3d-plugin/) 1.11.0) for Kalico and adds its config.

## Requirements

- OpenCreator CFW with Klipper on the printer (SoC mode) and a 512 MB printer.
- The stock probe pin, fitted and working.
- Internet on the printer while installing and updating: the package is downloaded from PyPI.
- A Cartographer V4 on USB. It shows up as a `ttyACM` serial port.
- The coil 2.6 to 3 mm above the tip of the stock probe pin, and the pin the lowest point of the empty carriage.

## Install

```sh
oc-plugin install https://github.com/<owner>/opencreator-cartographer
```

or from a copy on the printer: `oc-plugin install /usr/data/opencreator-cartographer`. Klipper restarts afterwards.

Coming from version 0.1, which replaced the stock probe: run `oc-plugin remove cartographer` first. That turns the stock `[probe]` back on. Then install this version.

Installing:

- first checks that Kalico supports more than one probe and Klippy's Python has numpy, and stops without changing anything if not,
- downloads the package into the plugin's data folder (`/usr/data/opencreator/plugins/.data/cartographer/site`); Klippy's own Python is not changed,
- adds `config/cartographer.cfg` as `plugins/cartographer.cfg`. It sets `[mcu cartographer]`, `[cartographer]`, and `[bed_mesh] zero_reference_position: 117, 126` (where the stock pin touches the bed when Z homes), `mesh_min: 15, 10` and `mesh_max: 235, 240`. It makes `BED_MESH_CALIBRATE` scan, and turns Cartographer's touch commands off,
- starts the `serial-link` service, which keeps `/dev/cartographer` linked to the probe's port. The printer has no `/dev/serial/by-id`, and the port's number depends on what else is plugged in. The service checks every 2 seconds for a `ttyACM` port whose USB manufacturer is `Cartographer`, and removes the link while the probe is unplugged. It never replaces a file at `/dev/cartographer` that isn't a symlink. `oc-plugin logs cartographer serial-link` shows what it did.

`oc-plugin update cartographer` runs the install again when there's a new version of the plugin. To reinstall the package by hand, run `sh /usr/data/opencreator/plugins/cartographer/bin/install.sh` and restart Klipper. Klipper says the same if the package is missing.

## Probe offsets

`x_offset: -17.8` and `y_offset: -17` come from the CAD of the side mount: seen from T0's nozzle, the coil is 17.8 mm toward X home and 17 mm toward the front. They only decide where on the bed each reading belongs, so a millimetre or two shifts the mesh slightly. Check them on your printer:

1. Pick up T0, put a small mark on the bed (tape and a fine pen) under the nozzle, and note the position: X1, Y1.
2. Dock T0, then jog until the centre of Cartographer's coil is over the mark, and note the position: X2, Y2.
3. `x_offset` = X1 - X2 and `y_offset` = Y1 - Y2.

To change them, create `cartographer-override.cfg` next to `printer.cfg` with your values:

```ini
[cartographer]
x_offset: -17.2
y_offset: -16.7
```

The plugin's config reads that file last, so it can change any of its settings, and plugin updates leave it alone. Restart Klipper afterwards.

## Calibration

Once, and again after moving the Cartographer or the stock pin. Keep a hand on the power switch the first time.

1. Push the stock pin up by hand and check that `QUERY_PROBE` changes.
2. `G28`. Z homes with the stock pin.
3. With the bed clean and cold, `CARTOGRAPHER_SCAN_CALIBRATE`. It homes again, takes the height from the stock pin, and moves the pin down to 0.1 mm over the bed while it reads the coil. There is no paper test.
4. `SAVE_CONFIG`.

Then `BED_MESH_CALIBRATE`, or Level + Save, scans the bed.

## Meshing

- `BED_MESH_CALIBRATE`, print start and Level + Save all scan with the Cartographer.
- `BED_MESH_CALIBRATE PROBE=probe` meshes with the stock probe, to compare.
- Scans measure 20x20 points, about 30 seconds for the whole bed. Add `PROBE_COUNT=10,10` for a quicker one. Stock probe meshes keep `[bed_mesh] probe_count`.
- The mesh covers X15 to X235 and Y10 to Y240, with either probe. Closer to the edges the coil hangs partly off the plate and reads the bed as too low, and at the back the carriage would have to go past its Y limit. The mesh's edge height is used outside that area.

## Not supported

- Touch (`CARTOGRAPHER_TOUCH_*`, `CARTOGRAPHER_AXIS_TWIST_COMPENSATION`): the coil is too far above the nozzle and the pin, so these commands refuse to run.
- The printer has no scipy, so `CARTOGRAPHER_TEMPERATURE_CALIBRATE` (coil temperature compensation) and `faulty_region_*` options in `[bed_mesh]` stop with an error.

The accelerometer isn't configured: its pins differ between V4 versions, and the wrong one stops Klipper from starting. See Cartographer's [Klipper setup](https://docs.cartographer3d.com/cartographer-probe/installation-and-setup/software-configuration/klipper-setup/) if you want it.

## Uninstall

`oc-plugin remove cartographer` removes `/dev/cartographer` and deletes the downloaded package with the rest of the plugin's data (`--keep-data` keeps it). Meshes are made with the stock probe again. The scan model saved at the bottom of `printer.cfg` stays; delete the `#*# [cartographer ...]` sections if you don't reinstall.

## Tests

```sh
busybox sh tests/run.sh                         # serial-link, install and uninstall scripts
python3 tests/loader_test.py                    # klippy/cartographer.py
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```

`SH="busybox sh"` (or `SH=dash`) picks the shell that runs the scripts under test.
