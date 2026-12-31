# Switch to Lite firmware

Lite sends fewer readings to the printer than Full, so scans use less of its processor. Otherwise they work the same.

**Don't turn the printer off or unplug the probe before step 6.** Start with the printer idle and the heaters off.

1. Download `CartographerV4_<version>_USB_lite_8kib_offset.bin` from the newest version's folder in [Cartographer's V4 firmware](https://github.com/Cartographer3D/cartographer_firmware/tree/main/firmware/v4/firmware).
2. On your computer, copy it to the printer:

   ```sh
   scp CartographerV4_<version>_USB_lite_8kib_offset.bin opencreator@<ip>:/tmp/cartographer.bin
   ```

3. Connect over SSH and stop Klipper:

   ```sh
   kill -STOP $(pgrep -f 'scripts/+10-klipper.sh')
   kill $(pgrep -f klippy/klippy.py)
   ```

4. Put the probe in its bootloader:

   ```sh
   cd /usr/data/opencreator/klipper/klipper/scripts
   /usr/data/opencreator/klipper/klippy-env/bin/python -c "import flash_usb; flash_usb.enter_bootloader('/dev/cartographer')"
   sleep 3
   for t in /sys/class/tty/ttyACM*; do echo "/dev/${t##*/}" $(cat $t/device/../manufacturer $t/device/../product); done
   ```

   One line must say `katapult stm32g431xx`. **If none does, stop here** and turn the printer off and on.
5. Flash it. `<port>` is the first part of that line, for example `/dev/ttyACM0`:

   ```sh
   /usr/data/opencreator/klipper/klippy-env/bin/python /usr/data/opencreator/klipper/klipper/lib/canboot/flash_can.py -b 230400 -d <port> -f /tmp/cartographer.bin
   ```

   It must end with `CAN Flash Success`. If it doesn't, run it again.
6. Turn the printer off and on.
7. With the build plate on, recalibrate with `CARTOGRAPHER_SCAN_CALIBRATE`, then run `SAVE_CONFIG`. It's automatic, even though it says it's manual: don't move Z or press Accept.

To go back to Full, do the same with the `USB_full` file.

If the probe isn't found afterwards, follow Cartographer's [Recovery via DFU](https://docs.cartographer3d.com/cartographer-probe/firmware/re-flashing/).
