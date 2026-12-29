# Cartographer bed mesh for OpenCreator

An OpenCreator plugin that makes bed meshes with a Cartographer V4 eddy probe, connected by USB, on the Creator 5. The stock probe pin stays the printer's probe: it homes Z, measures the tool offsets and checks for the build plate. The Cartographer scans the bed with no tool on the carriage, and the stock pin taps a few points around the outside, where the Cartographer can't read. Together they mesh the same area as the stock probe, X0 to X250 and Y0 to Y250, in about 45 seconds.

Status: work in progress, tested on one printer with a side mount and Lite firmware. Homing, scan calibration and bed meshes work there. With a cold, level bed, the mesh and an 11x11 stock probe mesh differed by 0.009 mm RMS inside the bed (0.028 mm at most) and 0.017 mm RMS between the taps along its edges (0.036 mm at most). Two meshes in a row were within 0.015 mm of each other in the scanned area and 0.03 mm outside it. These figures leave out a constant height difference of a few thousandths of a millimetre. It hasn't been compared with a hot bed yet.

It installs Cartographer's Klipper plugin ([cartographer3d-plugin](https://pypi.org/project/cartographer3d-plugin/) 1.11.0) for Kalico and adds its config.

## Requirements

- OpenCreator CFW with Klipper on the printer (SoC mode).
- Tested on a 512 MB printer only. A 256 MB one should work with Lite firmware, but nobody has tried it: a 20x20 scan took about 14 MB on top of what was already in use. Check with `free -m` over SSH before and during a scan; at least 40 MB should stay available.
- The stock probe pin, fitted and working.
- Internet on the printer while installing and updating: the package is downloaded from PyPI.
- A Cartographer V4 on USB. It shows up as a `ttyACM` serial port. Lite firmware is recommended, because Full takes nearly all of a processor core during a scan: [FIRMWARE.md](FIRMWARE.md) shows how to switch to it.
- A mount that leaves the stock pin as the lowest point of the empty carriage and lets X home. Check the clearance under the Cartographer's header pins too: if they touch the bed, the stock probe's readings jump around by tenths of a millimetre.

## Install

The repository is private, so the printer can't download it without a GitHub login. Copy its files to the printer and install from there:

```sh
oc-plugin install /usr/data/opencreator-cartographer
```

With access to the repository, this does the same:

```sh
oc-plugin install https://github.com/wondercrash/opencreator-cartographer
```

Klipper restarts afterwards.

Coming from version 0.1, which replaced the stock probe: don't use `oc-plugin update`, which would leave the stock probe turned off. Run `oc-plugin remove cartographer` first. That turns the stock `[probe]` back on. Then install this version.

Installing:

- first checks that Kalico supports more than one probe and Klippy's Python has numpy, and stops without changing anything if not,
- downloads the package into the plugin's data folder (`/usr/data/opencreator/plugins/.data/cartographer/site`); Klippy's own Python is not changed,
- adds `config/cartographer.cfg` as `plugins/cartographer.cfg`. It sets `[mcu cartographer]`, `[cartographer]`, and `[bed_mesh] zero_reference_position: 117, 126` (where the stock pin touches the bed when Z homes), `mesh_min: 18, 18` and `mesh_max: 235, 240`. It makes `BED_MESH_CALIBRATE` scan and then extend the mesh to the bed's edges, and turns Cartographer's touch commands off,
- starts the `serial-link` service, which keeps `/dev/cartographer` linked to the probe's port. The printer has no `/dev/serial/by-id`, and the port's number depends on what else is plugged in. The service checks every 2 seconds for a `ttyACM` port whose USB manufacturer is `Cartographer`, and removes the link while the probe is unplugged. It never replaces a file at `/dev/cartographer` that isn't a symlink. `oc-plugin logs cartographer serial-link` shows what it did.

`oc-plugin update cartographer` runs the install again when there's a new version of the plugin. After changing the plugin's Python files by hand, restart the Klipper service from the web UI's power menu: `RESTART` and `SAVE_CONFIG` keep the code that is already loaded. To reinstall the package by hand, run `sh /usr/data/opencreator/plugins/cartographer/bin/install.sh` and restart Klipper. Klipper says the same if the package is missing.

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

The plugin's config reads that file last, so it can change any of its settings, and plugin updates leave it alone. `plugins/cartographer.cfg` lists the settings with their defaults and what they do; don't change them there, because an update replaces that file. Restart Klipper afterwards.

## Calibration

Once, and again after moving the Cartographer or the stock pin, or changing the Cartographer's firmware. Keep a hand on the power switch the first time.

1. Push the stock pin up by hand and check that `QUERY_PROBE` changes. A light push can go back to `open` while you hold it; that's normal.
2. `G28`. Z homes with the stock pin.
3. `PROBE_ACCURACY`. The range should be well under 0.02 mm. If it isn't, look for something other than the pin touching the bed before going on.
4. With the bed clean and cold, `CARTOGRAPHER_SCAN_CALIBRATE`. It homes again, takes the height from the stock pin, lowers the pin to 0.1 mm over the bed and calibrates from there. Cartographer's own guide has you lower the nozzle by hand and run `ACCEPT`. Don't do that here: the plugin's macro does both. It's finished when the console says the scan model has been saved.
5. `SAVE_CONFIG`.

Then `BED_MESH_CALIBRATE`, or Level + Save, meshes the bed.

Scans run with the stock pin 2 mm over the bed. Before the first one, check that nothing touches at that height: with an empty carriage, `G28`, `BED_MESH_CLEAR`, then `G90` and `G1 Z5 F600`. Move over the bed's highest corner, go down with `G1 Z2 F120`, and look under the pin and the Cartographer's header pins. Go back up with `G1 Z5 F600` before moving sideways. If it's tight, level the bed or set a higher `mesh_height`.

## Meshing

- `BED_MESH_CALIBRATE`, print start and Level + Save all scan with the Cartographer.
- `BED_MESH_CALIBRATE PROBE=probe` meshes with the stock probe, to compare.
- Scans measure 20x20 points. The whole bed takes about 20 seconds, and the taps after it about 25 more. `PROBE_COUNT=10,10` scans fewer points. More aren't needed: on the test printer, 30x30 took 7 seconds longer and was no closer to a stock probe mesh. Stock probe meshes keep `[bed_mesh] probe_count`.
- The scan height is `mesh_height` in `[cartographer scan]`, or `HEIGHT=3` for one mesh. From higher up the coil reads less correctly near the edges, so move the limits below inwards too.
- The scan covers X18 to X235 and Y18 to Y240. Closer to the left, right and front edges the coil hangs partly off the plate and reads the bed as too low: on the test printer by about 0.01 mm at 12 to 14 mm from the edge, and 0.03 mm at 10 mm. The limits leave a few millimetres to spare for printers where the coil or the plate sits a little differently, so they shouldn't need tuning with the same mount. A mount that holds the coil higher needs them further in. Stock probe meshes use the same limits.
- Don't scan past Y241. The carriage is 15 mm behind the coil, and on the test printer it touches the idler by about Y258, before Klipper's Y260 limit stops it.
- After the scan the mesh is extended to X0 to X250 and Y0 to Y250, like a stock probe mesh. The slope of the scan's last three points continues past its edges, and the stock pin corrects it with 9 taps: the 4 corners, the middle of each side, and one at the mesh's zero. A corner's correction fades quickly along the sides, because beds curl up most right at the corners. The taps start where the scan ended and go once around the bed. The one at the zero comes last: the others are measured from it, so a Z that drifted since homing doesn't raise or lower the edges. Each point is tapped as often as `[probe] samples` says, twice in OpenCreator. Adaptive meshes are only extended where the print reaches past the scan, with as many taps as that needs.
- Print start meshes just the print: its objects and prime tower, plus `[bed_mesh] adaptive_margin`. It needs `Exclude objects` on in the slicer, and scans the full bed without it. Object brims aren't counted, as with the stock probe: raise `adaptive_margin` for wide ones.
- The taps are set in `[cartographer_edges]`, in `cartographer-override.cfg`. `taps: False` only continues the slope. `tap_spacing: 50` makes 21 taps instead of 9, for a bed that bends a lot along its edges. If a tap is more than `max_tap_error` (0.4 mm) from where the slope leads, the command stops with an error and the mesh ends where the scan does: check that the plate is on straight.
- With `MESH_MIN` or `MESH_MAX`, just that area is scanned and nothing is extended.
- If readings were lost during a scan, or the printer logged USB errors, a message after the scan says how many. It doesn't stop anything, and a few lost readings hardly change the mesh. If it keeps coming back, check that the probe's USB plug is fully in and the cable can't pull on it. The USB errors can also come from another USB device, such as the camera.
- To compare, mesh the whole bed with the stock probe: `BED_MESH_CALIBRATE PROBE=probe PROFILE=stock_full MESH_MIN=0,0 MESH_MAX=250,250 PROBE_COUNT=11,11`.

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
python3 tests/edges_test.py                     # klippy/cartographer_edges.py, needs numpy
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```

`SH="busybox sh"` (or `SH=dash`) picks the shell that runs the scripts under test.
