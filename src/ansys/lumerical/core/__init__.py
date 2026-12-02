# Copyright (C) 2025 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Set up the imports for PyLumerical."""

import importlib.abc
import importlib.util
import os
from pathlib import Path
import sys
import warnings

from . import autodiscovery

_INSTALL_NOT_FOUND_MESSAGE = (
    "Lumerical installation not found. Set the LUMERICAL_HOME environment variable "
    "to the Lumerical installation directory and start a new Python session."
)

_LUMAPI_NOT_FOUND_MESSAGE = (
    "The Lumerical installation at {install_dir} does not contain 'api/python/lumapi.py'. "
    "Set the LUMERICAL_HOME environment variable to a valid Lumerical installation directory "
    "and start a new Python session."
)

_LUMAPI_EXPORTS = ("DEVICE", "FDTD", "INTERCONNECT", "MODE", "InteropPaths", "SimObject", "SimObjectId", "SimObjectResults")
"""Names from the installed ``lumapi`` module made available in the top-level namespace."""

_lumapi_module = None
"""The ``lumapi`` module loaded from the Lumerical installation, or ``None`` if it was not loaded."""

_lumapi_unavailable_message = _INSTALL_NOT_FOUND_MESSAGE
"""Reason ``lumapi`` could not be loaded, used in errors raised on access to its names."""

__version__ = "0.5.dev0"
"""Lumerical API version."""


def _normalize_path(path):
    """Normalize a path for robust comparisons."""
    normalized_path = str(Path(path).resolve())
    if sys.platform.startswith("win"):
        return normalized_path.casefold()
    return normalized_path


def _load_lumapi(lumapi_path):
    """Load ``lumapi.py`` from a Lumerical installation as the top-level ``lumapi`` module.

    If a ``lumapi`` module is already loaded from the same file, it is reused so that
    every importer shares one module (and one set of open sessions).
    """
    existing_lumapi_module = sys.modules.get("lumapi")
    if existing_lumapi_module is not None:
        existing_path = getattr(existing_lumapi_module, "__file__", None)
        if existing_path is not None and _normalize_path(existing_path) == _normalize_path(lumapi_path):
            return existing_lumapi_module
        raise RuntimeError(
            "A different 'lumapi' module is already loaded "
            f"({existing_path or '<unknown>'}). PyLumerical requires {lumapi_path}. "
            "Import ansys.lumerical.core before importing lumapi or lumopt2."
        )

    spec = importlib.util.spec_from_file_location("lumapi", lumapi_path)
    lumapi_module = importlib.util.module_from_spec(spec)
    sys.modules["lumapi"] = lumapi_module
    try:
        spec.loader.exec_module(lumapi_module)
    except BaseException:
        sys.modules.pop("lumapi", None)
        raise
    return lumapi_module


def _bind_lumapi_exports(lumapi_module):
    """Expose common ``lumapi`` names in the ``ansys.lumerical.core`` namespace."""
    global _lumapi_module
    _lumapi_module = lumapi_module
    for name in _LUMAPI_EXPORTS:
        if hasattr(lumapi_module, name):
            globals()[name] = getattr(lumapi_module, name)


def _warn_lumapi_unavailable(message):
    """Record why ``lumapi`` is unavailable and warn the user."""
    global _lumapi_unavailable_message
    _lumapi_unavailable_message = message
    # stacklevel=3 attributes the warning to the module body that calls
    # _bootstrap_lumerical_environment() at import time, instead of this helper.
    warnings.warn(message, stacklevel=3)


def __getattr__(name):
    """Raise a descriptive error when a ``lumapi`` name is used but ``lumapi`` was not loaded."""
    if name in _LUMAPI_EXPORTS:
        if _lumapi_module is None:
            raise AttributeError(f"'{name}' is not available because the Lumerical Python API (lumapi) was not loaded. {_lumapi_unavailable_message}")
        raise AttributeError(f"'{name}' is not provided by the lumapi module at {getattr(_lumapi_module, '__file__', '<unknown>')}.")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _get_bundled_lumopt2_package_dir(lumerical_install_dir):
    """Get bundled ``lumopt2`` package path from a Lumerical installation."""
    api_python_path = autodiscovery.get_lumerical_api_python_path(lumerical_install_dir)
    if api_python_path is None:
        return None

    lumopt2_package_dir = Path(api_python_path, "lumopt2")
    if lumopt2_package_dir.is_dir() and Path(lumopt2_package_dir, "__init__.py").is_file():
        return str(lumopt2_package_dir.resolve())

    return None


def _validate_lumopt2_origin(bundled_lumopt2_package_dir):
    """Ensure a preloaded ``lumopt2`` module comes from bundled package path."""
    existing_lumopt2_module = sys.modules.get("lumopt2")
    if existing_lumopt2_module is None:
        return

    existing_path = getattr(existing_lumopt2_module, "__file__", None)
    if existing_path is None:
        return

    # Compare with a trailing separator on the bundled directory so that sibling
    # directories sharing a prefix (e.g. ``.../lumopt2_backup``) are rejected.
    normalized_existing_path = _normalize_path(existing_path)
    normalized_bundled_prefix = _normalize_path(bundled_lumopt2_package_dir) + os.sep
    if not normalized_existing_path.startswith(normalized_bundled_prefix):
        raise RuntimeError(
            "A different 'lumopt2' module is already loaded "
            f"({existing_path}). PyLumerical requires the bundled module under {bundled_lumopt2_package_dir}. "
            "Remove custom lumopt2 path overrides and import ansys.lumerical.core first."
        )


class _BundledLumopt2Finder(importlib.abc.MetaPathFinder):
    """Resolve the top-level ``lumopt2`` package to the bundled Lumerical location.

    Only the top-level ``lumopt2`` package is handled here. The returned spec sets
    ``submodule_search_locations`` to the bundled package directory, so Python's
    standard :class:`importlib.machinery.PathFinder` loads any ``lumopt2.*`` submodule
    from that same directory. This keeps the finder minimal and follows the usual
    Python contract of returning ``None`` for names the finder does not own.
    """

    def __init__(self, bundled_lumopt2_package_dir):
        self._bundled_lumopt2_package_dir = Path(bundled_lumopt2_package_dir).resolve()
        self._bundled_api_python_dir = self._bundled_lumopt2_package_dir.parent

    def find_spec(self, fullname, path, target=None):
        """Return a spec for ``lumopt2`` only; defer submodules to the next finder."""
        if fullname != "lumopt2":
            return None

        init_file = Path(self._bundled_lumopt2_package_dir, "__init__.py")
        if not init_file.is_file():
            raise ModuleNotFoundError(
                f"Bundled 'lumopt2' package was not found under {self._bundled_api_python_dir}. This Lumerical installation may not include lumopt2."
            )

        return importlib.util.spec_from_file_location(
            fullname,
            str(init_file),
            submodule_search_locations=[str(self._bundled_lumopt2_package_dir)],
        )


def _install_bundled_lumopt2_finder(bundled_lumopt2_package_dir):
    """Register a finder that exposes bundled ``lumopt2`` only."""
    normalized_bundled_path = _normalize_path(bundled_lumopt2_package_dir)
    for index, finder in enumerate(sys.meta_path):
        if isinstance(finder, _BundledLumopt2Finder):
            existing_bundled_path = _normalize_path(str(finder._bundled_lumopt2_package_dir))
            if existing_bundled_path == normalized_bundled_path:
                return
            sys.meta_path.pop(index)
            break
    sys.meta_path.insert(0, _BundledLumopt2Finder(bundled_lumopt2_package_dir))


def _bootstrap_lumerical_environment():
    """Load ``lumapi`` from the Lumerical installation and enable bundled ``lumopt2``."""
    install_dir = autodiscovery.locate_lumerical_install()
    if install_dir is None:
        _warn_lumapi_unavailable(_INSTALL_NOT_FOUND_MESSAGE)
        return

    lumapi_path = autodiscovery.get_lumapi_path(install_dir)
    if lumapi_path is None:
        _warn_lumapi_unavailable(_LUMAPI_NOT_FOUND_MESSAGE.format(install_dir=install_dir))
        return

    bundled_lumopt2_package_dir = _get_bundled_lumopt2_package_dir(install_dir)
    if bundled_lumopt2_package_dir is not None:
        _validate_lumopt2_origin(bundled_lumopt2_package_dir)

    _bind_lumapi_exports(_load_lumapi(lumapi_path))

    if bundled_lumopt2_package_dir is not None:
        _install_bundled_lumopt2_finder(bundled_lumopt2_package_dir)


_bootstrap_lumerical_environment()
