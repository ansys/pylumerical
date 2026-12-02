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

import os
from pathlib import Path
import platform
import re
import warnings

__min_supported_lum_release__ = {"year": 22, "release": 1}
"""
Supports Lumerical 2022R1 release and later.
"""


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
        return [["C:\\Program Files\\Lumerical\\", ""], ["C:\\Program Files\\Ansys Inc\\", "Lumerical"]]
    return [["/opt/lumerical/", ""], [str(Path("~/Ansys/ansys_inc/").expanduser()), "Lumerical"]]


def locate_lumerical_install():
    r"""
    Locate the installation directory and interop library directory for Lumerical software.

    This function attempts to identify the most recent installation path of Lumerical
    software and its associated Python interop library directory based on the operating
    system and predefined directory structures.

    Returns
    -------
    str or None
        The path to the Lumerical installation directory, or None if not found.

    Raises
    ------
    RuntimeError
        If the operating system is not Windows or Linux.

    Notes
    -----
        - Checks the LUMERICAL_HOME environment variable first. If it points to an installation that contains
          ``api/python/lumapi.py``, uses it. Otherwise, emits a :class:`UserWarning` and continues searching.
        - On Windows, the function first searches the registry, then searches under "C:\\Program Files\\Lumerical\\" and
          "C:\\Program Files\\Ansys Inc\\Lumerical".
        - On Linux, the function searches under "/opt/lumerical/" and "~/Ansys/ansys_inc/Lumerical".

    Examples
    --------
        Example 1: Use autodiscovery to locate a Lumerical installation in a default location.

        >>> import ansys.lumerical.core as lumapi
        >>> # use lumapi ...

        Example 2: Set the environment variable before importing the module.

        >>> import os
        >>> os.environ["LUMERICAL_HOME"] = r"C:\Program Files\Lumerical\v252\"
        >>> import ansys.lumerical.core as lumapi
        >>> # use lumapi ...

        If autodiscovery fails to find an installation, or the installation does not
        contain ``api/python/lumapi.py``, a :class:`UserWarning` is emitted and the
        Lumerical interface classes are not available. Set the ``LUMERICAL_HOME``
        environment variable and start a new Python session.
    """
    lumerical_install_dir = None

    # Check for environment variable first
    env_install_dir = os.environ.get("LUMERICAL_HOME")
    if env_install_dir:
        if get_lumapi_path(env_install_dir) is not None:
            return env_install_dir
        warnings.warn(
            f"Ignoring LUMERICAL_HOME={env_install_dir!r} because it does not contain 'api/python/lumapi.py'. "
            "Searching the default installation locations instead.",
            stacklevel=2,
        )

    if platform.system() == "Windows":
        try:
            import winreg  # Import winreg here to avoid errors on non-Windows platforms

            reg_path = r"SOFTWARE\ANSYS, Inc.\Lumerical"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as key:
                install_folder, regtype = winreg.QueryValueEx(key, "installFolder")
                if get_lumapi_path(install_folder) is not None:
                    return install_folder
        except (FileNotFoundError, OSError):
            pass
    elif platform.system() != "Linux":
        raise RuntimeError("Unsupported operating system. Only Windows and Linux are supported.")

    # if not found in the environment variable or the registry, try to guess the installation path
    guess_base_and_suffix = _default_install_locations()

    # Find the latest installed version that is >= the required version
    latest_ver_year = __min_supported_lum_release__["year"]
    latest_ver_release = __min_supported_lum_release__["release"]

    for guess_base, suffix in guess_base_and_suffix:
        if Path(guess_base).exists():
            for candidate_dir in Path(guess_base).iterdir():
                if Path(candidate_dir, suffix).is_dir():
                    match = re.match(r"v(\d{2})(\d)", candidate_dir.name)
                    if match:
                        ver_year = int(match.group(1))
                        ver_maj = int(match.group(2))
                        is_newer = ver_year > latest_ver_year or (ver_year == latest_ver_year and ver_maj >= latest_ver_release)
                        # Directories left behind by an uninstall have no lumapi.py and must not hide older installations.
                        if is_newer and get_lumapi_path(Path(candidate_dir, suffix)) is not None:
                            latest_ver_year = ver_year
                            latest_ver_release = ver_maj
                            lumerical_install_dir = str(Path(candidate_dir, suffix))

    return lumerical_install_dir
