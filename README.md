# Cartographer bed mesh for OpenCreator

An OpenCreator plugin that makes bed meshes with a Cartographer V4 eddy probe, connected by USB, on the Creator 5. The stock probe pin stays the printer's probe: it homes Z, measures the tool offsets and checks for the build plate. The Cartographer only scans the bed, with no tool on the carriage.

Status: work in progress, tested on one printer with a side mount. Homing, scan calibration and bed meshes work there. With a cold bed, a 10x10 scan and a stock probe mesh of the same points differed by 0.014 mm RMS, 0.053 mm at most.

It installs Cartographer's Klipper plugin ([cartographer3d-plugin](https://pypi.org/project/cartographer3d-plugin/) 1.11.0) for Kalico and adds its config.

## Requirements

- OpenCreator CFW with Klipper on the printer (SoC mode) and a 512 MB printer.
- The stock probe pin, fitted and working.
- Internet on the printer while installing and updating: the package is downloaded from PyPI.
- A Cartographer V4 on USB. It shows up as a `ttyACM` serial port.
- A mount that leaves the stock pin as the lowest point of the empty carriage and lets X home. Check the clearance under the Cartographer's header pins too: if they touch the bed, the stock probe's readings jump around by tenths of a millimetre.

## Install

This version is on the `feat/scan-only-mesh` branch. `main` still has version 0.1, which turns the stock probe off.

The repository is private, so the printer can't download it without a GitHub login. Copy this branch's files to the printer and install from there:

```sh
oc-plugin install /usr/data/opencreator-cartographer
```

With access to the repository, this does the same:

```sh
oc-plugin install https://github.com/wondercrash/opencreator-cartographer --ref feat/scan-only-mesh
```

Klipper restarts afterwards.

Coming from version 0.1, which replaced the stock probe: run `oc-plugin remove cartographer` first. That turns the stock `[probe]` back on. Then install this version.

Installing:

- first checks that Kalico supports more than one probe and Klippy's Python has numpy, and stops without changing anything if not,
- downloads the package into the plugin's data folder (`/usr/data/opencreator/plugins/.data/cartographer/site`); Klippy's own Python is not changed,
- adds `config/cartographer.cfg` as `plugins/cartographer.cfg`. It sets `[mcu cartographer]`, `[cartographer]`, and `[bed_mesh] zero_reference_position: 117, 126` (where the stock pin touches the bed when Z homes), `mesh_min: 14, 12` and `mesh_max: 240, 241`. It makes `BED_MESH_CALIBRATE` scan, and turns Cartographer's touch commands off,
- starts the `serial-link` service, which keeps `/dev/cartographer` linked to the probe's port. The printer has no `/dev/serial/by-id`, and the port's number depends on what else is plugged in. The service checks every 2 seconds for a `ttyACM` port whose USB manufacturer is `Cartographer`, and removes the link while the probe is unplugged. It never replaces a file at `/dev/cartographer` that isn't a symlink. `oc-plugin logs cartographer serial-link` shows what it did.

`oc-plugin update cartographer` runs the install again when there's a new version of the plugin. To reinstall the package by hand, run `sh /usr/data/opencreator/plugins/cartographer/bin/install.sh` and restart Klipper. Klipper says the same if the package is missing.

## Probe offsets

`x_offset: -16.5` and `y_offset: -15` were measured on one printer with the side mount: seen from T0's nozzle, the coil is 16.5 mm toward X home and 15 mm toward the front. They only decide where on the bed each reading belongs, so a millimetre or two shifts the mesh slightly. A different mount needs its own values. To measure them, with the bed cold:

1. `G28`, then `T0`. Move the nozzle to the middle of the bed, stick a piece of tape under it and make a small dot right below the tip.
2. Run `GET_POSITION` and note X and Y from the `toolhead:` line: X1, Y1.
3. Raise the nozzle (`G1 Z20 F600`), then `G28` to dock T0.
4. Bring the empty carriage down to about Z3 and jog until the centre of the coil is over the dot. Look from the front and from the side.
5. Run `GET_POSITION` again: X2, Y2.
6. `x_offset` = X1 - X2 and `y_offset` = Y1 - Y2. Take the tape off.

To change them, create `cartographer-override.cfg` next to `printer.cfg` with your values:

```ini
[cartographer]
x_offset: -16.2
y_offset: -14.7
```

The plugin's config reads that file last, so it can change any of its settings, and plugin updates leave it alone. Restart Klipper afterwards.

## Calibration

Once, and again after moving the Cartographer or the stock pin. Keep a hand on the power switch the first time.

1. Push the stock pin up by hand and check that `QUERY_PROBE` changes. A light push can go back to `open` while you hold it; that's normal.
2. `G28`. Z homes with the stock pin.
3. `PROBE_ACCURACY`. The range should be well under 0.02 mm. If it isn't, look for something other than the pin touching the bed before going on.
4. With the bed clean and cold, `CARTOGRAPHER_SCAN_CALIBRATE`. It homes again, takes the height from the stock pin, lowers the pin to 0.1 mm over the bed and calibrates from there. Cartographer's own guide has you lower the nozzle by hand and run `ACCEPT`. Don't do that here: the plugin's macro does both. It's finished when the console says the scan model has been saved.
5. `SAVE_CONFIG`.

Then `BED_MESH_CALIBRATE`, or Level + Save, scans the bed.

## Meshing

- `BED_MESH_CALIBRATE`, print start and Level + Save all scan with the Cartographer.
- `BED_MESH_CALIBRATE PROBE=probe` meshes with the stock probe, to compare.
- Scans measure 20x20 points, about 30 seconds for the whole bed. Add `PROBE_COUNT=10,10` for a quicker one. Stock probe meshes keep `[bed_mesh] probe_count`.
- The mesh covers X14 to X240 and Y12 to Y241, with either probe. Closer to the left, right and front edges the coil hangs partly off the plate and reads the bed as too low. The limits are where that error reaches about 0.005 mm, measured on one printer in 1 mm steps.
- Don't scan past Y241. The carriage is 15 mm behind the coil, and on the test printer it touches the idler by about Y258, before Klipper's Y260 limit stops it.
- Outside that area Klipper repeats the height at the mesh's edge. On a bed that slopes there it can be well off: 0.17 mm in the back left corner of the test printer.
- To see the outer strip, mesh the whole bed with the stock probe: `BED_MESH_CALIBRATE PROBE=probe PROFILE=stock_full MESH_MIN=0,0 MESH_MAX=250,250 PROBE_COUNT=11,11`.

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
