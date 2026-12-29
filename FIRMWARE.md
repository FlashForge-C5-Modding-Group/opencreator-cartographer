# Switching the Cartographer V4 to Lite firmware

Lite sends fewer readings to the printer than Full and otherwise works the same. Cartographer [recommends it](https://docs.cartographer3d.com/cartographer-probe/firmware/#full-vs-lite-firmware) for printers with a small processor. On a Creator 5, Klipper used about 93% of one processor core during a scan with Full and about 52% with Lite. Scans of the same bed with both differed by 0.002 mm on average, 0.011 mm at most.

To see which one you have, look for `Loaded MCU 'cartographer'` in Klipper's log. The version of Lite ends in `Lite`, except for 6.3.0, which doesn't say.

Cartographer's own update script needs programs the printer doesn't have, so this uses the flashing tool that comes with Kalico. It was done this way on one printer, from Full to Lite 6.2.0, over USB. The same steps update Lite to a newer version.

These steps are only for a **V4 on USB** that works now. The probe stays on its mount.

## Before you start

- The printer is idle and nothing is heating. Don't switch it off or unplug the probe until you're done.
- Save meshes you want to keep with `SAVE_CONFIG`: Klipper is stopped along the way.
- The scan calibration is lost, because Cartographer drops one made with other firmware. To be able to go back without calibrating again, copy the `#*# [cartographer scan_model default]` block at the end of `printer.cfg` to a text file.

## 1. Get the firmware onto the printer

On your computer, open [Cartographer's V4 firmware](https://github.com/Cartographer3D/cartographer_firmware/tree/main/firmware/v4/firmware) and the folder of their [latest release](https://github.com/Cartographer3D/cartographer_firmware/releases/latest). Download `CartographerV4_<version>_USB_lite_8kib_offset.bin`. The name has to say `V4`, `USB`, `lite` and `8kib_offset`. The `Katapult_plus_...` files are for recovery only.

Copy it to the printer as `cartographer.bin`. In a terminal in the folder you downloaded it to, with the file's real name and your printer's address:

```sh
scp CartographerV4_<version>_USB_lite_8kib_offset.bin root@192.168.1.50:/usr/data/cartographer.bin
```

The printer's own `curl` can't download from GitHub.

## 2. Stop Klipper

Connect over SSH as `root`. Use the same session for all the steps, and run the blocks one at a time.

```sh
K=/usr/data/opencreator/klipper/klipper
PY=/usr/data/opencreator/klipper/klippy-env/bin/python
FW=/usr/data/cartographer.bin
sha256sum $FW
```

Compare the checksum with the one of the file on your computer: `sha256sum` and the file's name on Linux, `shasum -a 256` on a Mac, `Get-FileHash` in Windows PowerShell. If they differ, copy the file again.

OpenCreator starts Klipper again a few seconds after it stops, so pause that first:

```sh
LOOP=$(pgrep -f 'scripts/+10-klipper.sh')
kill -STOP $LOOP
kill $(pgrep -f klippy/klippy.py)
```

The web UI now says that Klipper is disconnected.

## 3. Put the probe in its bootloader

```sh
cd $K/scripts
$PY -c "import flash_usb; flash_usb.enter_bootloader('/dev/cartographer')"
sleep 3
for t in /sys/class/tty/ttyACM*; do echo "/dev/${t##*/}" $(cat $t/device/../manufacturer $t/device/../product); done
```

One line has to say `katapult stm32g431xx`, for example `/dev/ttyACM0 katapult stm32g431xx`. Use that port in the next step.

**If no line says that, don't flash.** Go to step 5, which starts Klipper again. Nothing has been changed.

## 4. Flash

```sh
$PY $K/lib/canboot/flash_can.py -b 230400 -d /dev/ttyACM0 -f $FW
```

`-b 230400` is needed: the tool's default rate doesn't work on this printer.

It has to show `Application Start: 0x8002000`, and end with `Verification Complete` and `CAN Flash Success` (it says CAN over USB too). If it stops with an error, run the same command again. The bootloader isn't overwritten, so the probe normally stays in it.

## 5. Start Klipper again

```sh
kill -CONT $LOOP
```

Klipper is back after about half a minute, with the warning `Removing incompatible scan model 'default'`. That's expected.

If the camera picture is gone, reboot the printer before going on. The camera shares a USB hub with the probe, and on the test printer it stopped when the probe reconnected. Restarting only the camera didn't bring it back; switching the printer off and on did.

## 6. Calibrate

With the build plate on, clean and cold, run this in the web UI's console and stay near the power switch:

```
CARTOGRAPHER_SCAN_CALIBRATE
```

It homes and does the rest by itself. Once it says the scan model has been saved, run `SAVE_CONFIG`. Then make a new mesh with `G28` and `BED_MESH_CALIBRATE`. The firmware file can be deleted: `rm /usr/data/cartographer.bin`.

## Going back to Full

Do the same with the `USB_full` file from the same folder. Then calibrate again. If you went back to exactly the version you had before, you can instead put the block you copied from `printer.cfg` back in the same place and restart Klipper.

## If the probe doesn't come back

Turn the printer off and on once. If the probe still isn't found, follow Cartographer's [Recovery via DFU](https://docs.cartographer3d.com/cartographer-probe/firmware/re-flashing/). For that the probe has to be plugged into a computer, and it uses a `Katapult_plus_CartographerV4_..._USB_lite.bin` file.
