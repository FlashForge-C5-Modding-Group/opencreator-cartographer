# Extends a Cartographer bed mesh to the area the stock probe pin can reach.
#
# Near the plate's edges the coil hangs partly over air and reads the bed as too
# low, so scans stop short of them. Outside its mesh Klipper repeats the height at
# the mesh's edge. This continues the scan's slope there instead, and corrects it
# with a few taps of the stock probe around the outside.
#
# It also picks the area of adaptive scans, because Cartographer's own choice
# leaves out the prime tower and fails for prints beside the scan's limits, and
# says after a scan if readings were lost on the way from the probe.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import logging
import math
import os
import shlex

import numpy as np

# Scan meshes have their coordinates rounded to 0.01 mm
SAME = 0.05
# Scan points the slope at an edge is taken from. With 2, noise in a single point is
# carried out to the bed's edge and grows on the way.
SLOPE_POINTS = 3
# The kernel's log, and what the printer's USB controller writes there for each
# transfer that failed
KERNEL_LOG = "/dev/kmsg"
USB_ERROR = b"ChHltd set, but reason is unknown"


def weights(grid, coords):
    """Matrix that interpolates values on an even grid at coords, linearly.

    Past the grid's ends it continues from the last value, with the slope that fits
    the last SLOPE_POINTS values best.
    """
    step = (grid[-1] - grid[0]) / (len(grid) - 1)
    pos = (np.asarray(coords, dtype=float) - grid[0]) / step
    cell = np.clip(np.floor(pos).astype(int), 0, len(grid) - 2)
    part = pos - cell
    matrix = np.zeros((len(pos), len(grid)))
    rows = np.arange(len(pos))
    matrix[rows, cell] = 1.0 - part
    matrix[rows, cell + 1] = part
    back = np.arange(1, min(SLOPE_POINTS, len(grid)))
    slope = back / float(back @ back)
    for end, inward, beyond in ((0, 1, -pos), (len(grid) - 1, -1, pos - (len(grid) - 1))):
        out = beyond > 0.0
        matrix[out] = 0.0
        matrix[out, end] = 1.0 + beyond[out] * slope.sum()
        matrix[np.ix_(out, end + inward * back)] = -np.outer(beyond[out], slope)
    return matrix


def along(coords, line, values, corners):
    """Tap errors at coords along a side, from its taps at line.

    Linear between taps, except next to a corner of the bed: beds curl up there, so
    the corner's error fades with the square of the distance to the next tap.
    corners tells whether the line's low and high ends are corners.
    """
    result = np.interp(coords, line, values)
    if len(line) == 2 and all(corners):
        return result
    for is_corner, tap, following in ((corners[0], 0, 1), (corners[1], -1, -2)):
        if is_corner:
            part = (coords - line[following]) / (line[tap] - line[following])
            near = part > 0.0
            result[near] = values[following] + (values[tap] - values[following]) * part[near] ** 2
    return result


def spaced(low, high, spacing):
    """Evenly spaced positions from low to high, at most spacing apart."""
    return np.linspace(low, high, max(1, math.ceil((high - low) / spacing - 1e-6)) + 1)


def adaptive_area(points, margin, limits, count):
    """The (min, max) corners and point count of a scan around points.

    It keeps the full scan's point spacing. It's at least two steps wide, to get
    the bed's slope from: beside the limits, that reaches in from them.
    """
    low, high, counts = [], [], []
    for axis in (0, 1):
        first, last = limits[0][axis], limits[1][axis]
        step = (last - first) / (count[axis] - 1)
        start = min(max(min(p[axis] for p in points) - margin, first), last)
        end = max(min(max(p[axis] for p in points) + margin, last), first)
        width = min(2.0 * step, last - first)
        if end - start < width:
            start = min(max((start + end - width) / 2.0, first), last - width)
            end = start + width
        low.append(round(start, 2))
        high.append(round(end, 2))
        counts.append(max(3, math.ceil((end - start) / step - 1e-6) + 1))
    return low, high, counts


def lost_readings(times):
    """How many readings are missing between evenly spaced times, and the longest gap in s."""
    if len(times) < 3:
        return 0, 0.0
    gaps = np.diff(times)
    period = gaps[gaps < 1.5 * np.median(gaps)].mean()
    missing = np.round(gaps / period) - 1.0
    return int(missing.clip(0.0).sum()), float(gaps.max())


class UsbErrors:
    """Counts the USB errors the kernel logs from now on."""

    def __init__(self):
        try:
            self.fd = os.open(KERNEL_LOG, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as e:
            logging.info("cartographer_edges: can't count USB errors: %s", e)
            self.fd = None
            return
        os.lseek(self.fd, 0, os.SEEK_END)

    def finish(self):
        """The number of errors, 0 if the kernel's log can't be read."""
        if self.fd is None:
            return 0
        count = 0
        try:
            while True:
                try:
                    record = os.read(self.fd, 8192)
                except BrokenPipeError:
                    continue   # older records were overwritten: goes on with the next
                except BlockingIOError:
                    return count
                if not record:
                    return count
                count += record.count(USB_ERROR)
        finally:
            os.close(self.fd)


class Extension:
    """A scanned mesh and the larger area it is extended to.

    Only the sides where the scan reaches its limits are extended: an adaptive
    mesh that ends before them already covers the print.
    """

    def __init__(self, params, matrix, limits, area):
        self.z = np.asarray(matrix, dtype=float)
        # Index 0 is X, 1 is Y. A side is (axis, 0 for its low end or 1 for high).
        self.scan = [
            np.linspace(params["min_" + a], params["max_" + a], params[a + "_count"]) for a in "xy"
        ]
        self.ends = []
        self.sides = []
        for axis in (0, 1):
            scan = (self.scan[axis][0], self.scan[axis][-1])
            ends = list(scan)
            for end in (0, 1):
                outward = (area[end][axis] - scan[end]) * (1 if end else -1)
                if abs(scan[end] - limits[end][axis]) < SAME and outward > SAME:
                    ends[end] = area[end][axis]
                    self.sides.append((axis, end))
            self.ends.append(ends)

    def grid(self):
        """The extended mesh's X and Y positions, about as far apart as the scan's."""
        grid = []
        for scan, (low, high) in zip(self.scan, self.ends):
            step = (scan[-1] - scan[0]) / (len(scan) - 1)
            grid.append(np.linspace(low, high, round((high - low) / step) + 1))
        return grid

    def sloped(self, xs, ys):
        """Heights at every xs, ys from the scan and its slope at the edges."""
        return weights(self.scan[1], ys) @ self.z @ weights(self.scan[0], xs).T

    def taps(self, spacing):
        """{side: [(x, y), ...]} along the outer edge of each extended side."""
        taps = {}
        for axis, end in self.sides:
            outer = float(self.ends[axis][end])
            line = [float(v) for v in spaced(*self.ends[1 - axis], spacing)]
            taps[axis, end] = [(outer, v) if axis == 0 else (v, outer) for v in line]
        return taps

    def errors(self, heights):
        """How far each tapped height, {(x, y): z}, is above the scan's slope."""
        return {(x, y): z - float(self.sloped([x], [y])[0, 0]) for (x, y), z in heights.items()}

    def build(self, taps=None, errors=None):
        """The extended mesh's X and Y positions and its height matrix.

        The correction is the full tap error at the outer edge, falling to nothing
        at the scan's edge, and is interpolated between the taps of a side by along().
        """
        xs, ys = grid = self.grid()
        z = self.sloped(xs, ys)
        if not errors:
            return xs, ys, z
        share = {}
        error = {}
        for axis, end in self.sides:
            inner = self.scan[axis][-1 if end else 0]
            outer = self.ends[axis][end]
            share[axis, end] = np.clip((grid[axis] - inner) / (outer - inner), 0.0, 1.0)
            line = taps[axis, end]
            error[axis, end] = along(
                grid[1 - axis],
                [p[1 - axis] for p in line],
                [errors[p] for p in line],
                [(1 - axis, other) in self.sides for other in (0, 1)],
            )
        for axis, end in self.sides:
            part = np.outer(error[axis, end], share[axis, end])
            z += part if axis == 0 else part.T
        # Both sides' corrections apply in a corner: take out what they share
        for x_side in [s for s in self.sides if s[0] == 0]:
            for y_side in [s for s in self.sides if s[0] == 1]:
                corner = errors[self.ends[0][x_side[1]], self.ends[1][y_side[1]]]
                z -= corner * np.outer(share[y_side], share[x_side])
        return xs, ys, z


class CartographerEdges:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.area = (
            config.getfloatlist("mesh_min", count=2),
            config.getfloatlist("mesh_max", count=2),
        )
        self.use_taps = config.getboolean("taps", True)
        self.spacing = config.getfloat("tap_spacing", 125.0, minval=10.0)
        self.max_error = config.getfloat("max_tap_error", 0.4, above=0.0)
        mesh = config.getsection("bed_mesh")
        self.limits = (
            mesh.getfloatlist("mesh_min", count=2),
            mesh.getfloatlist("mesh_max", count=2),
        )
        self.reference = mesh.getfloatlist("zero_reference_position", count=2)
        self.speed = mesh.getfloat("speed", 50.0, above=0.0)
        self.margin = mesh.getfloat("adaptive_margin", 0.0)
        self.bed_mesh = self.printer.load_object(config, "bed_mesh")
        self.gcode = self.printer.lookup_object("gcode")
        self.gcode.register_command(
            "CARTOGRAPHER_EXTEND_MESH",
            self.cmd_CARTOGRAPHER_EXTEND_MESH,
            desc=self.cmd_CARTOGRAPHER_EXTEND_MESH_help,
        )
        self.gcode.register_command(
            "CARTOGRAPHER_ADAPTIVE_SCAN",
            self.cmd_CARTOGRAPHER_ADAPTIVE_SCAN,
            desc=self.cmd_CARTOGRAPHER_ADAPTIVE_SCAN_help,
        )
        self.gcode.register_command(
            "CARTOGRAPHER_AREA_SCAN",
            self.cmd_CARTOGRAPHER_AREA_SCAN,
            desc=self.cmd_CARTOGRAPHER_AREA_SCAN_help,
        )

    cmd_CARTOGRAPHER_AREA_SCAN_help = "Scan the full bed, or MESH_MIN to MESH_MAX"

    def cmd_CARTOGRAPHER_AREA_SCAN(self, gcmd):
        self._scan(gcmd, dict(gcmd.get_command_parameters(), PROBE="cartographer"))

    def _scan(self, gcmd, params):
        """Make the scan, then say if readings were lost, even if it failed."""
        mcu = self.printer.lookup_object("cartographer").mcu
        start_session = mcu.start_session
        sessions = []

        def recorded(*args, **kwargs):
            sessions.append(start_session(*args, **kwargs))
            return sessions[-1]

        usb_errors = UsbErrors()
        mcu.start_session = recorded
        try:
            self.gcode.run_script_from_command(
                "_OC_NATIVE_BED_MESH_CALIBRATE "
                + " ".join("%s=%s" % (name, shlex.quote(value)) for name, value in params.items())
            )
        finally:
            mcu.start_session = start_session
            self._report(gcmd, sessions, usb_errors.finish())

    def _report(self, gcmd, sessions, usb_errors):
        # Each on its own: the probe doesn't send readings between sessions
        results = [lost_readings([sample.time for sample in s.items]) for s in sessions]
        lost = sum(result[0] for result in results)
        received = sum(len(s.items) for s in sessions)
        logging.info(
            "cartographer_edges: %d readings, %d lost, %d USB errors", received, lost, usb_errors
        )
        problems = []
        if lost:
            problems.append(
                "about %d of %d readings were lost (longest gap %.0f ms)"
                % (lost, received + lost, 1000.0 * max(result[1] for result in results))
            )
        if usb_errors:
            problems.append(
                "the printer logged %d USB error%s" % (usb_errors, "" if usb_errors == 1 else "s")
            )
        if problems:
            gcmd.respond_info(
                "Cartographer: during this scan, %s. Check the probe's USB plug and cable."
                % " and ".join(problems)
            )

    cmd_CARTOGRAPHER_ADAPTIVE_SCAN_help = "Scan the area of the print's objects and prime tower"

    def cmd_CARTOGRAPHER_ADAPTIVE_SCAN(self, gcmd):
        params = dict(gcmd.get_command_parameters(), PROBE="cartographer", ADAPTIVE="1")
        count = [int(v) for v in params["PROBE_COUNT"].split(",")]
        count = (count[0], count[-1])
        if min(count) < 3:
            raise gcmd.error("PROBE_COUNT must be 3 or more")
        margin = gcmd.get_float("ADAPTIVE_MARGIN", self.margin, minval=0.0)
        exclude_object = self.printer.lookup_object("exclude_object", None)
        objects = exclude_object.get_status()["objects"] if exclude_object is not None else []
        points = [point for item in objects for point in item.get("polygon", ())]
        if points:
            tower = self._prime_tower()
            low, high, count = adaptive_area(points + tower, margin, self.limits, count)
            # With a margin past the limits, Cartographer scans exactly this area
            params.update(
                MESH_MIN="%.2f,%.2f" % tuple(low),
                MESH_MAX="%.2f,%.2f" % tuple(high),
                PROBE_COUNT="%d,%d" % tuple(count),
                ADAPTIVE_MARGIN="1000",
            )
            gcmd.respond_info(
                "Adaptive scan of X%.0f-%.0f Y%.0f-%.0f, %dx%d points, around %d objects%s"
                % (low[0], high[0], low[1], high[1], count[0], count[1], len(objects),
                   " and the prime tower" if tower else "")
            )
        else:
            gcmd.respond_info("No object outlines: scanning the full bed")
        self._scan(gcmd, params)

    def _prime_tower(self):
        """Corners of the print's prime tower, found as for stock probe meshes."""
        mask_mesh = self.printer.lookup_object("mask_mesh", None)
        find = getattr(mask_mesh, "_prime_tower_polygons", None)
        if find is None:
            logging.info("cartographer_edges: this Kalico can't find prime towers")
            return []
        return [point for polygon in find() for point in polygon]

    cmd_CARTOGRAPHER_EXTEND_MESH_help = "Extend the scanned mesh to the bed's edges"

    def cmd_CARTOGRAPHER_EXTEND_MESH(self, gcmd):
        scan = self.bed_mesh.get_mesh()
        if scan is None:
            raise gcmd.error("No bed mesh to extend: run BED_MESH_CALIBRATE")
        params = scan.get_mesh_params()
        ext = Extension(params, scan.get_probed_matrix(), self.limits, self.area)
        if not ext.sides:
            return
        taps = errors = None
        if self.use_taps:
            taps = ext.taps(self.spacing)
            errors = ext.errors(self._tap(gcmd, taps))
            (x, y), worst = max(errors.items(), key=lambda item: abs(item[1]))
            if abs(worst) > self.max_error:
                raise gcmd.error(
                    "The stock probe touched %.3f mm %s where the scan's slope leads at X%.0f Y%.0f"
                    " (max_tap_error is %.3f). Check that the build plate is on straight and that"
                    " only the pin touches it. The mesh still ends where the scan does."
                    % (abs(worst), "above" if worst > 0 else "below", x, y, self.max_error)
                )
        xs, ys, z = ext.build(taps, errors)
        params = dict(params)
        params.update(
            min_x=float(xs[0]), max_x=float(xs[-1]), x_count=len(xs),
            min_y=float(ys[0]), max_y=float(ys[-1]), y_count=len(ys),
        )
        name = scan.get_profile_name()
        mesh = type(scan)(params, name)
        mesh.build_mesh(z.tolist())
        self.bed_mesh.set_mesh(mesh)
        # The scan saved its profile already, unless it's an adaptive mesh
        if name in self.bed_mesh.get_status()["profiles"]:
            self.bed_mesh.save_profile(name)
        message = "Mesh extended to X%.0f-%.0f Y%.0f-%.0f" % (xs[0], xs[-1], ys[0], ys[-1])
        if errors:
            message += ": %d edge taps, at most %.3f mm from the scan's slope" % (len(errors), abs(worst))
        gcmd.respond_info(message)

    def _tap(self, gcmd, taps):
        """Tapped heights of all the points, {(x, y): z}, from the mesh's zero."""
        toolchanger = self.printer.lookup_object("creator5_toolchanger", None)
        if toolchanger is not None:
            status = toolchanger.get_status(self.printer.get_reactor().monotonic())
            if status["sensor_error"] or status["active_tool"] is not None:
                # A tool's nozzle hangs below the pin
                raise gcmd.error("Edge taps need an empty carriage: dock the tool first (AFC_UNSELECT_TOOL)")
        probe = self.printer.lookup_object("probe")
        x_offset, y_offset, _ = probe.get_offsets()
        x, y = self.printer.lookup_object("toolhead").get_position()[:2]
        here = (x + x_offset, y + y_offset)
        # Sides share their corners
        left = {point for line in taps.values() for point in line}
        heights = {}
        while left:
            # The nearest one next: around the bed from where the scan ended
            here = min(left, key=lambda point: (round(math.dist(point, here), 3), point))
            left.remove(here)
            heights[here] = self._tap_point(gcmd, probe, here)
        # Measured from the mesh's zero, so that drift since homing cancels out
        zero = self._tap_point(gcmd, probe, self.reference)
        return {point: z - zero for point, z in heights.items()}

    def _tap_point(self, gcmd, probe, point):
        toolhead = self.printer.lookup_object("toolhead")
        x_offset, y_offset, _ = probe.get_offsets()
        height = self.bed_mesh.horizontal_move_z
        lift_speed = probe.get_lift_speed()
        toolhead.manual_move([None, None, height], lift_speed)
        toolhead.manual_move([point[0] - x_offset, point[1] - y_offset], self.speed)
        z = probe.run_probe(gcmd)[2]
        toolhead.manual_move([None, None, height], lift_speed)
        return z


def load_config(config):
    return CartographerEdges(config)
