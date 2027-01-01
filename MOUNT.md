# Mount

You need:

- Cartographer V4 and its USB cable
- 2 M3x4x5 heat-set inserts
- Soldering iron (for the inserts)
- Zip ties
- 2 mm and 2.5 mm hex keys (Allen wrenches)
- Pliers (for pulling the cable up)
- Knife (for cutting the top cover on the Pro model)

> [!WARNING]
> From eyeballing, it seems like the mount should clear a fan deflector. However, it has not been tested, so please check before running homing or any movement.

## Print the mount

The mount has three parts: duct, frame and cradle. There's also a cable router tube, which guides the cable through the top of the printer.

1. Do a shrinkage test first, so that the print comes out the right size. I'd recommend the Califlower.
2. Pick a high-temp filament, such as ABS or PET. **Don't use PETG**: it can soften.
3. I'd recommend not using carbon fiber (CF) filament for the cradle, in case of interference or shorts. I'm not sure if it's actually a problem, but I've been told not to use CF myself. Glass fiber (GF) is fine.
4. Print the [mount](https://www.printables.com/model/1992352-cartographer-mount-for-creator-5-opencreator) with the recommended slicer settings.
   - For the cable router tube, cut it down to about 20 mm in your slicer and print just that piece first. Check that the Cartographer end of the cable fits through it before printing the entire thing.

## Take the stock fan duct apart

1. Turn the printer off and unplug it.
2. Remove the two screws on the bottom of the fan duct.
3. Carefully pull the duct off the clips at the front. You don't need to unplug the fan.
4. Separate the two halves of the duct. Glue strips hold them together at the front, so it takes a little force. It's easier to lift the back first.
5. Unscrew the fan from the bottom half.
6. Slide the fan through the top half to free it. Angle the fan towards the small groove by the screw hole.

![The fan, the bottom half and the top half of the stock fan duct](images/fan-duct-parts.jpg)

## Fit the Cartographer

1. Press the two heat-set inserts into the duct with a soldering iron.

   ![The duct, with red arrows pointing to the two holes for the heat-set inserts](images/heat-set-inserts.jpg)

2. Place the cradle on the bottom of the Cartographer and line it up with the inserts. An alignment pin goes through the Cartographer's right hole.
3. Screw it on with the screws that came with the Cartographer. Tighten both equally, so that it sits level.

   ![The Cartographer and its cradle screwed to the duct, seen from below](images/cartographer-on-duct.jpg)

## Fit the frame and duct

1. Place the frame up into the carriage and push it forward until it clicks on. If you left the fan plugged in, use the groove in the frame to get it past the fan. If it doesn't click on, you may need to scale the frame up or down slightly and print it again.
2. Set the fan into the duct. It should just sit in there. Then screw it in with its original screw.

   ![The fan sitting in the duct](images/fan-in-duct.png)

3. Connect the duct to the frame, using the alignment pin and the slots at the front.
4. Put the two original screws back in the bottom of the duct.

## Route the cable

Keep the printer unplugged.

1. Push out the corner of the top cover above the camera. On a Pro, push it up and cut around the indent (and do a better job than me at cutting it, lol).

   ![The opened corner, with the cable already through it](images/cable-top-corner.jpg)

2. Place the cable router tube into the corner. Insert it at an angle, so that its clip fits under the edge.
3. Unscrew the camera mount.
4. Take the left panel off. It has 3 screws on the front and 3 on the back. You don't need to take off the door. On a Pro, peel back the silicone around the 3 front screws first. There should be visible precut slits for them.
5. From below the printer, put the Cartographer end of the cable up through the hole in the corner. Keep the doors shut, so that the cable goes the right way past the hinges.

   ![The cable going into the hole in the bottom corner](images/cable-bottom-hole.jpg)

6. Use pliers through the holes in the metal corner to guide the cable up. You could just unscrew the corner, but it's easy enough to drag the cable up with pliers in my opinion.

   ![The holes in the metal corner](images/cable-metal-corner.jpg)

7. Pull the cable all the way up, leaving a tiny bit of slack at the bottom.
8. Put the cable behind the belts and up through the tube.

   ![The cable behind the belts, with the camera mount unscrewed](images/cable-behind-belts.jpg)

   ![The cable coming out of the tube](images/cable-tube.jpg)

9. Move the carriage by hand to the point furthest from the tube.

   ![The carriage at its furthest point from the tube](images/cable-furthest-point.jpg)

10. Plug the cable into the Cartographer and zip tie it to the two slots in the duct. Leave a little slack near the plug, and leave the zip ties a little loose for the next step.

    ![The cable zip tied to the duct](images/cable-zip-ties.jpg)

11. Pull the cable back from the bottom to remove the excess slack. Leave enough that you can comfortably move the carriage around the entire printer, without the cable dropping below the carriage at any point. Then tighten the zip ties.
12. Plug the other end into the printer's USB port.
13. Screw the camera mount and the left panel back on. Do this last, because the camera mount tightens the cable.

It should look like this when you're done:

![The finished mount, with the cable going through the tube to the Cartographer](images/mount-finished.jpg)

## After mounting

- The new duct changes the airflow. If you've tuned cooling for your filaments, you may want to do an overhang test and adjust it. In my experience, it cools slightly better than the stock duct.
- I'd recommend redoing the input shaper and VFA calibrations: `CALIBRATE_INPUT_SHAPER` and `VFA_MOTORS`.
- Tool offsets shouldn't change, since the stock probe stays where it is. If your first layer is off afterwards, or you bumped the stock probe, recalibrate them. [Check the clearance](#before-calibrating-tool-offsets) first.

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

1. Home all axes and pick up T0. Move the nozzle to the middle of the bed, stick a piece of tape under it and make a small dot right below the tip.
2. Run `GET_POSITION` and note X and Y from the `toolhead:` line: X1, Y1.
3. Raise Z to 20, then home all axes again to dock T0.
4. Lower Z to about 3 and move the empty carriage until the centre of the coil is over the dot. Look from the front and from the side.
5. Run `GET_POSITION` again: X2, Y2. Take the tape off.
6. Put the results in `cartographer-override.cfg` next to `printer.cfg`:

   ```ini
   [cartographer]
   x_offset: <X1 - X2>
   y_offset: <Y1 - Y2>
   ```

7. Restart Klipper.
