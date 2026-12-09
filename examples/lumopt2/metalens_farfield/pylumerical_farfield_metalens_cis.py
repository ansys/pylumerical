# # Inverse design of a far-field focusing metalens using lumopt2
#
# An example of parametric optimization of a metalens for a CMOS image sensor
# (CIS) pixel. A square array of silicon pillars embedded in glass is
# illuminated from above by a Gaussian beam at 940 nm. The radius of every
# pillar is optimized to maximize the far-field intensity projected onto a
# small focal window below the metasurface. The metalens structure is based on
# M. Lepers, et al. IISW 2023.
#
# Prerequisites:
# - Valid Lumerical FDTD license with a Lumerical release that supports far-field monitors on GPU.
# - A GPU, as the simulations are run with ``resource="GPU"``.

# <img src="images/cover_image.png" width="75%">

# ## Imports

# +
from dataclasses import dataclass

import numpy as np

import ansys.lumerical.core.lumopt2 as lmpt

# -

# ## Material, simulation, geometry

# ### Materials and wavelength

bg_index = 1.45  # Background material: glass
meta_material = "Si (Silicon) - Palik"  # Pillar material
cen_wavelength = 940e-9  # Single design wavelength (NIR)

# ### Metasurface geometry

meta_size = 8e-6  # Lateral extent of the pillar array
meta_pitch = 300e-9  # Pillar lattice pitch
meta_height = 750e-9  # Pillar height
min_r = 0.08e-6 / 2  # Minimum pillar radius (80 nm diameter)
max_r = 0.2e-6 / 2  # Maximum pillar radius (200 nm diameter)

# ### Focal plane
# The far field is projected onto a ``focal_width`` x ``focal_width`` window
# centered at ``(focal_x, focal_y)`` and located ``focal_length`` below the
# metasurface. Set a non-zero ``focal_x`` / ``focal_y`` for an off-axis focus.

focal_length = 4e-6
focal_x = 1e-6
focal_y = 0.0
focal_width = 0.5e-6
focal_resolution = 21  # Far-field sample points per axis

# The focus point is shown in the diagram below on the initial uniform metalens structure.

# <img src="images/focus_point.png" width="50%">

# For visualization, the far field is also projected onto an XZ plane through
# the focal spot (from the bottom of the far-field monitor to the focal plane)
# and onto the full focal plane, both spanning the FDTD region in x and y.

field_map_resolution = 201  # Sample points per axis of the XZ / XY maps

# ### Simulation mesh
# The FDTD region extends half a wavelength beyond the metalens on every side.

mesh_dx = 0.025e-6
mesh_dy = 0.025e-6
mesh_dz = 0.025e-6
pva_level = 4  # Precise-volume-average meshing refinement level


# ### Base simulation
# The ``MetalensCis`` class builds the FDTD region, Gaussian source, far-field
# monitor and pillar array. It also exposes the number of pillars so the
# number of optimization parameters is known without opening an FDTD session.


class MetalensCis:
    """FDTD simulation geometry for a far-field focusing metalens.

    A square array of cylindrical pillars (named ``cyl{idx}``) sits on
    ``z = 0`` in a uniform background and is illuminated from above by a
    backward-propagating Gaussian beam. A far-field monitor around the pillars
    projects the transmitted field onto a focal window below the metasurface.

    Parameters
    ----------
    bg_index : float
        Background refractive index.
    meta_height : float
        Pillar height, in meters.
    meta_size : float
        Lateral extent of the pillar array, in meters. Also sets the source
        waist and the far-field monitor footprint.
    meta_pitch : float
        Pillar lattice pitch, in meters.
    cen_wavelength : float, optional
        Source center wavelength, in meters. The FDTD region extends half of
        it beyond the pillar array on every side.
    mesh_dx, mesh_dy, mesh_dz : float, optional
        Uniform mesh step along each axis, in meters.
    pva_level : int, optional
        Precise-volume-average meshing refinement level.
    meta_index : float, optional
        Pillar refractive index. Mutually exclusive with ``meta_material``.
    meta_material : str, optional
        Pillar material name from the Lumerical material database. Mutually
        exclusive with ``meta_index``.
    focal_length : float, optional
        Distance of the focal plane below the metasurface, in meters.
    focal_x, focal_y : float, optional
        Lateral center of the focal window, in meters. Non-zero values give
        an off-axis focus.
    focal_width : float, optional
        Side length of the square focal window, in meters. Must be set
        before calling ``generate_base_sim``.
    focal_resolution : int, optional
        Number of far-field sample points along each axis of the focal
        window.
    field_map_resolution : int, optional
        Number of sample points along each axis of the ``farfield_xz`` and
        ``farfield_xy`` visualization monitors.

    Attributes
    ----------
    num_per_side : int
        Number of pillars along x and along y.
    num_pillars : int
        Total number of pillars, i.e. ``num_per_side**2``.

    Raises
    ------
    ValueError
        If not exactly one of ``meta_index`` and ``meta_material`` is
        provided.
    """

    def __init__(
        self,
        bg_index,
        meta_height,
        meta_size,
        meta_pitch,
        cen_wavelength=940e-9,
        mesh_dx=0.025e-6,
        mesh_dy=0.025e-6,
        mesh_dz=0.025e-6,
        pva_level=4,
        meta_index=None,
        meta_material=None,
        focal_length=4e-6,
        focal_x=0.0,
        focal_y=0.0,
        focal_width=None,
        focal_resolution=21,
        field_map_resolution=101,
    ):
        if (meta_index is None) == (meta_material is None):
            raise ValueError(
                f"Provide exactly one of meta_index or meta_material, got meta_index={meta_index!r} and meta_material={meta_material!r}."
            )

        self.bg_index = bg_index

        self.meta_height = meta_height
        self.meta_size = meta_size
        self.meta_pitch = meta_pitch
        self.meta_index = meta_index
        self.meta_material = meta_material

        self.focal_length = focal_length
        self.focal_x = focal_x
        self.focal_y = focal_y
        self.focal_width = focal_width
        self.focal_resolution = focal_resolution
        self.field_map_resolution = field_map_resolution

        self.cen_wavelength = cen_wavelength
        self.mesh_dx = mesh_dx
        self.mesh_dy = mesh_dy
        self.mesh_dz = mesh_dz
        self.pva_level = pva_level

        # Pillars at multiples of the pitch that fit inside meta_size, centered on the origin
        num_half = int(np.floor((meta_size / 2 - meta_pitch / 2) / meta_pitch))
        self.num_per_side = 2 * num_half + 1
        self.num_pillars = self.num_per_side**2
        self._first_index = -num_half

    def generate_base_sim(self, fdtd):
        """Build the base FDTD simulation.

        Adds the FDTD solver region, the Gaussian source, the far-field
        monitors (``farfield_monitor`` for the FOM, ``farfield_xz`` and
        ``farfield_xy`` for visualization), a (disabled) XZ field monitor, an
        XY index monitor at the pillars' mid-height and the pillar array.

        Parameters
        ----------
        fdtd : lumapi.FDTD
            Open FDTD session to populate.
        """
        fdtd.redrawoff()

        # Single-frequency simulation at the design wavelength
        fdtd.setglobalsource("center wavelength", self.cen_wavelength)
        fdtd.setglobalsource("wavelength span", 0)
        fdtd.setglobalsource("optimize for short pulse", False)

        padding = self.cen_wavelength / 2
        fdtd_span = self.meta_size + 2 * padding
        fdtd_zmin = -padding
        fdtd_zmax = self.meta_height + padding

        ## FDTD region
        fdtd.addfdtd(
            {
                "dimension": "3D",
                "index": self.bg_index,
                "x": 0,
                "x span": fdtd_span,
                "y": 0,
                "y span": fdtd_span,
                "z min": fdtd_zmin,
                "z max": fdtd_zmax,
                "mesh type": "uniform",
                "dx": self.mesh_dx,
                "dy": self.mesh_dy,
                "dz": self.mesh_dz,
                "x min bc": "PML",
                "x max bc": "PML",
                "y min bc": "PML",
                "y max bc": "PML",
                "z min bc": "PML",
                "z max bc": "PML",
                "mesh refinement": "precise volume average",
                "meshing refinement": self.pva_level,
                "simulation time": 4e-12,
            }
        )

        ## Gaussian source above the pillars, propagating in -z
        fdtd.addgaussian(
            {
                "injection axis": "z-axis",
                "direction": "Backward",
                "polarization angle": 0,
                "x": 0,
                "x span": fdtd_span,
                "y": 0,
                "y span": fdtd_span,
                "z": self.meta_height + padding / 2,
                "waist radius w0": self.meta_size / 2,
                "distance from waist": 0.0,
            }
        )

        ## Far-field monitors: identical boxes around the pillars, each projecting onto its own points
        monitor_z = self.meta_height / 2
        monitor_z_span = self.meta_height + 8.0 * self.mesh_dz
        monitor_zmin = monitor_z - monitor_z_span / 2
        focal_axis = np.linspace(-self.focal_width / 2, self.focal_width / 2, self.focal_resolution)
        map_xy = np.linspace(-fdtd_span / 2, fdtd_span / 2, self.field_map_resolution)
        map_z = np.linspace(-2.0 * self.focal_length, monitor_zmin, self.field_map_resolution)
        projections = {
            # FOM: square window on the focal plane
            "farfield_monitor": fdtd.rectilineardataset(self.focal_x + focal_axis, self.focal_y + focal_axis, -self.focal_length),
            # Visualization: XZ plane through the focal spot, and the full focal plane
            "farfield_xz": fdtd.rectilineardataset(map_xy, self.focal_y, map_z),
            "farfield_xy": fdtd.rectilineardataset(map_xy, map_xy, -self.focal_length),
        }
        for name, positions in projections.items():
            # Only the bottom face is collected since the light propagates in -z
            fdtd.addfarfieldmonitor(
                {
                    "name": name,
                    "x": 0.0,
                    "y": 0.0,
                    "z": monitor_z,
                    "x span": self.meta_size + 8.0 * self.mesh_dx,
                    "y span": self.meta_size + 8.0 * self.mesh_dy,
                    "z span": monitor_z_span,
                }
            )
            fdtd.setnamed(name, "nuttall window pulse", False)
            # importdataset applies to the selected object
            fdtd.select(name)
            fdtd.importdataset(positions)

        ## XZ field monitor, disabled by default; enable it to inspect the focusing
        fdtd.adddftmonitor(
            {
                "name": "XZ_field",
                "enabled": False,
                "monitor type": "2D Y-normal",
                "x": 0,
                "x span": fdtd_span,
                "y": 0,
                "z min": fdtd_zmin,
                "z max": fdtd_zmax,
                "output power": False,
            }
        )

        ## XY index monitor at mid-height of the pillars, to follow the geometry evolution
        fdtd.addindex(
            {
                "name": "XY_index",
                "monitor type": "2D Z-normal",
                "x": 0,
                "x span": fdtd_span,
                "y": 0,
                "y span": fdtd_span,
                "z": self.meta_height / 2,
            }
        )

        ## Cylindrical pillar array on a square lattice, standing on z = 0
        fdtd.addgroup({"name": "metalens"})
        material = "<Object defined dielectric>" if self.meta_material is None else self.meta_material
        n = self.num_per_side
        for iy in range(n):
            for ix in range(n):
                fdtd.addcircle(
                    {
                        "name": f"cyl{iy * n + ix}",
                        "material": material,
                        "x": (ix + self._first_index) * self.meta_pitch,
                        "y": (iy + self._first_index) * self.meta_pitch,
                        "z min": 0.0,
                        "z max": self.meta_height,
                        "radius": self.meta_pitch / 4,
                    }
                )
                if self.meta_index is not None:
                    fdtd.set("index", self.meta_index)
                fdtd.addtogroup("metalens")

        fdtd.redrawon()


# + [markdown]
# Create the base simulation from the parameters above. The number of pillars
# sets the number of optimization parameters.
# -

# +
meta_sim = MetalensCis(
    bg_index=bg_index,
    meta_height=meta_height,
    meta_size=meta_size,
    meta_pitch=meta_pitch,
    meta_material=meta_material,
    cen_wavelength=cen_wavelength,
    mesh_dx=mesh_dx,
    mesh_dy=mesh_dy,
    mesh_dz=mesh_dz,
    pva_level=pva_level,
    focal_length=focal_length,
    focal_x=focal_x,
    focal_y=focal_y,
    focal_width=focal_width,
    focal_resolution=focal_resolution,
    field_map_resolution=field_map_resolution,
)
num_cyl = meta_sim.num_pillars
print(f"Number of cylinders: {meta_sim.num_per_side} x {meta_sim.num_per_side}")
# -

# ### Optimization region

# The optimization region covers the pillar array plus one mesh cell above and
# below, so the permittivity changes on the pillar end faces are captured.

# +
optimization_region = lmpt.Box(
    x_span=meta_size + 4.0 * mesh_dx,
    y_span=meta_size + 4.0 * mesh_dy,
    z_min=-2.0 * mesh_dz,
    z_max=meta_height + 2.0 * mesh_dz,
    dx=mesh_dx,
    dy=mesh_dy,
    dz=mesh_dz,
)
# -

# ## Parametrization

# The radius of each pillar is a free parameter bounded by ``[min_r, max_r]``.

# +
bounds = [(min_r, max_r)] * num_cyl

# ``directly_on_params=True`` computes dEps/dp by perturbing each radius by
# ``dp``. Without an explicit ``dp``, it defaults to the bound width times
# sqrt(float32 machine epsilon).
parametrization = lmpt.Parametrization(
    func=lambda params: {f"metalens::cyl{idx}::radius": value for idx, value in enumerate(params)},
    bounds=bounds,
    optimization_region=optimization_region,
)
# All bounds are equal, so every parameter shares the same dp
dp = float(parametrization._dp[0, 0])
print(f"Finite-difference perturbation dp: {dp * 1e9:.3g} nm")
# -

# ## Figure of merit

# Maximize the far-field intensity ``|E|^2`` summed over all points of the
# focal window at the design wavelength. Since a single value is expected, the
# default (mean) cost function can be used.

# +
farfield_result = lmpt.FarfieldResults(monitor_name="farfield_monitor", metric="intensity", wavelengths=cen_wavelength)
fom = lmpt.Fom([farfield_result])
# -

# ## Optimization session setup

# ### FDTD session

# Run the simulations locally on the GPU, with the FDTD UI hidden

# +
runner = lmpt.LocalRunner(resource="GPU")
fdtd_session = lmpt.FdtdSession(show_fdtd_cad=False)
# -

# ### Project

# +
project = lmpt.Project(
    setup=meta_sim.generate_base_sim,
    fdtd_session=fdtd_session,
    parametrization=parametrization,
    runner=runner,
    fom=fom,
)
# -

# + [markdown]
# Start from a uniform array with every radius at the middle of its bounds.
# -

params = np.ones(num_cyl) * (max_r + min_r) / 2

# + [markdown]
# Set ``run_validation = True`` to validate the project setup and gradient
# computation before running the optimization.
# -
# +
run_validation = False

if run_validation:
    project.visualize_fom(params=params)  # Test figure of merit computation
    # Validate the gradient with finite differences on seven random (but reproducible) pillars
    validation_indices = np.random.default_rng(seed=42).choice(num_cyl, size=7, replace=False).tolist()
    lmpt.validate_gradient(project=project, params=params, perturbation=dp, indices=validation_indices)
    # Convergence test for finite difference gradient estimation
    lmpt.fd_sweep_perturbation(project=project, params=params, index=0, perturbation_values=np.logspace(-11, -8, 13))
# -

# ### Optimizer

# Use SciPy's L-BFGS-B (gradient-based, supports bounds). ``gtol`` is set very
# low so the gradient-norm test never stops the run early; convergence is
# governed by ``ftol`` / ``max_iter``.

optimizer = lmpt.ScipyOptimizer(method="L-BFGS-B", bounds=bounds, max_iter=10)

# ### Visualizer

# Visualizer 1: FOM and gradient-norm evolution during the optimization

visualizer = lmpt.GraphicalVisualizer()

# Visualizer 2: XY index profile at the mid-height of the pillars, and far-field
# |E|^2 on the XZ plane through the focal spot and on the focal plane.
#
# ``MonitorPanel`` plots a single field component, so a small subclass sums
# ``|Ex|^2 + |Ey|^2 + |Ez|^2`` of the far-field result instead.


# +
@dataclass
class FarfieldIntensityPanel(lmpt.MonitorPanel):
    """MonitorPanel showing the far-field intensity ``|E|^2`` of a far-field monitor."""

    result_name: str = "farfield"

    def _fetch_data(self, fdtd_session):
        efield = np.asarray(self._get_dataset(fdtd_session, "farfield")["E"])
        return np.sum(np.abs(efield) ** 2, axis=-1), "farfield"


profile_visualizer = lmpt.GraphicalVisualizer(
    panels=[
        lmpt.MonitorPanel(monitor_name="XY_index", result_name="index.index_x", operation="real", title="XY index at mid-height"),
        # Stretch the (wide, short) XZ map into a square plot box, matching the two XY panels
        FarfieldIntensityPanel(
            monitor_name="farfield_xz",
            title="|E|^2 on XZ plane through focal spot",
        ),
        FarfieldIntensityPanel(monitor_name="farfield_xy", title="|E|^2 on focal plane"),
    ],
    figsize=(15, 5),
    layout=(1, 3),
    filename_prefix="profiles",
)
# -

# ### Optimization session

# Put everything together into an optimization session

optimization = lmpt.Optimization(project, optimizer, callbacks=[visualizer, profile_visualizer, lmpt.FileLogger()])

# ### Run optimization
# The initial field results are shown below, as seen in the image, no focusing occurs.

# + [markdown]
# <img src="images/initial_field_plot.png" width="100%">
# -

lmpt.setup_default_logging(log_file="auto")
result = optimization.run(initial_params=params)
lmpt.profiler.log_summary()

# + [markdown]
# The optimization progress and the final field distribution are shown below.
# As seen in the final field distribution, the intensity successfully focuses on the pre-designated point.
#
# <img src="images/final_optimization_plot.png" width="75%">
#
# <img src="images/final_field_plot.png" width="100%">
# -
