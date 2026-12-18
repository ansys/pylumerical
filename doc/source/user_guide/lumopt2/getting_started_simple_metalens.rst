.. grid:: 1 2 2 2

    .. grid-item::

        .. button-link:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
            :color: secondary
            :shadow:
            :align: center

            :octicon:`download` Download Python Script (.py)


    .. grid-item::

        .. button-link:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.fsp
            :color: secondary
            :shadow:
            :align: center

            :octicon:`download` Download Simulation File (.fsp)

Getting started with lumopt2: simple metalens
==================================================

This article discusses the usage of the lumopt2 inverse design module in Lumerical FDTD for a basic parametric optimization.

Using a basic metalens formed by a 3x3 array of pillars, this example highlights key functionalities of the lumopt2 module and walks you through the steps necessary to create and run a simple optimization.
The simulation file and script associated with this example can be downloaded using the download buttons above.

Prior to working through the example, please ensure that lumopt2 is successfully set up and importable as seen from the :doc:`introduction <../photonic_inverse_design_with_lumopt2>` page.

Base simulation file
--------------------
The base simulation file consists of an array of 9 silicon cylinders, arranged in a 3x3 array, embedded in an silicon oxide substrate. Each cylinder has a fixed height, but the radius can vary within set bounds for optimization. This structure mimics a simple metalens arrangements with cylindrical meta-atoms.

.. image:: ../../_static/images/lumopt2_3x3pillar/pillar_schematic.png
    :align: center
    :alt: Schematic of the 3x3 pillar structure

A Gaussian source illuminates the metalens from above.
The optimization aims to maximize the field intensity in a central region of a plane below the metalens captured by the focus monitor, while minimizing the reflection behind the source captured by the reflection monitor.
This drives the metalens to focus the beam onto the target region.

.. image:: ../../_static/images/lumopt2_3x3pillar/sim_setup.png
    :align: center
    :scale: 75%
    :alt: Simulation setup showing the 3x3 pillar structure with source and monitor.

The attached Lumerical FDTD project (.fsp) file contains the already set up base simulation, with a `simulation region <https://optics.ansys.com/hc/en-us/articles/360034382534-FDTD-solver-Simulation-Object>`__, `gaussian source <https://optics.ansys.com/hc/en-us/articles/360034382854-Plane-wave-and-beam-source-Simulation-object>`__, `cylinder geometries <https://optics.ansys.com/hc/en-us/articles/360034901513-Circle-Simulation-Object>`__, as well as `field region objects <https://optics.ansys.com/hc/en-us/articles/36967414684947-Field-Region-Simulation-object>`__ that are used in the figure of merit.

This example omits the details in setting up the base simulation file, but you can do this by using the `FDTD GUI interface <https://optics.ansys.com/hc/en-us/articles/360033154434-FDTD-product-reference-manual>`__, via the `Lumerical Scripting Language <https://optics.ansys.com/hc/en-us/articles/360037228834-Lumerical-scripting-language-By-category>`__, via :doc:`PyLumerical <../index>`, or a combination thereof. You can pre-configure your simulation as done in this example or choose to set up the simulation along side your lumopt2 optimization script.

.. tip::
    For lumopt2 optimizations, specific objects, such as `field region <https://optics.ansys.com/hc/en-us/articles/36967414684947-Field-Region-Simulation-object>`__ or `ports <https://optics.ansys.com/hc/en-us/articles/360034382554-Ports-FDTD-Simulation-Object>`__ are required for setting up the figure-of-merit.

Importing libraries
-------------------

To start using lumopt2, use the following import statement.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: import ansys.lumerical.core.lumopt2
    :end-at: import ansys.lumerical.core.lumopt2
    :lineno-match:

The lumopt2 module exposes various important classes and functions directly from the top level namespace. For a full list of available functions, and for module level descriptions, refer to the :doc:`API reference <../../api/lumopt2/index>`.

If you are running this example in the Lumerical scripting environment, comment the import statement above, and un-comment the following import statement.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: # import lumopt2 as lmpt
    :end-at: # import lumopt2 as lmpt
    :lineno-match:

Optimization region setup
------------------------------

Define the optimization region using the :py:class:`~lumopt2.utils.common.Box` class.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-after: ## OPTIMIZATION REGION ##
    :end-before: ## PARAMETRIZATION ##
    :lineno-match:

This defines a box with 1 micron side length in the x and y-diirections, and a height of 750 nm in the z-direction, covering the area where the pillar geometry is expected to change.

.. note::

    Ensure that your optimization region fully contains all possible changes to the geometry during optimization.

Parametrization setup
----------------------

Link each cylinder radius to the optimization using the :py:class:`~lumopt2.parametrization.parametrization.Parametrization`, which maps arbitrary parameters in the optimization problem to properties of pre-existing Lumerical objects.
This class is the most general way to parametrize a design in lumopt2, and does not rely on geometry-specific operations like :py:class:`~lumopt2.parametrization.closed_curve.ClosedCurve`.

.. tip::

    For an example of setting up a parametric optimization using the :py:class:`~lumopt2.parametrization.closed_curve.ClosedCurve`, see the :doc:`L-bend example <getting_started_l_bend>`.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-after: ## PARAMETRIZATION ##
    :end-before: ## INITIAL PARAMETERS ##
    :lineno-match:

Define the bounds for each cylinder.
Here the bounds variable defines the lower and upper bound for each pillar individually. For simplicity, the same bounds are used for all pillars, by defining the tuple ``(lower_bound, upper_bound)`` and repeating it in a list for the total number of pillars.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: bounds =
    :end-before: def param_func(
    :lineno-match:

The :py:class:`~lumopt2.parametrization.parametrization.Parametrization` class takes in a function, ``param_func`` that maps between the optimization parameters and the Lumerical object properties.
The function needs to map a parameter array to a dictionary, such that the keys correspond to the object properties in the Lumerical simulation, and the values are calculated from elements in the parameter array.
The mapping function is as follows.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: def param_func(
    :end-before: parametrization = lmpt.Parametrization(
    :lineno-match:

For this problem, the function generates a dictionary by enumerating through the input parameter array.
The keys are in the format of ``cyl{idx}::radius``, where the field prior to ``::``, such as ``cyl0``, ``cyl1``, corresponds to the Lumerical object names as set up in the simulation file, and the field after ``::`` corresponds to the name of the object property.
If you set up objects in a group, the format is ``group_name::object_name::property_name``.

.. tip::

    You can check the list of property names for an object with the `getnamed <https://optics.ansys.com/hc/en-us/articles/360034408574-getnamed-Script-command>`__ command, or through the GUI.

Finally, create the ``parametrization`` class by passing in the function that generates the map, the bounds, and the optimization region from earlier.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: parametrization = lmpt.Parametrization(
    :end-before: ## INITIAL PARAMETERS ##
    :lineno-match:


Figure of merit setup
---------------------

As explained before, the target of this optimization example is to maximize the field intensity at a "focus" region while minimizing reflection.
This is achieved by using two field region monitors, one for the "focus" region and one behind the source to measure the reflected power.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-after: ## FIGURE OF MERIT ##
    :end-before: fom = lmpt.Fom(
    :lineno-match:

Here, the code defines the two simulation results using the :py:class:`~lumopt2.fom.simulation_results.FieldResults` class, which takes in the name of a field region object, ``focus`` or ``reflect``, the result to extract, ``transmission``, and the wavelength to extract the field at, which is 940nm.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: intensity_focus = lmpt.FieldResults(
    :end-before: def custom_fct(
    :lineno-match:

Next, the two simulation results must be combined into a single figure of merit value, which is accomplished through a custom function.
For this example, the figure of merit is defined with the transmission of the "focus" region divided by one plus the transmission of the "reflect" region.
The ``transmission`` metric measures source-normalized power through the field region in the direction of the monitor normal. Hence, for downward power in the "focus" region, a negative sign is added.

The function assumes a list of numbers as input, which are the simulation results ``intensity_focus`` and ``intensity_reflect`` in this case.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: def custom_fct(
    :end-before: fom = lmpt.Fom(
    :lineno-match:

Finally, create the figure of merit using :py:func:`~lumopt2.fom.fom.Fom`, with the first argument as the list of results, and the second argument as the function defined earlier to convert the results to an optimization target.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: fom = lmpt.Fom(
    :end-before: ## PROJECT CONFIGURATION ##
    :lineno-match:

.. note::

    The field region object only accepts a single wavelength, but you can use :ref:`multiple configurations <multi-sim-config>` for multiple wavelengths. The :py:class:`~lumopt2.fom.simulation_results.PortResults` class does support multiple wavelengths directly. See the :doc:`L-bend example <getting_started_l_bend>` for more details.

Project setup
-------------

Now that the base simulation, parametrization, and figure of merit are defined, combine them all in an optimization project using the :py:class:`~lumopt2.core.project.Project` class.
In addition, the :py:class:`~lumopt2.core.project.Project` class can also be used to specify how the FDTD simulations are run via the ``fdtd_session`` and ``runner`` parameters.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-after: ## PROJECT CONFIGURATION ##
    :end-before: ## VALIDATION ##
    :lineno-match:

Here, the base simulation is set up via the pre-existing .fsp file, and the parametrization and figure of merit are set up as seen from previous sections. The FDTD session defined by :py:class:`~lumopt2.core.fdtd_session.FdtdSession` specifies that the FDTD GUI will remain hidden to avoid FDTD windows popping up during the optimization.
Finally, the local runner defined by :py:class:`~lumopt2.utils.runner.LocalRunner` specifies that the first CPU resource enabled in the `FDTD Resource Configuration <https://optics.ansys.com/hc/en-us/articles/360058790674-Resource-configuration-elements-and-controls>`__ will be used. Use "GPU" or no argument to use the first GPU resource instead.

.. tip::

    If you have a `compatible GPU <https://optics.ansys.com/hc/en-us/articles/17518942465811-Getting-started-with-running-FDTD-on-GPU>`__, use ``runner=lmpt.LocalRunner("GPU")`` to speed up the optimization.

Validate and run optimization
-----------------------------

After setting up all the optimization components, run ``project.visualize_fom(params=params)`` to validate that the set up is valid, and compute the figure of merit for the initial design.

At this point, the console launches FDTD, and displays the value of the figure of merit.

After confirming that the set up is correct, press enter to continue with running the optimization.

.. tip::

    Validation functions in ``lumopt2`` typically prompt you to press Enter to continue, giving you a chance to check the results before continuing.

.. code-block:: bash

    XX:XX:XX - INFO - FDTD version '8.36.4697' meets the minimum requirement.
    XX:XX:XX - INFO - Generating optimization project...
    XX:XX:XX - INFO - Grabbing the FoM from forward
    XX:XX:XX - INFO - FoM value is: 0.036451545121880397
    XX:XX:XX - INFO - FDTD version '8.36.4697' meets the minimum requirement.
    XX:XX:XX - INFO - Opened 1 FDTD CAD window(s) with the completed forward simulation. Inspect the CAD, then press Enter in this terminal to close those windows and continue.
    Press Enter to continue...

In the FDTD window that opens, you can confirm that the simulation region is in the right position using the ``optimization_mesh``, ``optimization_dft``, and ``optimization_index`` objects.

.. image:: ../../_static/images/lumopt2_3x3pillar/sim_validation.png
    :align: center
    :scale: 75%
    :alt: FDTD simulation window showing the optimization region and monitors.

After this validation, the optimization object is set up using the :py:class:`~lumopt2.core.project.Project` class from earlier, the :py:class:`~lumopt2.optimizer.scipy_optimizer.ScipyOptimizer` class for defining the optimization algorithm, and the :py:class:`~lumopt2.utils.graphical_visualizer.GraphicalVisualizer` class for configuring the data displayed during optimization.
The :py:class:`~lumopt2.optimizer.scipy_optimizer.ScipyOptimizer` class takes in the optimization bounds, the maximum number of iterations, and the tolerance for convergence. These are passed to the default recommended optimizer in the `scipy <https://scipy.org/>`__ python library, which is L-BFGS-B.
For further discussions on optimizers, see the :ref:`optimizer section of the optimization session article <optimization-session-optimizers>`.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-after: ## OPTIMIZATION ##
    :end-before: result = optimization.run(
    :lineno-match:

Finally, use the ``optimization.run()`` method to start the optimization.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: result = optimization.run(
    :end-before: # Save final design
    :lineno-match:

When the optimization starts, the console outputs the current progress, and a matplotlib window opens to visualize results for each iteration. A new folder is also created to store the optimization results with the name format ``lumopt2_project_<time_stamp>``.

The optimization in this example is set to run for a maximum of 15 iterations. After each iteration, the plot updates and shows the current figure of merit value, as well as the L2 norm of the parameter gradient, calculated as :math:`\sqrt{\sum_i (\frac{\partial \text{FoM}}{\partial \text{Param}_i})^2}`.

.. tip::

    You can customize the visualizer to display different metrics. For more information, see :doc:`callback article <callbacks>`.

Results
--------

After the optimization finishes, the final optimized parameters are displayed in the console along with the final figure of merit.

.. code-block:: bash

    XX:XX:XX - INFO - ============================================================
    XX:XX:XX - INFO - Optimization completed
    XX:XX:XX - INFO - Final FOM: 0.039551
    XX:XX:XX - INFO - Total iterations: 15
    XX:XX:XX - INFO - Stopping reason: STOP: TOTAL NO. OF ITERATIONS REACHED LIMIT
    XX:XX:XX - INFO - ============================================================
    XX:XX:XX - INFO - Saved optimization plot to file:///D:/PyLumerical/pylumerical/doc/source/_static/simulation_examples/lumopt2_3x3pillar/lumopt2_project_20261209_101916/optimization_plot_iter_0015.png
    XX:XX:XX - INFO - Best parameters (9 values):
    XX:XX:XX - INFO -   [ 7.07104840e-08,  8.26333613e-08,  7.15359268e-08, ...,  7.07075391e-08,
    XX:XX:XX - INFO -     8.26120161e-08,  7.15328684e-08]

The following command is ran to save the final design to a new Lumerical FDTD project file.

.. literalinclude:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
    :language: python
    :start-at: # Save final design
    :lineno-match:

.. tip::

    The final design is also available in the ``fwd_default.fsp`` file in the results folder. You can also use the ``store_all_simulations`` flag in :py:class:`~lumopt2.core.optimization.Optimization` to store all intermediate steps.

The final optimization plot is as follows. The figure of merit improves only slightly, because there are only 9 design parameters in this simple example.

.. image:: ../../_static/images/lumopt2_3x3pillar/final_optimization_results.png
    :align: center
    :width: 80%
    :alt: Optimization plot showing the figure of merit and gradient norm over the course of the optimization.

Further resources
-----------------

After completing this example, further explore lumopt2 using the following pages.

.. grid:: 2 2 3 3

    .. grid-item-card:: lumopt2 user guide
        :link: ../photonic_inverse_design_with_lumopt2
        :link-type: doc

        Reference for key concepts in lumopt2 in further detail.

    .. grid-item-card:: lumopt2 API reference
        :link: ../../api/lumopt2/index
        :link-type: doc

        Full API reference for lumopt2, including all available classes and functions.

    .. grid-item-card:: L-Bend example
        :link: getting_started_l_bend
        :link-type: doc

        Learn about the workflow for photonic integrated circuit through a more complex example with an L-bend.

.. grid:: 1 2 2 2

    .. grid-item::

        .. button-link:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.py
            :color: secondary
            :shadow:
            :align: center

            :octicon:`download` Download Python Script (.py)


    .. grid-item::

        .. button-link:: ../../_static/simulation_examples/lumopt2_3x3pillar/metalens_3x3.fsp
            :color: secondary
            :shadow:
            :align: center

            :octicon:`download` Download Simulation File (.fsp)

..