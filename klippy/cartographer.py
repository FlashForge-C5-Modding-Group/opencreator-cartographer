# Loads the Cartographer3D Klippy plugin for the [cartographer] section.
#
# The cartographer3d-plugin package isn't installed into Klippy's Python: the
# plugin's install script puts it in <plugins>/.data/<id>/site, which is added
# to the import path here. This file is reached through a symlink in Kalico's
# klippy/plugins, so the plugin folder comes from its real path.
#
# Fluidd's and Mainsail's update button updates this plugin without running its
# install script, so the package can be older than the plugin needs. That is
# checked here, without the network, and shown as a Klipper warning.
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import importlib.util
import os
import sys

_PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
_PLUGIN_ID = os.path.basename(_PLUGIN_DIR)
SITE = os.path.join(os.path.dirname(_PLUGIN_DIR), ".data", _PLUGIN_ID, "site")

if SITE not in sys.path:
    sys.path.insert(0, SITE)

_INSTALL = os.path.join(_PLUGIN_DIR, "bin", "install.sh")

with open(os.path.join(_PLUGIN_DIR, "package-version")) as _f:
    _NEEDED = _f.read().strip()

if importlib.util.find_spec("cartographer") is None:
    _MISSING = (
        "The Cartographer package isn't installed (looked in %s). Reinstall it with"
        " 'sh %s', then restart Klipper." % (SITE, _INSTALL)
    )

    def load_config(config):
        raise config.error(_MISSING)

else:
    from cartographer import __version__ as _INSTALLED

    if _INSTALLED == _NEEDED:
        from cartographer.extra import load_config  # noqa: F401
    else:
        _MISMATCH = (
            "The Cartographer plugin needs version %s of its Python package, but %s is"
            " installed. Run 'sh %s' over SSH, then restart the Klipper service."
            % (_NEEDED, _INSTALLED, _INSTALL)
        )

        def load_config(config):
            # Any failure here may come from the wrong version, so say that first
            try:
                from cartographer.extra import load_config as load

                probe = load(config)
            except Exception as e:
                raise config.error("%s\n%s" % (_MISMATCH, e)) from e
            config.get_printer().lookup_object("configfile").runtime_warning(_MISMATCH)
            return probe
