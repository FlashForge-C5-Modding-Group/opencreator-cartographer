# Cartographer bed mesh for OpenCreator

Use a Cartographer V4 with OpenCreator on the Creator 5. It scans the bed for meshes, and the stock probe taps the edges, where the Cartographer can't read. The stock probe still homes Z and measures the tool offsets.

1. [Mount the Cartographer](MOUNT.md)
2. [Install the plugin](INSTALL.md)

## Use

- Bed meshes will now use the Cartographer by default.
- Run `CARTOGRAPHER_SCAN_CALIBRATE` and `SAVE_CONFIG` again after moving the Cartographer or the stock probe, or changing the Cartographer's firmware.

## Settings

`plugins/cartographer.cfg` lists every setting and what it does. Updates replace that file, so put your changes in `cartographer-override.cfg` next to `printer.cfg`, then restart Klipper.

## Problems

- **Lost readings or USB errors after a scan:** a few are harmless. If it keeps happening, check that the probe's plug is fully in and the cable doesn't pull on it.
- **A mesh stops with an error about a tap:** check that the build plate is on straight.
- **Klipper can't find the probe:** `oc-plugin logs cartographer serial-link` shows when it was connected.

Cartographer's touch commands, coil temperature calibration and accelerometer aren't supported.

## Update, disable or uninstall

```sh
oc-plugin update cartographer
oc-plugin disable cartographer    # turn it back on with enable
oc-plugin remove cartographer
```

## Tests

```sh
busybox sh tests/run.sh                         # serial-link, install and uninstall scripts
python3 tests/loader_test.py                    # klippy/cartographer.py
python3 tests/edges_test.py                     # klippy/cartographer_edges.py, needs numpy
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```
