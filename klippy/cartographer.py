# Loads the Cartographer3D Klippy plugin for the [cartographer] section.
#
# The cartographer3d-plugin package isn't installed into Klippy's Python: the
# plugin's install script puts it in <plugins>/.data/<id>/site, which is added
# to the import path here. This file is reached through a symlink in Kalico's
# klippy/plugins, so the plugin folder comes from its real path.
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

if importlib.util.find_spec("cartographer") is None:
    _MISSING = (
        "The Cartographer package isn't installed (looked in %s). Reinstall it with"
        " 'sh %s', then restart Klipper."
        % (SITE, os.path.join(_PLUGIN_DIR, "bin", "install.sh"))
    )

    def load_config(config):
        raise config.error(_MISSING)

else:
    from cartographer.extra import *  # noqa: F401,F403
    from cartographer.extra import load_config  # noqa: F401
