"""Tests for klippy/cartographer.py, reached through a symlink as Kalico does.

Run with any Python 3 on a system with symlinks: python3 tests/loader_test.py
"""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

LOADER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "klippy", "cartographer.py")


class ConfigError(Exception):
    pass


class FakeConfig:
    """Also stands in for the printer and its configfile object."""

    error = ConfigError

    def __init__(self):
        self.warnings = []

    def get_printer(self):
        return self

    def lookup_object(self, name):
        assert name == "configfile"
        return self

    def runtime_warning(self, msg):
        self.warnings.append(msg)


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # <plugins>/cartographer/klippy/cartographer.py, linked from Kalico's klippy/plugins
        self.plugin = os.path.join(self.tmp, "plugins", "cartographer")
        os.makedirs(os.path.join(self.plugin, "klippy"))
        shutil.copy(LOADER, os.path.join(self.plugin, "klippy", "cartographer.py"))
        with open(os.path.join(self.plugin, "package-version"), "w") as f:
            f.write("1.12.0\n")
        kalico_plugins = os.path.join(self.tmp, "klipper", "klippy", "plugins")
        os.makedirs(kalico_plugins)
        self.link = os.path.join(kalico_plugins, "cartographer.py")
        os.symlink(os.path.join(self.plugin, "klippy", "cartographer.py"), self.link)
        self.site = os.path.join(self.tmp, "plugins", ".data", "cartographer", "site")
        self.path = list(sys.path)

    def tearDown(self):
        sys.path[:] = self.path
        for name in [n for n in sys.modules if n == "cartographer" or n.startswith("cartographer.")]:
            del sys.modules[name]
        shutil.rmtree(self.tmp)

    def load(self):
        spec = importlib.util.spec_from_file_location("klippy.plugins.cartographer", self.link)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def install(self, version, extra="def load_config(config):\n    return 'loaded'\n"):
        os.makedirs(os.path.join(self.site, "cartographer"))
        with open(os.path.join(self.site, "cartographer", "__init__.py"), "w") as f:
            f.write("__version__ = %r\n" % version)
        with open(os.path.join(self.site, "cartographer", "extra.py"), "w") as f:
            f.write(extra)

    def assert_says_how_to_fix(self, message):
        for part in ("1.12.0", "1.11.0", os.path.join(self.plugin, "bin", "install.sh")):
            self.assertIn(part, message)

    def test_missing_package_is_a_config_error(self):
        module = self.load()
        self.assertEqual(sys.path[0], self.site)
        with self.assertRaises(ConfigError) as cm:
            module.load_config(FakeConfig())
        self.assertIn(self.site, str(cm.exception))
        self.assertIn(os.path.join(self.plugin, "bin", "install.sh"), str(cm.exception))

    def test_loads_package_from_data_site(self):
        self.install("1.12.0")
        module = self.load()
        config = FakeConfig()
        self.assertEqual(module.load_config(config), "loaded")
        self.assertEqual(config.warnings, [])
        # loading twice doesn't add the folder twice
        self.load()
        self.assertEqual(sys.path.count(self.site), 1)

    def test_other_version_loads_with_a_warning(self):
        self.install("1.11.0")
        config = FakeConfig()
        self.assertEqual(self.load().load_config(config), "loaded")
        self.assertEqual(len(config.warnings), 1)
        self.assert_says_how_to_fix(config.warnings[0])

    def test_other_version_that_fails_says_how_to_fix_it(self):
        for extra in ("import no_such_module\n", "def load_config(config):\n    raise config.error('no_such_module')\n"):
            with self.subTest(extra=extra):
                self.install("1.11.0", extra)
                with self.assertRaises(ConfigError) as cm:
                    self.load().load_config(FakeConfig())
                self.assert_says_how_to_fix(str(cm.exception))
                self.assertIn("no_such_module", str(cm.exception))
                shutil.rmtree(self.site)
                for name in [n for n in sys.modules if n.split(".")[0] == "cartographer"]:
                    del sys.modules[name]
                importlib.invalidate_caches()


if __name__ == "__main__":
    unittest.main()
