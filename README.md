# Cartographer bed mesh for OpenCreator

Use a Cartographer V4 with OpenCreator on the Creator 5, for fast bed meshes.

> [!NOTE]
> - This is scan-only: it uses the stock probe for the tool offsets.
> - By default, the stock probe taps around the edges to fill the entire mesh, because the Cartographer can't read there. You can [disable this in the config](#settings) if you want.

1. [Mount the Cartographer](MOUNT.md)
2. [Install the plugin](INSTALL.md)

## Use

- Bed meshes will now use the Cartographer by default.
- Run `CARTOGRAPHER_SCAN_CALIBRATE` and `SAVE_CONFIG` again after moving the Cartographer or the stock probe, or updating the Cartographer's firmware.

## Settings

`plugins/cartographer.cfg` lists every setting and what it does. Updates replace that file, so put your changes in `cartographer-override.cfg` next to `printer.cfg`, then restart Klipper.

For example, to turn off the edge taps:

```ini
[cartographer_edges]
taps: False
```

The mesh still covers the entire bed, but its edges are estimated from the scan.

## Problems

- **Lost readings or USB errors after a scan:** a few are harmless. If it keeps happening, check that the probe's plug is fully in and the cable doesn't pull on it.
- **A mesh stops with an error about a tap:** check that the build plate is on straight.
- **Klipper can't find the probe:** `oc-plugin logs cartographer serial-link` shows when it was connected.

## Not supported

- **Touch:** the coil sits too high to touch the bed. You don't need it, because the stock probe homes Z.
- **Coil temperature calibration:** it needs scipy, which the printer doesn't have. Meshes on a 60°C bed matched the stock probe's without it.
- **Accelerometer:** its pins differ between V4 versions. You don't need it, because the printer has its own.

## Update, disable or uninstall

```sh
oc-plugin update cartographer
oc-plugin disable cartographer    # turn it back on with enable
oc-plugin remove cartographer
```

Update with the command above, not the button in Fluidd or Mainsail: the button doesn't update Cartographer's Python package. If the package is out of date, Klipper shows a warning that says how to update it.

## Tests

```sh
busybox sh tests/run.sh                         # serial-link, install and uninstall scripts
python3 tests/loader_test.py                    # klippy/cartographer.py
python3 tests/edges_test.py                     # klippy/cartographer_edges.py, needs numpy
PYTHON=python3.13 sh tests/pip-install.sh       # the install script, downloading from PyPI
```

## License

[GPL-3.0](LICENSE), for the plugin. The mount has its own license, on its model page.
