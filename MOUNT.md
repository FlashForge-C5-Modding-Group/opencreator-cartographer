# Mount

Keep the stock probe: it still homes Z. Start with the printer off and no tool on the carriage.

1. Tie the cable to the mount near the plug, with a little slack. A loose plug loses readings.
2. Check that everything except the stock probe's pin, header pins and cable included, is at least 1.9 mm above the pin's tip. **Anything lower can hit the bed during tool offset calibration.**
3. Move the carriage by hand to both ends of X. Nothing may touch.
4. After [installing](INSTALL.md), pick up each tool once, with a hand on the power switch. Nothing may rub.

## Before calibrating tool offsets

Tool offset calibration lowers the stock probe onto the eddy puck at the back left, which sits below the bed surface. Check the clearance there once, with no tool on the carriage:

1. Home all axes.
2. Take the build plate off.
3. Move to X28.5 Y214.5, then lower Z to 0.
4. Lower Z in 0.1 mm steps until the stock probe's pin touches the eddy puck. It should be around Z-2.5. **If anything else gets close to touching first, stop and go to step 5.**
5. Raise Z to 10.

Watch the same spot during your first tool offset calibration. Afterwards, put the build plate back and home again.

The mount should have enough clearance, but if your Cartographer's solder pins are touching the bed when the stock probe touches the puck, trim them.

## Optional: measure the probe offsets

The plugin's defaults are for this mount, so you can skip this. To measure your own, with the plugin installed and the bed cold:

1. Run `G28`, then `T0`. Move the nozzle to the middle of the bed, stick a piece of tape under it and make a small dot right below the tip.
2. Run `GET_POSITION` and note X and Y from the `toolhead:` line: X1, Y1.
3. Raise the nozzle with `G1 Z20 F600`, then run `G28` to dock T0.
4. Bring the empty carriage down to about Z3 and jog until the centre of the coil is over the dot. Look from the front and from the side.
5. Run `GET_POSITION` again: X2, Y2. Take the tape off.
6. Put the results in `cartographer-override.cfg` next to `printer.cfg`:

   ```ini
   [cartographer]
   x_offset: <X1 - X2>
   y_offset: <Y1 - Y2>
   ```

7. Restart Klipper.
