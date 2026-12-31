# Install

You need a Cartographer V4 (USB, Standard connector) and OpenCreator with Klipper running on the printer itself.

1. [Mount the Cartographer](MOUNT.md) and plug it into the printer.
2. Connect the printer to the internet, then run over SSH:

   ```sh
   oc-plugin install https://github.com/wondercrash/opencreator-cartographer
   ```

3. Recommended: [switch to Lite firmware](FIRMWARE.md), which needs much less of the printer's processor.
4. With the build plate on, run in the web UI's console:

   ```
   CARTOGRAPHER_SCAN_CALIBRATE
   ```

   It's automatic, even though it says it's manual: don't move Z or press Accept. Keep an eye on the clearance between the bed and Cartographer (especially its solder pins) during your first tests.
5. When it says the scan model has been saved, run `SAVE_CONFIG`.
