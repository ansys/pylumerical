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

"""Autodiscover the Lumerical installation directory."""

import ntpath
import os
from pathlib import Path
import platform
import re

__min_supported_lum_release__ = {"year": 22, "release": 1}
"""
Supports Lumerical 2022R1 release and later.
"""

_MIN_SUPPORTED_RELEASE = __min_supported_lum_release__["year"] * 10 + __min_supported_lum_release__["release"]
_RELEASE_DIR_PATTERN = re.compile(r"v(\d{3})", re.IGNORECASE)
_AWP_ROOT_PATTERN = re.compile(r"AWP_ROOT(\d{3})", re.IGNORECASE)
_REGISTRY_PATH = r"SOFTWARE\ANSYS, Inc."
_REGISTRY_SUBKEY_PATTERN = re.compile(r"Lumerical(?: v(\d{3}))?", re.IGNORECASE)


def get_lumerical_api_python_path(lumerical_install_dir):
    """Get the Python API directory for a Lumerical installation.

    Parameters
    ----------
    lumerical_install_dir : str or Path or None
        Path to the Lumerical installation directory.

    Returns
    -------
    str or None
        Absolute path to ``api/python`` if it exists, otherwise ``None``.
    """
    if lumerical_install_dir is None:
        return None

    api_python_dir = Path(lumerical_install_dir, "api", "python")
    if api_python_dir.is_dir():
        return str(api_python_dir.resolve())

    return None


def get_lumapi_path(lumerical_install_dir):
    """Get the path of the ``lumapi.py`` file shipped with a Lumerical installation.

    Parameters
    ----------
    lumerical_install_dir : str or Path or None
        Path to the Lumerical installation directory.

    Returns
    -------
    str or None
        Absolute path to ``api/python/lumapi.py`` if it exists, otherwise ``None``.
    """
    api_python_path = get_lumerical_api_python_path(lumerical_install_dir)
    if api_python_path is None:
        return None

    lumapi_path = Path(api_python_path, "lumapi.py")
    if lumapi_path.is_file():
        return str(lumapi_path)

    return None


def _default_install_locations():
    """Return the ``[base, suffix]`` pairs whose ``<base>/v###/<suffix>`` directories are searched."""
    if platform.system() == "Windows":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        return [[ntpath.join(program_files, "Lumerical"), ""], [ntpath.join(program_files, "ANSYS Inc"), "Lumerical"]]
    locations = [["/opt/lumerical", ""], ["/usr/ansys_inc", "Lumerical"], ["/ansys_inc", "Lumerical"]]
    try:
        locations.append([str(Path("~/Ansys/ansys_inc").expanduser()), "Lumerical"])
    except RuntimeError:
        # Raised when the home directory can't be determined, for example for a container user without a home.
        pass
    return locations


def _release_from_path(path):
    """Return the release number ``###`` of the last ``v###`` component of ``path``, or ``None``."""
    for part in reversed(re.split(r"[\\/]", str(path))):
        match = _RELEASE_DIR_PATTERN.fullmatch(part)
        if match:
            return int(match.group(1))
    return None


def _awp_root_install_dirs():
    """Return ``(release, <AWP_ROOT###>/Lumerical)`` for each ``AWP_ROOT###`` environment variable."""
    install_dirs = []
    for name, value in os.environ.items():
        match = _AWP_ROOT_PATTERN.fullmatch(name)
        if match and value:
            install_dirs.append((int(match.group(1)), str(Path(value, "Lumerical"))))
    return install_dirs


def _registry_install_dirs():
    r"""Return ``(release, installFolder)`` for each ``HKLM\SOFTWARE\ANSYS, Inc.\Lumerical[ v###]`` registry key."""
    import winreg  # Import winreg here to avoid errors on non-Windows platforms

    # Lumerical is 64-bit only, so read the 64-bit registry view even from a 32-bit Python.
    access = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    install_dirs = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _REGISTRY_PATH, 0, access) as ansys_key:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(ansys_key, index)
                except OSError:
                    break
                index += 1
                match = _REGISTRY_SUBKEY_PATTERN.fullmatch(subkey_name)
                if match is None:
                    continue
                try:
                    with winreg.OpenKey(ansys_key, subkey_name, 0, access) as lumerical_key:
                        install_folder, _ = winreg.QueryValueEx(lumerical_key, "installFolder")
                except OSError:
                    continue
                if not isinstance(install_folder, str):
                    continue
                # The Ansys installer writes the folder in double quotes.
                install_folder = install_folder.strip().strip('"')
                if not install_folder:
                    continue
                # The key without a release is never removed on uninstall and names the last release installed.
                release = int(match.group(1)) if match.group(1) else _release_from_path(install_folder)
                install_dirs.append((release, install_folder))
    except OSError:
        pass
    return install_dirs


def _default_install_dirs():
    """Return ``(release, <base>/v###/<suffix>)`` for each release directory in the default locations."""
    install_dirs = []
    for base, suffix in _default_install_locations():
        try:
            release_dirs = list(Path(base).iterdir())
        except OSError:
            continue
        for release_dir in release_dirs:
            match = _RELEASE_DIR_PATTERN.fullmatch(release_dir.name)
            if match and release_dir.is_dir():
                install_dirs.append((int(match.group(1)), str(Path(release_dir, suffix))))
    return install_dirs


def locate_lumerical_install():
    r"""
    Locate the Lumerical installation directory.

    This function returns the installation named by the ``LUMERICAL_HOME`` environment
    variable, or else the newest installed release of Lumerical software that ships
    ``api/python/lumapi.py``.

    Returns
    -------
    str or None
        The path to the Lumerical installation directory, or None if not found.

    Raises
    ------
    RuntimeError
        If ``LUMERICAL_HOME`` isn't set and the operating system is not Windows or Linux.

    Notes
    -----
        - If the LUMERICAL_HOME environment variable is set, returns it without searching, even if it doesn't
          contain ``api/python/lumapi.py``, so that the installation it names is never silently replaced.
        - Otherwise, collects candidate installations from the ``AWP_ROOT###`` environment variables
          (``<AWP_ROOT###>/Lumerical``), the ``HKLM\SOFTWARE\ANSYS, Inc.\Lumerical`` and
          ``HKLM\SOFTWARE\ANSYS, Inc.\Lumerical v###`` registry keys on Windows, and the default installation
          locations, and returns the newest supported release that contains ``api/python/lumapi.py``.
        - The default installation locations on Windows are ``%ProgramFiles%\Lumerical\v###`` and
          ``%ProgramFiles%\ANSYS Inc\v###\Lumerical``.
        - The default installation locations on Linux are ``/opt/lumerical/v###``, ``/usr/ansys_inc/v###/Lumerical``,
          ``/ansys_inc/v###/Lumerical``, and ``~/Ansys/ansys_inc/v###/Lumerical``.

    Examples
    --------
        Example 1: Use autodiscovery to locate a Lumerical installation in a default location.

        >>> import ansys.lumerical.core as lumapi
        >>> # use lumapi ...

        Example 2: Set the environment variable before using lumapi.

        >>> import os
        >>> os.environ["LUMERICAL_HOME"] = r"C:\Program Files\Lumerical\v252"
        >>> import ansys.lumerical.core as lumapi
        >>> # use lumapi ...

        Example 3: Choose the installation after importing the module.

        >>> import ansys.lumerical.core as lumapi
        >>> lumapi.set_lumerical_install(r"C:\Program Files\Lumerical\v252")  # doctest: +SKIP
        >>> # use lumapi ...

        If autodiscovery fails to find an installation, or the installation does not
        contain ``api/python/lumapi.py``, a :class:`UserWarning` is emitted when ``lumapi``
        is first used and the Lumerical interface classes are not available. Call
        :func:`ansys.lumerical.core.set_lumerical_install` or set the ``LUMERICAL_HOME``
        environment variable, and try again.
    """
    env_install_dir = os.environ.get("LUMERICAL_HOME")
    if env_install_dir:
        return env_install_dir

    if platform.system() == "Windows":
        candidates = _awp_root_install_dirs() + _registry_install_dirs() + _default_install_dirs()
    elif platform.system() == "Linux":
        candidates = _awp_root_install_dirs() + _default_install_dirs()
    else:
        raise RuntimeError("Unsupported operating system. Only Windows and Linux are supported.")

    lumerical_install_dir = None
    best_rank = None
    for release, install_dir in candidates:
        if release is not None and release < _MIN_SUPPORTED_RELEASE:
            continue
        # A registry folder without a ``v###`` component has an unknown release, so any known release is preferred.
        rank = -1 if release is None else release
        # Directories left behind by an uninstall have no lumapi.py and must not hide older installations.
        if (best_rank is None or rank > best_rank) and get_lumapi_path(install_dir) is not None:
            best_rank = rank
            lumerical_install_dir = install_dir

    return lumerical_install_dir
