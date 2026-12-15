Autodiscovery
=============

PyLumerical requires Lumerical |supported_lum_release| or later to run. When you use a module in PyLumerical, the autodiscovery function first attempts to find the installation location in the following order:

1. **Direct selection**: You can directly specify the installation path after initializing PyLumerical using the :py:func:`~ansys.lumerical.core.set_lumerical_install` function.

   .. code-block::

      import ansys.lumerical.core as lumapi

      lumapi.set_lumerical_install(r"C:\Program Files\Lumerical\v261")

2. **Environment variable**: PyLumerical checks the ``LUMERICAL_HOME`` environment variable for the installation path, for example ``C:\Program Files\Lumerical\v271``, If found, this path is used.

   .. warning::

      An incorrect ``LUMERICAL_HOME`` is still used, PyLumerical does not fall back to the method below if it fails.

3. **Windows registry and Default installation paths**: PyLumerical examines the registry on Windows, the installation directory set by the Ansys Automated Installer, and the default installation paths. It then uses the newest compatible version it finds. The default installation paths are:
    - On Windows: ``C:\Program Files\Lumerical\``, ``C:\Program Files\Ansys Inc\``
    - On Linux: ``/opt/lumerical/``, ``~/Ansys/ansys_inc/``, ``/usr/ansys_inc/``, and ``/ansys_inc/``

When PyLumerical finds an installation path, it loads the ``lumapi`` module in the path.
If bundled ``lumopt2`` is present, PyLumerical enables ``import lumopt2`` and ``import ansys.lumerical.core.lumopt2`` directly without exposing unrelated modules from ``<install>/api/python``.

If PyLumerical can't find the installation path automatically, it emits a warning.
Set ``LUMERICAL_HOME`` before import and start a new Python session. Manual ``sys.path`` overrides for ``lumopt2`` are unsupported.

The functions below choose and locate the installation:

.. autosummary::
    :toctree: _autosummary

    ansys.lumerical.core.autodiscovery.locate_lumerical_install
    ansys.lumerical.core.autodiscovery.get_lumerical_api_python_path
    ansys.lumerical.core.set_lumerical_install