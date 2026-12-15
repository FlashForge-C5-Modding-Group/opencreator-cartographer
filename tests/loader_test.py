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
    error = ConfigError


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        # <plugins>/cartographer/klippy/cartographer.py, linked from Kalico's klippy/plugins
        self.plugin = os.path.join(self.tmp, "plugins", "cartographer")
        os.makedirs(os.path.join(self.plugin, "klippy"))
        shutil.copy(LOADER, os.path.join(self.plugin, "klippy", "cartographer.py"))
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

    def test_missing_package_is_a_config_error(self):
        module = self.load()
        self.assertEqual(sys.path[0], self.site)
        with self.assertRaises(ConfigError) as cm:
            module.load_config(FakeConfig())
        self.assertIn(self.site, str(cm.exception))
        self.assertIn(os.path.join(self.plugin, "bin", "install.sh"), str(cm.exception))

    def test_loads_package_from_data_site(self):
        os.makedirs(os.path.join(self.site, "cartographer"))
        open(os.path.join(self.site, "cartographer", "__init__.py"), "w").close()
        with open(os.path.join(self.site, "cartographer", "extra.py"), "w") as f:
            f.write("def load_config(config):\n    return 'loaded'\n")
        module = self.load()
        self.assertEqual(module.load_config(FakeConfig()), "loaded")
        # loading twice doesn't add the folder twice
        self.load()
        self.assertEqual(sys.path.count(self.site), 1)


if __name__ == "__main__":
    unittest.main()
