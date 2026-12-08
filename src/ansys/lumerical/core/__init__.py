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

import functools
import importlib.abc
import importlib.util
import os
from pathlib import Path
import sys
import threading
import warnings

from . import autodiscovery

_INSTALL_NOT_FOUND_MESSAGE = (
    "Lumerical installation not found. Call ansys.lumerical.core.set_lumerical_install() with the "
    "Lumerical installation directory, or set the LUMERICAL_HOME environment variable, before using lumapi."
)

_LUMAPI_NOT_FOUND_MESSAGE = (
    "The Lumerical installation at {install_dir} does not contain 'api/python/lumapi.py'. "
    "Set the LUMERICAL_HOME environment variable to a valid Lumerical installation directory, "
    "or unset it to use the newest installed release."
)

_CHOSEN_LUMAPI_NOT_FOUND_MESSAGE = (
    "The Lumerical installation at {install_dir}, chosen with ansys.lumerical.core.set_lumerical_install(), does not contain 'api/python/lumapi.py'."
)

_LUMAPI_EXPORTS = ("DEVICE", "FDTD", "INTERCONNECT", "MODE", "InteropPaths", "SimObject", "SimObjectId", "SimObjectResults")
"""Names from the installed ``lumapi`` module made available in the top-level namespace."""

__all__ = ["autodiscovery", "set_lumerical_install", *_LUMAPI_EXPORTS]

_install_dir = None
"""Installation chosen with :func:`set_lumerical_install`, or ``None`` to locate one when ``lumapi`` is first used."""

_lumapi_module = None
"""The ``lumapi`` module loaded from the Lumerical installation, or ``None`` if it was not loaded."""

_lumapi_spec = None
"""Spec of the loaded ``lumapi`` module, restored after ``import lumapi`` or ``importlib.reload()`` replaces it."""

_lumapi_unavailable_message = _INSTALL_NOT_FOUND_MESSAGE
"""Reason ``lumapi`` could not be loaded, used in errors raised on access to its names."""

_lumapi_lock = threading.RLock()
"""Serializes loading ``lumapi`` so that concurrent first uses load it once."""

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
    # Publish the module only once it's fully executed, because ``import lumapi`` in another
    # thread returns whatever is in sys.modules without waiting for the loading lock.
    spec.loader.exec_module(lumapi_module)
    sys.modules["lumapi"] = lumapi_module
    return lumapi_module


def _bind_lumapi_exports(lumapi_module):
    """Expose common ``lumapi`` names in the ``ansys.lumerical.core`` namespace."""
    global _lumapi_module
    for name in _LUMAPI_EXPORTS:
        if hasattr(lumapi_module, name):
            globals()[name] = getattr(lumapi_module, name)
    _lumapi_module = lumapi_module


def _warn_lumapi_unavailable(message):
    """Record why ``lumapi`` is unavailable and warn the user."""
    global _lumapi_unavailable_message
    _lumapi_unavailable_message = message
    # ``from ansys.lumerical.core import FDTD`` replaces the AttributeError raised by
    # __getattr__ with a generic ImportError, so the warning is the only place the reason shows.
    if sys.version_info >= (3, 12):
        # Point at the user's code past the frames of this package, wherever lumapi is first used.
        warnings.warn(message, stacklevel=2, skip_file_prefixes=(str(Path(__file__).parent),))
    else:
        warnings.warn(message, stacklevel=4)


def _guard_install_path_setter(lumapi_module, install_dir):
    """Make ``InteropPaths.setLumericalInstallPath()`` raise for any installation other than ``install_dir``.

    The loaded ``lumapi.py`` belongs to ``install_dir``, so pointing the interop library at another
    installation would mix two Lumerical releases in one process.
    """
    interop_paths = getattr(lumapi_module, "InteropPaths", None)
    original_setter = getattr(interop_paths, "setLumericalInstallPath", None)
    if original_setter is None:
        return

    @functools.wraps(original_setter)
    def setLumericalInstallPath(cls, lumerical_path):  # noqa: N802
        if _normalize_path(lumerical_path) != _normalize_path(install_dir):
            raise RuntimeError(
                f"InteropPaths.setLumericalInstallPath() can't switch to {lumerical_path} because PyLumerical "
                f"loaded lumapi from the Lumerical installation at {install_dir}. To choose the installation, call "
                "ansys.lumerical.core.set_lumerical_install() before using lumapi, or set the LUMERICAL_HOME "
                "environment variable."
            )
        original_setter.__func__(cls, lumerical_path)

    interop_paths.setLumericalInstallPath = classmethod(setLumericalInstallPath)


def set_lumerical_install(install_dir):
    r"""Choose the Lumerical installation that PyLumerical loads ``lumapi`` from.

    Call this function after importing PyLumerical and before using ``lumapi``, for example
    before the first use of :class:`ansys.lumerical.core.FDTD`. It takes precedence over the
    ``LUMERICAL_HOME`` environment variable and autodiscovery. Once ``lumapi`` is loaded, the
    installation can't change in the same Python session.

    Parameters
    ----------
    install_dir : str or os.PathLike
        Lumerical installation directory, which contains ``api/python/lumapi.py``.

    Raises
    ------
    FileNotFoundError
        If ``install_dir`` doesn't contain ``api/python/lumapi.py``.
    RuntimeError
        If ``lumapi`` was already loaded from a different installation.

    Examples
    --------
    >>> import ansys.lumerical.core as lumapi
    >>> lumapi.set_lumerical_install(r"C:\Program Files\Lumerical\v261")  # doctest: +SKIP
    >>> fdtd = lumapi.FDTD(hide=True)  # doctest: +SKIP
    """
    global _install_dir
    lumapi_path = autodiscovery.get_lumapi_path(install_dir)
    if lumapi_path is None:
        raise FileNotFoundError(f"The Lumerical installation at {install_dir} does not contain 'api/python/lumapi.py'.")

    with _lumapi_lock:
        if _lumapi_module is not None and _normalize_path(_lumapi_module.__file__) != _normalize_path(lumapi_path):
            raise RuntimeError(
                f"PyLumerical already loaded lumapi from {_lumapi_module.__file__}. To use the Lumerical installation "
                f"at {install_dir}, start a new Python session and call set_lumerical_install() before using lumapi."
            )
        _install_dir = str(Path(install_dir).resolve())


def _ensure_lumapi_loaded():
    """Load ``lumapi`` from the chosen or discovered installation on first use.

    Returns
    -------
    module or None
        The loaded ``lumapi`` module, or ``None`` if no installation with ``lumapi.py`` was found.
        A failed attempt isn't cached, so a later call can succeed after the installation is chosen.
    """
    global _lumapi_spec
    with _lumapi_lock:
        if _lumapi_module is not None:
            return _lumapi_module

        if _install_dir is not None:
            install_dir = _install_dir
            lumapi_not_found_message = _CHOSEN_LUMAPI_NOT_FOUND_MESSAGE
        else:
            try:
                install_dir = autodiscovery.locate_lumerical_install()
            except RuntimeError as exc:
                _warn_lumapi_unavailable(f"{exc} {_INSTALL_NOT_FOUND_MESSAGE}")
                return None
            lumapi_not_found_message = _LUMAPI_NOT_FOUND_MESSAGE
        if install_dir is None:
            _warn_lumapi_unavailable(_INSTALL_NOT_FOUND_MESSAGE)
            return None

        lumapi_path = autodiscovery.get_lumapi_path(install_dir)
        if lumapi_path is None:
            _warn_lumapi_unavailable(lumapi_not_found_message.format(install_dir=install_dir))
            return None

        bundled_lumopt2_package_dir = _get_bundled_lumopt2_package_dir(install_dir)
        if bundled_lumopt2_package_dir is not None:
            _validate_lumopt2_origin(bundled_lumopt2_package_dir)

        lumapi_module = _load_lumapi(lumapi_path)
        _guard_install_path_setter(lumapi_module, install_dir)
        if bundled_lumopt2_package_dir is not None:
            _install_bundled_lumopt2_finder(bundled_lumopt2_package_dir)
        _lumapi_spec = lumapi_module.__spec__
        # Bind last: once _lumapi_module is set, other threads treat loading as finished.
        _bind_lumapi_exports(lumapi_module)
        return lumapi_module


def __getattr__(name):
    """Load ``lumapi`` on first use of one of its names, or raise a descriptive error if it can't be loaded."""
    if name in _LUMAPI_EXPORTS:
        lumapi_module = _ensure_lumapi_loaded()
        if lumapi_module is None:
            raise AttributeError(f"'{name}' is not available because the Lumerical Python API (lumapi) was not loaded. {_lumapi_unavailable_message}")
        if name in globals():
            return globals()[name]
        raise AttributeError(f"'{name}' is not provided by the lumapi module at {getattr(lumapi_module, '__file__', '<unknown>')}.")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    """List the ``lumapi`` names with the module attributes, before ``lumapi`` is loaded too."""
    return sorted(set(globals()) | set(_LUMAPI_EXPORTS))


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


class _LumapiFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Load ``lumapi`` from the Lumerical installation when ``import lumapi`` or ``import lumopt2`` is its first use."""

    def find_spec(self, fullname, path, target=None):
        """Return a spec for ``lumapi``, and the bundled ``lumopt2`` spec once ``lumapi`` is loaded."""
        if fullname == "lumapi":
            return importlib.util.spec_from_loader(fullname, self)
        if fullname == "lumopt2" and _ensure_lumapi_loaded() is not None:
            for finder in sys.meta_path:
                if isinstance(finder, _BundledLumopt2Finder):
                    return finder.find_spec(fullname, path, target)
        return None

    def create_module(self, spec):
        """Return the ``lumapi`` module loaded from the installation."""
        lumapi_module = _ensure_lumapi_loaded()
        if lumapi_module is None:
            raise ModuleNotFoundError(
                f"Could not import 'lumapi' because the Lumerical Python API (lumapi) was not loaded. {_lumapi_unavailable_message}",
                name="lumapi",
            )
        return lumapi_module

    def exec_module(self, module):
        """Restore the spec and loader of the module, which was executed when it was loaded from the installation.

        ``importlib.reload()`` also ends here, so it keeps the loaded module as it is. Running ``lumapi.py``
        again would replace the classes bound in ``ansys.lumerical.core`` and the installation path guard.
        """
        module.__spec__ = _lumapi_spec
        module.__loader__ = _lumapi_spec.loader


if not any(isinstance(finder, _LumapiFinder) for finder in sys.meta_path):
    sys.meta_path.insert(0, _LumapiFinder())
