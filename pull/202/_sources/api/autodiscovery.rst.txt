Autodiscovery
=============

PyLumerical requires Lumerical |supported_lum_release| or later to run. PyLumerical loads the Python API (``lumapi``) from a Lumerical
installation the first time you use it, for example when you first use :class:`ansys.lumerical.core.FDTD`, import ``lumapi`` or
``lumopt2``, or run ``from ansys.lumerical.core import *``. It chooses the installation as follows:

1. **set_lumerical_install()**: If you called :func:`ansys.lumerical.core.set_lumerical_install` after importing PyLumerical, PyLumerical
   uses that installation.

2. **Environment variable**: Otherwise, if the ``LUMERICAL_HOME`` environment variable is set, PyLumerical uses that installation, even if a
   newer release is installed elsewhere. If it doesn't contain ``api/python/lumapi.py``, PyLumerical warns and doesn't load ``lumapi`` from
   any other installation.

3. **Newest installed release**: If neither is set, PyLumerical collects installations from these locations and uses the newest supported release
   that contains ``api/python/lumapi.py``:

   - The ``AWP_ROOT###`` environment variables set by the Ansys installer, such as ``AWP_ROOT271``, joined with ``Lumerical``.
   - On Windows, the ``installFolder`` value of the ``HKEY_LOCAL_MACHINE\SOFTWARE\ANSYS, Inc.\Lumerical v###`` and
     ``HKEY_LOCAL_MACHINE\SOFTWARE\ANSYS, Inc.\Lumerical`` registry keys written by the installers.
   - The default installation paths, where ``v###`` is the release, such as ``v271``:

     - On Windows, with the Lumerical standalone installer: ``%ProgramFiles%\Lumerical\v###``
     - On Windows, with the Ansys installer: ``%ProgramFiles%\ANSYS Inc\v###\Lumerical``
     - On Linux, with the Lumerical standalone installer: ``/opt/lumerical/v###``
     - On Linux, with the Ansys installer: ``/usr/ansys_inc/v###/Lumerical``, ``/ansys_inc/v###/Lumerical``, and
       ``~/Ansys/ansys_inc/v###/Lumerical``

When PyLumerical finds an installation path, it loads the ``lumapi`` module shipped in ``<install>/api/python/lumapi.py``. PyLumerical doesn't
install its own copy of ``lumapi``, so the Python API always matches the installed Lumerical release. The loaded module is available as
``import lumapi`` and ``import ansys.lumerical.core.lumapi``, and the interface classes, such as :class:`ansys.lumerical.core.FDTD`, are
available directly from ``ansys.lumerical.core``.

If bundled ``lumopt2`` is present, PyLumerical enables ``import lumopt2`` and ``import ansys.lumerical.core.lumopt2`` directly without
exposing unrelated modules from ``<install>/api/python``.

To choose a specific installation, either set ``LUMERICAL_HOME`` before using ``lumapi``, or call
:func:`ansys.lumerical.core.set_lumerical_install` after importing PyLumerical:

.. code:: python

    import ansys.lumerical.core as lumapi

    lumapi.set_lumerical_install(r"C:\Program Files\Lumerical\v261")

    with lumapi.FDTD(hide=True) as fdtd:
        ...

After ``lumapi`` is loaded, the installation can't change in the same Python session, because the loaded ``lumapi`` and its interop library
belong to one Lumerical release. To use another release, start a new Python session or use a separate process.
``InteropPaths.setLumericalInstallPath()`` raises an error for any installation other than the loaded one, and ``importlib.reload()``
keeps the loaded ``lumapi`` module unchanged.

If PyLumerical can't find an installation that contains ``api/python/lumapi.py``, the first use of ``lumapi`` emits a warning and the interface
classes aren't available. For example, ``from ansys.lumerical.core import FDTD`` raises an ``ImportError``. Choose an installation with
:func:`ansys.lumerical.core.set_lumerical_install` or ``LUMERICAL_HOME`` and try again. Manual ``sys.path`` overrides for ``lumapi`` and
``lumopt2`` are unsupported.

The functions below choose and locate the installation:

.. autosummary::
    :toctree: _autosummary

    ansys.lumerical.core.set_lumerical_install
    ansys.lumerical.core.autodiscovery.locate_lumerical_install
    ansys.lumerical.core.autodiscovery.get_lumerical_api_python_path
    ansys.lumerical.core.autodiscovery.get_lumapi_path
