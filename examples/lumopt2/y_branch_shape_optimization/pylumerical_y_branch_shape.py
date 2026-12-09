# # Inverse design of a y-branch using shape optimization in lumopt2
#
# Shape optimization of a Y-branch imported from GDS into a layer builder object.
#
# Based on the Lumerical application gallery article
# [Y branch](https://optics.ansys.com/hc/en-us/articles/360042800353-Y-branch).
#
# The example can run the same optimization in two ways, selected by
# ``USE_SIMPLIFIED_SETUP``:
#
# - Simplified: one call to ``lmpt.optimize_shape``.
# - Full setup: the usual explicit setup with ``LayoutShape``, ``Project`` and ``Optimization``.
#
# Both paths share the simulation, design region, figure of merit, design
# rules, optimizer settings and visualizers, so they should give similar result
#
# Prerequisites:
# - Valid Lumerical FDTD license with Lumerical 2027 R1 release or newer.
# - Download the attachment, extract, and place in the same folder as the script.

# <img src="images/cover_image.png" width="75%">

# ## Imports

from pathlib import Path

import numpy as np

import ansys.lumerical.core as lumapi
import ansys.lumerical.core.lumopt2 as lmpt

# ## Workflow toggle

# True: simplified setup, False: full setup

USE_SIMPLIFIED_SETUP = False

# ## Material, simulation, geometry

# ### Input files

example_dir = Path(__file__).resolve().parent
gds_path = example_dir / "y_branch_shape.gds"
lbr_path = example_dir / "y_branch_shape.lbr"
layer_name = "Si"

# ### Waveguide parameters

wg_width = 0.5e-6
wg_height = 0.22e-6

# ### Wavelength

# Use 1450nm - 1650nm as the wavelength range

wavelengths = np.linspace(1.450e-6, 1.650e-6, 11)

# ### Base simulation
# Define simulation parameter and function that creates the base simulation.

fdtd_span_x = 14.0e-6
fdtd_span_y = 9.0e-6
fdtd_span_z = 2.0e-6
mesh_size = 22e-9

port_in_x = -6.5e-6
port_out_x = 6.8e-6
port_out_y = 2.8e-6  # Upper output arm offset in y
port_y_span = 3.0e-6
port_z_span = 2.0e-6
port_z = 1.065e-7  # Center of the Si layer in the layer builder stack

# Import the gds, set up ports, monitors, and boundary conditions.


# +
def add_port(fdtd, name, direction, x, y):
    """Add an x-injection port at (x, y)."""
    fdtd.addport({"name": name})
    fdtd.set("injection axis", "x")
    fdtd.set(
        {
            "direction": direction,
            "x": x,
            "y": y,
            "z": port_z,
            "y span": port_y_span,
            "z span": port_z_span,
            "frequency dependent profile": True,
        }
    )


def generate_base_sim(fdtd):
    """Build the FDTD region, ports, monitors, and the GDS layer builder."""
    fdtd.addfdtd(
        {
            "x": 0,
            "x span": fdtd_span_x,
            "y": 0,
            "y span": fdtd_span_y,
            "z": 0,
            "z span": fdtd_span_z,
            "background material": "SiO2 (Glass) - Palik",
            "mesh type": "uniform",
            "dx": mesh_size,
            "dy": mesh_size,
            "dz": mesh_size,
            "mesh refinement": "conformal variant 0",
        }
    )
    fdtd.setnamed("FDTD", "y min bc", "anti-symmetric")  # Mirror symmetry about y=0

    add_port(fdtd, "port_in", "Forward", port_in_x, 0)
    add_port(fdtd, "port_out1", "Backward", port_out_x, port_out_y)

    # Field monitor at the center wavelength
    center_wavelength = float(wavelengths[len(wavelengths) // 2])
    fdtd.adddftmonitor(
        {
            "name": "field_monitor",
            "x": 0,
            "x span": fdtd_span_x,
            "y": 0,
            "y span": fdtd_span_y,
            "z": 0,
            "override global monitor settings": True,
            "use source limits": False,
            "frequency points": 1,
            "wavelength center": center_wavelength,
            "wavelength span": 0,
        }
    )

    # Index monitor
    fdtd.addindex(
        {
            "name": "geometry_evolution",
            "monitor type": "2D Z-normal",
            "x": 0,
            "x span": fdtd_span_x,
            "y": 0,
            "y span": fdtd_span_y,
            "z": 0.11e-6,
            "spatial interpolation": "none",
        }
    )

    fdtd.setglobalsource("wavelength start", wavelengths[0])
    fdtd.setglobalsource("wavelength stop", wavelengths[-1])
    fdtd.setglobalmonitor("frequency points", len(wavelengths))
    fdtd.setglobalmonitor("use wavelength spacing", True)
    fdtd.setnamed("FDTD::ports", "override global monitor settings", False)

    # Layer builder
    fdtd.addlayerbuilder({"x": 0, "x span": 15e-6, "y": 0, "y span": 11e-6, "z": 0})
    fdtd.loadgdsfile(str(gds_path))
    fdtd.loadprocessfile(str(lbr_path))
    fdtd.setnamed("layer group", "gds position reference", "Centered at origin")


# -

# ### Optimization region

# Vertices inside this box are movable. The box is set to only the junction area.

x_inset = 0.25e-6
optimization_region = lmpt.Box(
    x_min=port_in_x + x_inset,
    x_max=-2e-6,
    y_min=-3.1e-6,
    y_max=3.1e-6,
    z_min=-0.1e-6,
    z_max=wg_height + 0.1e-6,
    mesh_size=mesh_size,
)

# ## Figure of merit

# Use PortResults with p=3, targeting a flat response with 0.5 as the target to minimize loss.

port_out = lmpt.PortResults("port_out1", metric="transmission", wavelengths=wavelengths)
y_branch_fom = lmpt.Fom(port_out, fct=lmpt.PNorm(p=3, target=0.5))

# ## Optimization settings

# Shared by both workflows.

max_iterations = 10
vertex_spacing = 30e-9  # Initial vertex spacing along the editable contour
step_size = 25e-9
output_gds = example_dir / "y_branch_shape_opt_output.gds"

# ## Design rules
# Define manufacturing design rules for the shape optimization.

min_space = 100e-9  # Minimum gap between the output arms
min_angle_deg = 80.0  # Minimum interior corner angle
angle_limit_deg = 85.0  # Ignore nearly perpendicular edges for the spacing rule
min_edge = 5e-9  # Numerical guard against collapsing edges; not a fabrication rule

# These constraint objects drive the manufacturing visualizer in both
# workflows and are the explicit rules in for the full setup workflow.

min_angle = lmpt.MinAngleConstraint(min_angle_deg=min_angle_deg)
min_distance = lmpt.MinDistanceConstraint(
    min_distance_nm=min_space * 1e9,
    direction="outward",
    ignore_angle_deg=angle_limit_deg,
)

# ### Design rules - simplified setup
# The simplified setup design rules uses the DesignRule object to specify the rules.
# The rules above are used also in the visualizer in the simplified setup.
# In practice, you can safely omit defining them for the simplified setup if you do not need to use it in a visualizer.

if USE_SIMPLIFIED_SETUP:
    # Simplified setup: ``optimize_shape`` adds the edge guard internally, you only need to define the threshold.
    rules = lmpt.DesignRules(min_space=min_space, min_angle=min_angle_deg, angle_limit=angle_limit_deg)

# ### Design rules - full setup
# The full setup design rules uses the the explicitly defined rules from the constraints list

else:
    # Full setup: The same rules as explicit constraints, including the edge guard.
    constraints = [min_angle, min_distance, lmpt.MinEdgeLengthConstraint(min_edge_nm=min_edge * 1e9)]

# ## Visualizers

# Both workflows use the same visualizers.

# Visualizer 1: FOM, gradient norm, transmission, and manufacturability metrics

visualizer = lmpt.GraphicalVisualizer(
    figsize=(10, 10),
    layout=(2, 2),
    panels=[
        lmpt.FomPanel(),
        lmpt.GradientNormPanel(),
        lmpt.MonitorPanel(
            monitor_name="FDTD::ports::port_out1",
            result_name="expansion for port monitor.T_out",
            operation="abs",
            title="|T_out| (matches FOM)",
            axes_kwargs={"ylim": (0.0, 1.0)},
        ),
        lmpt.ManufacturingMetricsPanel(
            min_angle_deg=min_angle_deg,
            distance_constraint=min_distance,
            distance_label="min-distance overlap (um^2, 100 nm)",
        ),
    ],
)

# Visualizer 2: Boundary shape gradient over the Ey field

shape_gradient_visualizer = lmpt.GraphicalVisualizer(
    filename_prefix="shape_gradient",
    figsize=(16, 8),
    save_dpi=600,
    panels=[
        lmpt.ShapeGradientPanel(
            show="arrows",
            arrow_source="both",
            n_arrows_per_edge=3,
            show_field_background=True,
            field_z=0.0,
            field_alpha=0.55,
            add_field_colorbar=False,
            distance_constraint=min_distance,
            title="Grey: optical  |  Color: projected search",
        )
    ],
)

# Visualizer 3: Ey field at the center wavelength

field_visualizer = lmpt.GraphicalVisualizer(
    filename_prefix="field_plot_Ey",
    panels=[
        lmpt.MonitorPanel(monitor_name="field_monitor", result_name="E.Ey", operation="real", title="Ey field (real part)"),
    ],
)

# Visualizer 4: Index

geometry_evolution_visualizer = lmpt.GraphicalVisualizer(
    filename_prefix="geometry_evolution",
    figsize=(5, 5),
    layout=(1, 1),
    panels=[
        lmpt.MonitorPanel(
            monitor_name="geometry_evolution",
            result_name="index.index_x",
            operation="real",
            cmap="viridis",
            title="Geometry Evolution (index)",
        ),
    ],
)

callbacks = [visualizer, shape_gradient_visualizer, field_visualizer, geometry_evolution_visualizer]

# ## Run optimization

# Run the optimization either with the simplified or full setup. The optimize_shape function handles the running and export automatically.

# ### Simplified setup
# To run the simplified setup, you only need to call the `lmpt.optimize_shape`` function.
# This function automatically outputs the `.gds` file into the run folder.

# Preserve the unindented Jupytext headings in the full setup.
# fmt: off
if USE_SIMPLIFIED_SETUP:
    result = lmpt.optimize_shape(
        gds=gds_path,
        setup=generate_base_sim,
        layer=layer_name,
        region=optimization_region,
        fom=y_branch_fom,
        rules=rules,
        output_gds=output_gds,
        max_iterations=max_iterations,
        vertex_spacing=vertex_spacing,
        callbacks=callbacks,
    )

# ### Full setup
# To run the full setup, manually set up the FDTD session, parametrization, and put it into the project and optimization objects.

else:
    # #### FDTD session

    fdtd_session = lmpt.FdtdSession()

# #### Parametrization
# Use LayoutShape parametrization.

    shape = lmpt.LayoutShape(
        layer_name=layer_name,
        optimization_region=optimization_region,
        bounds=(-300e-9, 300e-9),
        vertex_freedom="cartesian",
        resample_edge_length=vertex_spacing,  # Target resampling of the gds
    )

# #### Project setup
# Define the project with the base simulation, parametrization, and fom

    project = lmpt.Project(
        setup=generate_base_sim,
        parametrization=shape,
        fom=y_branch_fom,
        fdtd_session=fdtd_session,
    )

# #### Optimizer setup
# Shape optimization is only compatible with the GradientAscentOptimizer.

    optimizer = lmpt.GradientAscentOptimizer(
        step_size=step_size,
        max_iter=max_iterations,
        c1=1e-5,
        min_step_frac=0.01,
        ftol=1e-5,
    )

# #### Optimization session
# Wire all components into an optimization session

    optimization = lmpt.Optimization(
        project=project,
        optimizer=optimizer,
        callbacks=callbacks,
        constraints=constraints,
        restore_constraints=True,
    )

# #### Run optimization and retrieve results

    best_params, best_fom = optimization.run()

# #### Save project

    project.save_project("y_branch_final.fsp", params=best_params)

# #### Export as gds
# Open the saved project and write the layer builder's geometry to GDS.

    project_dir = Path(project.fom.config_map.project_folder).resolve()

    with lumapi.FDTD(project=str(project_dir / "y_branch_final.fsp"), hide=True) as fdtd:
        fdtd.savegdsfile(str(project_dir / output_gds.name), "y_branch", fdtd.getnamed("layer group", "geometry"))
# fmt: on

# # Optimization results
# Both optimization paths above gives the same result. The figure of merit plot, as well as the shape of the final GDS plot is shown below.

# <img src="images/gradient_fom.png" width="50%">

# <img src="images/final_gds.png" width="75%">
