"""Tests for klippy/cartographer_edges.py: python3 tests/edges_test.py (needs numpy)."""
import os
import shlex
import sys
import tempfile
import types
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "klippy"))
import cartographer_edges  # noqa: E402

LIMITS = ((10.0, 10.0), (243.0, 241.0))
AREA = ((0.0, 0.0), (250.0, 250.0))
REFERENCE = (117.0, 126.0)


class CommandError(Exception):
    pass


class Mesh:
    def __init__(self, params, name):
        self.params, self.name, self.matrix = params, name, None

    def build_mesh(self, matrix):
        self.matrix = matrix

    def get_mesh_params(self):
        return self.params

    def get_probed_matrix(self):
        return self.matrix

    def get_profile_name(self):
        return self.name


class Mcu:
    """Hands out a session for each list of reading times."""

    def __init__(self):
        self.times = []

    def start_session(self, start_condition=None):
        return types.SimpleNamespace(items=[types.SimpleNamespace(time=t) for t in self.times.pop(0)])


class Printer:
    """The parts of Klippy the module uses, over a bed whose height is bed(x, y)."""

    def __init__(self, bed, tapped=None, options=None, profiles=("default",)):
        self.bed, self.tapped = bed, tapped or bed
        self.options = options or {}
        self.profiles = {name: None for name in profiles}
        self.saved, self.tap_points, self.moves, self.messages = [], [], [], []
        self.tool, self.sensor_error, self.drift, self.mesh = None, None, 0.0, None
        self.pos = [26.5, 256.0, 2.0]   # where a full scan ends: back left
        self.objects, self.tower, self.params, self.scripts = [], [], {}, []
        self.mcu, self.during_scan = Mcu(), lambda: None
        self.horizontal_move_z = 3.0
        self.error = CommandError
        cartographer_edges.load_config(self)

    # config
    def get_printer(self):
        return self

    def getsection(self, name):
        return self

    def getfloatlist(self, name, count):
        # [cartographer_edges] reads its area first, then [bed_mesh] its limits
        if name == "zero_reference_position":
            return REFERENCE
        self.reads = getattr(self, "reads", 0) + 1
        return (AREA if self.reads <= 2 else LIMITS)[name == "mesh_max"]

    def getfloat(self, name, default, **limits):
        return self.options.get(name, default)

    getboolean = getfloat

    # printer objects
    def load_object(self, config, name):
        return self

    def lookup_object(self, name, default=None):
        return self

    def get_reactor(self):
        return self

    def monotonic(self):
        return 0.0

    def register_command(self, name, func, desc):
        if name == "CARTOGRAPHER_EXTEND_MESH":
            self.command = func
        elif name == "CARTOGRAPHER_AREA_SCAN":
            self.area_scan = func
        else:
            self.adaptive_scan = func

    def run_script_from_command(self, script):
        self.scripts.append(script)
        self.during_scan()

    def get_status(self, eventtime=None):
        return {"profiles": self.profiles, "active_tool": self.tool, "sensor_error": self.sensor_error,
                "objects": self.objects}

    # mask_mesh
    def _prime_tower_polygons(self):
        return self.tower

    # bed_mesh
    def get_mesh(self):
        return self.mesh

    def set_mesh(self, mesh):
        self.mesh = mesh

    def save_profile(self, name):
        self.saved.append(name)

    # toolhead and stock probe, whose pin is 13 mm left of and 4 mm before the nozzle
    def manual_move(self, pos, speed):
        if pos[0] is not None:
            self.moves.append(self.pos[2])
        for i, value in enumerate(pos):
            if value is not None:
                self.pos[i] = value

    def get_position(self):
        return self.pos + [0.0]

    def get_offsets(self):
        return -13.0, -4.0, 0.0

    def get_lift_speed(self):
        return 75.0

    def run_probe(self, gcmd):
        x, y = self.pos[0] - 13.0, self.pos[1] - 4.0
        self.tap_points.append((x, y))
        self.pos[2] = self.tapped(x, y) + self.drift
        return list(self.pos)

    # gcmd
    def respond_info(self, message):
        self.messages.append(message)

    def get_command_parameters(self):
        return self.params

    def get_float(self, name, default, minval):
        return float(self.params.get(name, default))

    # test helpers
    def scan(self, low=LIMITS[0], high=LIMITS[1], count=(20, 20), name="default"):
        xs, ys = (np.linspace(low[i], high[i], count[i]) for i in (0, 1))
        zero = self.bed(*REFERENCE)
        mesh = Mesh(
            dict(min_x=low[0], max_x=high[0], min_y=low[1], max_y=high[1], x_count=count[0],
                 y_count=count[1], mesh_x_pps=0, mesh_y_pps=0, algo="bicubic", tension=0.2),
            name,
        )
        mesh.build_mesh([[self.bed(x, y) - zero for x in xs] for y in ys])
        self.mesh = self.scanned = mesh

    def result(self):
        p = self.mesh.params
        return (np.linspace(p["min_x"], p["max_x"], p["x_count"]),
                np.linspace(p["min_y"], p["max_y"], p["y_count"]), np.array(self.mesh.matrix))

    def worst(self, bed=None):
        """Largest difference between the mesh and the bed, over the whole mesh."""
        bed = bed or self.tapped
        xs, ys, z = self.result()
        zero = bed(*REFERENCE)
        return max(abs(z[j, i] - (bed(x, y) - zero)) for j, y in enumerate(ys) for i, x in enumerate(xs))


def tilted(x, y):
    return 0.002 * x - 0.001 * y + 0.1


def curled(x, y):
    """Tilted, turning up past the scan on every side, and most in the middle of the back."""
    past_x = max(0.0, (10.0 - x) / 10.0, (x - 243.0) / 7.0)
    past_front, past_back = max(0.0, (10.0 - y) / 10.0), max(0.0, (y - 241.0) / 9.0)
    past_y = max(past_front, past_back)
    around = 0.05 * (past_x + past_y - past_x * past_y)
    return tilted(x, y) + around + 0.1 * past_back * (1.0 - (abs(x - 125.0) / 125.0) ** 2)


class ExtendTest(unittest.TestCase):
    def test_full_scan_taps_corners_middles_and_reference(self):
        p = Printer(tilted)
        p.scan()
        p.command(p)
        # once around from where the scan ended, and the zero last
        self.assertEqual(p.tap_points, [
            (0.0, 250.0), (0.0, 125.0), (0.0, 0.0), (125.0, 0.0), (250.0, 0.0), (250.0, 125.0),
            (250.0, 250.0), (125.0, 250.0), REFERENCE])
        self.assertEqual(set(p.moves), {3.0})   # never sideways below the travel height
        self.assertEqual(p.pos[2], 3.0)
        xs, ys, _ = p.result()
        self.assertEqual((xs[0], xs[-1], ys[0], ys[-1]), (0.0, 250.0, 0.0, 250.0))
        self.assertLess(p.worst(), 1e-6)
        self.assertEqual(p.saved, ["default"])

    def test_taps_follow_what_the_slope_misses(self):
        p = Printer(tilted, curled)
        p.scan()
        p.command(p)
        self.assertLess(p.worst(), 1e-6)
        slope_only = Printer(tilted, curled, {"taps": False})
        slope_only.scan()
        slope_only.command(slope_only)
        self.assertEqual(slope_only.tap_points, [])
        self.assertGreater(slope_only.worst(), 0.14)
        self.assertLess(slope_only.worst(tilted), 1e-6)

    def test_noise_in_one_point_is_not_magnified(self):
        p = Printer(tilted, options={"taps": False})
        p.scan()
        p.mesh.matrix[10][18] += 0.02   # next to the right edge
        p.command(p)
        self.assertLess(p.worst(), 0.021)

    def test_side_without_corners_is_linear_between_taps(self):
        p = Printer(tilted, lambda x, y: tilted(x, y) + 0.001 * (x - 60.0) * max(0.0, y - 241.0) / 9.0)
        p.scan((60.0, 150.0), (150.0, 241.0), (8, 8), "adaptive-1")
        p.command(p)
        self.assertLess(p.worst(), 1e-6)

    def test_drift_since_homing_cancels(self):
        p = Printer(tilted)
        p.drift = 0.05
        p.scan()
        p.command(p)
        self.assertLess(p.worst(), 1e-6)

    def test_closer_spacing_adds_taps(self):
        p = Printer(tilted, options={"tap_spacing": 50.0})
        p.scan()
        p.command(p)
        self.assertEqual(len(p.tap_points), 21)
        self.assertEqual(len(set(p.tap_points)), 21)
        steps = [abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(p.tap_points[:-2], p.tap_points[1:-1])]
        self.assertEqual(set(steps), {50.0})   # always to the next one along the edge
        self.assertTrue({(0.0, 50.0), (250.0, 200.0), (100.0, 0.0), (150.0, 250.0)} <= set(p.tap_points))
        self.assertLess(p.worst(), 1e-6)

    def test_adaptive_mesh_inside_the_limits_is_left_alone(self):
        p = Printer(tilted)
        p.scan((60.0, 60.0), (150.0, 150.0), (8, 8), "adaptive-1")
        p.command(p)
        self.assertIs(p.mesh, p.scanned)
        self.assertEqual((p.tap_points, p.saved), ([], []))

    def test_adaptive_mesh_is_only_extended_where_it_reaches_a_limit(self):
        p = Printer(tilted, lambda x, y: tilted(x, y) + 0.01 * max(0.0, y - 241.0))
        p.scan((60.0, 150.0), (150.0, 241.0), (8, 8), "adaptive-1")
        p.command(p)
        self.assertEqual(p.tap_points, [(60.0, 250.0), (150.0, 250.0), REFERENCE])
        xs, ys, _ = p.result()
        self.assertEqual((xs[0], xs[-1], ys[0], ys[-1]), (60.0, 150.0, 150.0, 250.0))
        self.assertLess(p.worst(), 1e-6)
        self.assertEqual(p.saved, [])

    def test_running_twice_changes_nothing(self):
        p = Printer(tilted)
        p.scan()
        p.command(p)
        mesh = p.mesh
        p.command(p)
        self.assertIs(p.mesh, mesh)
        self.assertEqual(len(p.tap_points), 9)

    def test_tap_far_from_the_slope_keeps_the_scan(self):
        p = Printer(tilted, lambda x, y: tilted(x, y) - (0.5 if (x, y) == (0.0, 250.0) else 0.0))
        p.scan()
        with self.assertRaisesRegex(CommandError, "0.500 mm below .* X0 Y250"):
            p.command(p)
        self.assertIs(p.mesh, p.scanned)
        self.assertEqual(p.saved, [])

    def test_refuses_with_a_tool_or_bad_sensors(self):
        for tool, error in ((0, None), (None, "Conflicting")):
            p = Printer(tilted)
            p.tool, p.sensor_error = tool, error
            p.scan()
            with self.assertRaisesRegex(CommandError, "empty carriage"):
                p.command(p)
            self.assertEqual((p.tap_points, p.moves), ([], []))

    def test_no_mesh(self):
        p = Printer(tilted)
        with self.assertRaisesRegex(CommandError, "No bed mesh"):
            p.command(p)


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


class AdaptiveTest(unittest.TestCase):
    def scan(self, *objects, tower=None, **params):
        """The parameters of the scan for these objects."""
        p = Printer(tilted, options={"adaptive_margin": 5.0})
        p.objects = [{"name": "o", "polygon": box(*o)} for o in objects]
        p.tower = [box(*tower)] if tower else []
        p.params = dict({"ADAPTIVE": "1", "PROBE_COUNT": "20,20"}, **params)
        p.adaptive_scan(p)
        (script,) = p.scripts
        command, *words = shlex.split(script)
        self.assertEqual(command, "_OC_NATIVE_BED_MESH_CALIBRATE")
        result = dict(word.split("=") for word in words)
        self.assertEqual((result["PROBE"], result["ADAPTIVE"]), ("cartographer", "1"))
        return result

    def area(self, *objects, **options):
        result = self.scan(*objects, **options)
        return [tuple(float(v) for v in result[k].split(",")) for k in ("MESH_MIN", "MESH_MAX", "PROBE_COUNT")]

    def test_covers_the_objects_and_margin(self):
        self.assertEqual(self.area((95, 95, 110, 155), (120, 100, 155, 120)), [(90, 90), (160, 160), (7, 7)])

    def test_covers_the_prime_tower(self):
        self.assertEqual(self.area((95, 95, 155, 155), tower=(165, 200, 195, 230))[:2], [(90, 90), (200, 235)])

    def test_full_plate_is_the_full_scan(self):
        self.assertEqual(self.area((1, 1, 249, 249)), [LIMITS[0], LIMITS[1], (20, 20)])

    def test_prints_beside_the_limits_scan_inwards_from_them(self):
        for objects, axis, low, high in (
            ((1, 100, 4, 140), 0, 10.0, 34.53), ((249, 100, 250, 140), 0, 218.47, 243.0),
            ((100, 1, 140, 4), 1, 10.0, 34.32), ((100, 248, 140, 250), 1, 216.68, 241.0),
        ):
            area = self.area(objects)
            self.assertEqual((area[0][axis], area[1][axis], area[2][axis]), (low, high, 3))

    def test_small_object_keeps_the_point_spacing(self):
        self.assertEqual(self.area((124, 124, 126, 126)), [(112.74, 112.84), (137.26, 137.16), (3, 3)])

    def test_no_outlines_scans_the_full_bed(self):
        self.assertNotIn("MESH_MIN", self.scan())

    def test_passes_on_other_parameters(self):
        result = self.scan((95, 95, 155, 155), SPEED="300", ADAPTIVE_MARGIN="10", PROBE_COUNT="10")
        self.assertEqual((result["SPEED"], result["MESH_MIN"]), ("300", "85.00,85.00"))


class LostReadingsTest(unittest.TestCase):
    def setUp(self):
        log = tempfile.NamedTemporaryFile(delete=False)
        log.write(b"4,1,1,-;dwc2: " + cartographer_edges.USB_ERROR + b"\n")   # before the scan
        log.close()
        self.addCleanup(os.unlink, log.name)
        self.addCleanup(setattr, cartographer_edges, "KERNEL_LOG", cartographer_edges.KERNEL_LOG)
        cartographer_edges.KERNEL_LOG = self.log = log.name

    def scan(self, *sessions, usb_errors=0, fails=False, command="area_scan"):
        """The messages of a scan whose sessions got readings at these times."""
        p = Printer(tilted)
        p.params = {"PROBE_COUNT": "20,20"}
        p.mcu.times = [list(times) for times in sessions]

        def during_scan():
            for _ in sessions:
                p.mcu.start_session(lambda sample: True)
            with open(self.log, "ab") as log:
                log.write((b"4,2,2,-;dwc2: " + cartographer_edges.USB_ERROR + b"\n") * usb_errors)
            if fails:
                raise CommandError("Mesh scan failed")

        p.during_scan = during_scan
        if fails:
            with self.assertRaisesRegex(CommandError, "Mesh scan failed"):
                getattr(p, command)(p)
        else:
            getattr(p, command)(p)
        self.assertEqual(p.mcu.start_session.__func__, Mcu.start_session)
        self.assertIn("PROBE=cartographer", p.scripts[0])
        return [m for m in p.messages if m.startswith("Cartographer:")]

    # 4 ms apart, with a little jitter
    STEADY = [i * 0.004 + (i % 3) * 0.0002 for i in range(1000)]

    def test_clean_scan_says_nothing(self):
        self.assertEqual(self.scan(self.STEADY), [])

    def test_pause_between_sessions_is_not_a_loss(self):
        self.assertEqual(self.scan(self.STEADY, [t + 9.0 for t in self.STEADY[:30]]), [])

    def test_lost_readings(self):
        times = self.STEADY[:300] + self.STEADY[310:600] + self.STEADY[601:]
        for command in ("area_scan", "adaptive_scan"):
            (message,) = self.scan(times, command=command)
            self.assertIn("about 11 of 1000 readings were lost (longest gap 44 ms).", message)
            self.assertNotIn("USB errors", message)

    def test_usb_errors_since_the_scan_started(self):
        (message,) = self.scan(self.STEADY, usb_errors=3)
        self.assertIn("logged 3 USB errors", message)
        self.assertNotIn("lost", message)

    def test_failed_scan_still_says_so_and_still_fails(self):
        (message,) = self.scan(self.STEADY[:300] + self.STEADY[400:], usb_errors=2, fails=True)
        self.assertIn("about 100 of 1000", message)
        self.assertIn("and the printer logged 2 USB errors", message)

    def test_scan_that_never_got_a_reading(self):
        self.assertEqual(self.scan([], fails=True), [])

    def test_profile_name_with_a_space(self):
        p = Printer(tilted)
        p.params = {"PROFILE": "my mesh"}
        p.area_scan(p)
        self.assertIn("PROFILE=my mesh", shlex.split(p.scripts[0]))

    def test_unreadable_kernel_log(self):
        cartographer_edges.KERNEL_LOG = self.log + ".missing"
        with self.assertLogs(level="INFO"):
            self.assertEqual(self.scan(self.STEADY), [])


if __name__ == "__main__":
    unittest.main()
