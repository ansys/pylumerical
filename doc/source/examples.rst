Examples
=========

You can use the examples below to get started with PyLumerical and learn its basic functionalities.

For discussion of PyLumerical concepts, see the :doc:`User guide <user_guide/index>`.

Simulation automation
----------------------

These examples demonstrates basic simulation automation using PyLumerical for various Lumerical products.

.. grid:: 2 2 3 3

   .. grid-item-card:: Session management
      :link: examples/Sessions_and_Objects/basic_session_management/basic_session_management
      :link-type: doc

      This example demonstrates how to initialize a local Lumerical session using PyLumerical.

   .. grid-item-card:: Basic FDTD simulation - Lumerical style commands
      :link: examples/Sessions_and_Objects/fdtd_example1_lsf/fdtd_example1_lsf
      :link-type: doc

      This example demonstrates how to set up a basic FDTD simulation with a Gaussian source and frequency-domain monitor.
      The example uses PyLumerical with workflows and syntax similar to the Lumerical Scripting Language.


   .. grid-item-card:: Basic FDTD simulation - Python style commands
      :link: examples/Sessions_and_Objects/fdtd_example1_pythonic/fdtd_example1_pythonic
      :link-type: doc

      This example demonstrates how to set up a basic FDTD simulation with a Gaussian source and frequency-domain monitor.
      This example uses PyLumerical with workflows and syntax that is more native to Python.

.. grid:: 2 2 3 3

   .. grid-item-card:: Basic MODE simulation - FDE Waveguide
      :link: examples/Single_Solver_Workflows/waveguide_FDE/waveguide_FDE
      :link-type: doc

      This example demonstrates how to set up a basic MODE simulation to calculate the supported modes of a waveguide.

   .. grid-item-card:: Basic HEAT simulation - Thermal Waveguide Tuner
      :link: examples/Single_Solver_Workflows/thermal_tuner_heat/thermal_tuner_heat
      :link-type: doc

      This example demonstrates how to set up and run a simple HEAT simulation to calculate the temperature profile for a thermal waveguide tuner.

   .. grid-item-card:: Using Structure and Analysis Groups - Photonic Crystal Bandstructure
      :link: examples/Single_Solver_Workflows/photonic_crystal_bandstructure/photonic_crystal_bandstructure
      :link-type: doc

      This example uses built-in Lumerical Structure and Analysis Groups to calculate the resonant frequencies of photonic
      crystals using FDTD. Lumerical's built-in sweep tool is used to calculate the full bandstructure.

.. grid:: 2 2 3 3

   .. grid-item-card:: Diffraction Grating (RCWA / FDTD)
      :link: examples/Single_Solver_Workflows/diffraction_grating_rcwa/diffraction_grating_rcwa
      :link-type: doc

      This example simulates a simple diffraction grating using RCWA, and verifies the results with FDTD simulations.

   .. grid-item-card:: Metalens (RCWA / FDTD)
      :link: examples/Multiple_Solver_Workflows/metalens_FDTD_with_projections/metalens_FDTD_with_projections
      :link-type: doc

      This example runs RCWA simulations to create a unit cell library and constructs a full metalens in FDTD.
      The full metalens is simulated using symmetric boundary conditions in FDTD. A top-down monitor collects the
      fields after the structures and far-field calculations are used to plot the focusing behavior.

   .. grid-item-card:: Basic INTERCONNECT simulation - Ring Resonator
      :link: examples/Single_Solver_Workflows/ring_resonator_interconnect/ring_resonator_interconnect
      :link-type: doc

      This example demonstrates how to set up a basic INTERCONNECT simulation to calculate the transmission spectrum of a ring resonator.

.. grid:: 2 2 3 3

   .. grid-item-card:: Grating Coupler
      :link: examples/Single_Solver_Workflows/grating_coupler/grating_coupler
      :link-type: doc

      This example demonstrates how to simulate a grating coupler connecting a single-mode fiber on the surface of a photonic chip to an integrated waveguide.

   .. grid-item-card:: Reflective Polarizer (STACK)
      :link: examples/Single_Solver_Workflows/reflective_polarizer/reflective_polarizer
      :link-type: doc

      This example demonstrates the optical response of a multilayer birefringent reflective polarizer using the STACK solver.
      It calculates the reflectance of p- and s-polarized light as a function of wavelength and incidence angle.
   .. grid-item-card:: Plasmonic Metasurface Color Filter
      :link: examples/Single_Solver_Workflows/plasmonic_metasurface/plasmonic_metasurface
      :link-type: doc

      This example uses GPU-accelerated FDTD simulations to calculate the transmission spectra and structural colors of a plasmonic metasurface.
      A nested sweep over the period and incident angle is used to generate a color map of the design space.

Photonic inverse design
------------------------

These examples focuses on the use of the ``lumopt2`` module for photonic inverse design.

.. grid:: 2 2 3 3

   .. grid-item-card:: Y-branch
      :link: examples/lumopt2/y_branch/pylumerical_y_branch
      :link-type: doc

      This example demonstrates the use of ``lumopt2`` for the inverse design of a Y-branch.
      It utilizes a custom function to enforce symmetric parametrization, and exports the final design to a GDSII file.

   .. grid-item-card:: Color Router
      :link: examples/lumopt2/color_router/color_router_pylumerical
      :link-type: doc

      This example uses ``lumopt2`` with multi-configuration for the inverse design of a color router lens.

   .. grid-item-card:: Y-branch shape optimization
      :link: examples/lumopt2/y_branch_shape_optimization/pylumerical_y_branch_shape
      :link-type: doc

      This example demonstrates the use of ``lumopt2`` for the shape optimization of a Y-branch, utilizing the gds of an existing y-branch.

.. grid:: 2 2 3 3

   .. grid-item-card:: Metalens with far-field FoM
      :link: examples/lumopt2/metalens_farfield/pylumerical_farfield_metalens_cis
      :link-type: doc

      This example demonstrates the use of ``lumopt2`` for the inverse design of a metalens with a far-field figure of merit.

   .. grid-item-card:: Y-branch on Ansys Cloud Burst Compute
      :link: examples/lumopt2/y_branch_burst/pylumerical_y_branch_burst
      :link-type: doc

      This example uses ``lumopt2`` for the inverse design of a Y-branch, running on Ansys Cloud Burst Compute.

.. toctree::
   :hidden:
   :caption: Simulation automation

   examples/Sessions_and_Objects/basic_session_management/basic_session_management
   examples/Sessions_and_Objects/fdtd_example1_lsf/fdtd_example1_lsf
   examples/Sessions_and_Objects/fdtd_example1_pythonic/fdtd_example1_pythonic
   examples/Single_Solver_Workflows/diffraction_grating_rcwa/diffraction_grating_rcwa
   examples/Multiple_Solver_Workflows/metalens_FDTD_with_projections/metalens_FDTD_with_projections
   examples/Single_Solver_Workflows/photonic_crystal_bandstructure/photonic_crystal_bandstructure
   examples/Single_Solver_Workflows/waveguide_FDE/waveguide_FDE
   examples/Single_Solver_Workflows/ring_resonator_interconnect/ring_resonator_interconnect
   examples/Single_Solver_Workflows/thermal_tuner_heat/thermal_tuner_heat
   examples/Single_Solver_Workflows/grating_coupler/grating_coupler
   examples/Single_Solver_Workflows/plasmonic_metasurface/plasmonic_metasurface
.. toctree::
   :hidden:
   :caption: Photonic inverse design

   examples/lumopt2/y_branch/pylumerical_y_branch
   examples/lumopt2/color_router/color_router_pylumerical
   examples/lumopt2/y_branch_shape_optimization/pylumerical_y_branch_shape
   examples/lumopt2/metalens_farfield/pylumerical_farfield_metalens_cis
   examples/lumopt2/y_branch_burst/pylumerical_y_branch_burst