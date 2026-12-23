# # Plasmonic metasurface color filter
#
# Explore the color response of a plasmonic metasurface using automated FDTD simulations based on the structural color filters workflow.
#
# A periodic nanostructured metasurface generates structural color through plasmonic resonances,
# where the transmitted spectrum and resulting color can be tuned by varying geometric parameters and illumination conditions.
# The resonance wavelength is strongly influenced by the metasurface period,
# while the response remains relatively insensitive to polarization due to the structure's two-dimensional symmetry.
#
# Edit MAP_PERIODS_M, MAP_ANGLES_DEG, FREQUENCY_POINTS, and WAVELENGTH_RANGE_M below to define the design space. 
# 
# The workflow is split into two stages. 
# The script first builds a new FDTD model using the geometry and material properties extracted from the current metasurface design,
# saves a fresh FSP file in the results directory, and performs GPU-accelerated simulations for three representative periods.
# The resulting transmission spectra, attenuation spectra, and corresponding structural colors are automatically plotted, 
# providing a rapid assessment of the device's color-generation behavior before launching a larger sweep.

# After the initial results are displayed, the script prompts the user to continue with a full parameter sweep. 
# If selected, additional simulations are performed over the specified period and incident-angle ranges to generate
# a two-dimensional color map and transmission map. These results visualize how the metasurface color and spectral
# response evolve across the design space, making it easy to evaluate period-dependent color tuning and angular sensitivity.
#
#
# ## Prerequisites
#
# A valid Lumerical FDTD license is required and a compatible GPU resource is recommended.

# ## Imports

# +
import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import ansys.lumerical.core as lumapi

# -

# ## Simulation parameters

# ### Design space
#
# Edit the parameters below to define the design space:
# - ``MAP_PERIODS_M``: metasurface periods used in the full parameter sweep
# - ``PREVIEW_PERIODS_M``: three representative periods for the quick preview
# - ``MAP_ANGLES_DEG``: incident angles used in the full parameter sweep
# - ``FREQUENCY_POINTS``: spectral samples recorded by the monitor
# - ``WAVELENGTH_RANGE_M``: source and monitor wavelength band (visible range)
# - ``SPECTRUM_ANGLE_DEG``: incident angle used when plotting the sweep spectra

MAP_PERIODS_M = np.array([260, 274, 288, 302, 316, 344, 358, 372, 386, 400]) * 1e-9
PREVIEW_PERIODS_M = np.array([260, 330, 400]) * 1e-9
MAP_ANGLES_DEG = np.linspace(0, 40, 10)
FREQUENCY_POINTS = 1000
WAVELENGTH_RANGE_M = (380e-9, 700e-9)
SPECTRUM_ANGLE_DEG = 0.0
INITIAL_PITCH_M = float(MAP_PERIODS_M[0])

# ### Materials and output files
#
# Built-in materials from the Lumerical material database are used for the aluminum metasurface and the glass substrate.
# The generated project file and all exported results are saved in a results directory next to this script.

ROOT = Path(__file__).resolve().parent
ALUMINUM_MATERIAL = "Al (Aluminium) - CRC"
SUBSTRATE_MATERIAL = "SiO2 (Glass) - Palik"
GENERATED_PROJECT_NAME = "2D_plasmonic_metasurface_generated.fsp"
RESULTS = ROOT / "2D_plasmonic_metasurface_results"

# ### Sweep names and model setup script
#
# Names of the nested sweeps (period, then angle) and the result they collect.
# ``MODEL_SETUP_SCRIPT`` is the Lumerical setup script stored in the ``::model`` group.
# It rescales the metasurface, FDTD region, source, and monitor whenever the ``pitch`` (period) user property changes.

# +
PARENT_SWEEP = "map_period"
ANGLE_SWEEP = "map_angle"
RESULT_NAME = "Transmission"
MODEL_SETUP_SCRIPT = """select("metasurface");
set("x span",pitch/2);
set("y span",pitch/2);
select("FDTD");
set("x span",pitch);
set("y span",pitch);
select("source");
set("x span",1.5*pitch);
set("y span",1.5*pitch);
select("T");
set("x span",3*pitch);
set("y span",3*pitch);
"""
# -

# ## Helper functions

# ### Color conversion
#
# Predicted structural colors are derived from the transmission response.
# Lumerical returns CIE 1931 XYZ values, which are converted to sRGB for display in color maps.


def xyz_to_srgb(xyz):
    """Convert Lumerical XYZ (Y=100 scale) to clipped sRGB for display."""
    matrix = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    linear = np.maximum(matrix @ (np.asarray(xyz, dtype=float) / 100), 0)
    encoded = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
    return np.clip(encoded, 0, 1)


# ### Model construction
#
# Build a new FDTD model of the metasurface unit cell:
# - 3D FDTD region with Bloch and periodic boundary conditions in x and y, and PML in z
# - Bloch/periodic plane-wave source covering the visible band
# - Aluminum metasurface patch on a glass substrate
# - 2D z-normal power monitor ``T`` to record the transmission


# +
def add_object(fdtd, command, name, properties):
    """Add a named object and assign its measured project properties."""
    getattr(fdtd, command)()
    if fdtd.get("name") != name:
        fdtd.set("name", name)
    for property_name, value in properties.items():
        fdtd.set(property_name, value)


def build_model(fdtd, pitch):
    """Build the measured metasurface geometry and FDTD setup in an empty session."""
    if not fdtd.layoutmode() or fdtd.getnamednumber("FDTD"):
        raise RuntimeError("build_model requires a fresh, empty FDTD session.")
    if not fdtd.materialexists(ALUMINUM_MATERIAL):
        raise RuntimeError(f"Required built-in material missing: {ALUMINUM_MATERIAL}")

    fdtd.groupscope("::model")
    fdtd.eval(f'adduserprop("pitch", 2, {pitch:.17g});')
    add_object(
        fdtd,
        "addfdtd",
        "FDTD",
        {
            "dimension": "3D",
            "x": 0,
            "y": 0,
            "z": 0,
            "x span": pitch,
            "y span": pitch,
            "z span": 1e-6,
            "mesh accuracy": 3,
            "simulation time": 1e-12,
            "auto shutoff min": 1e-5,
            "use early shutoff": True,
            "x min bc": "Bloch",
            "x max bc": "Bloch",
            "y min bc": "Periodic",
            "y max bc": "Periodic",
            "z min bc": "PML",
            "z max bc": "PML",
            "pml type": "stretched coordinate PML",
            "pml profile": 1,
            "pml layers": 8,
            "extend structure through pml": True,
            "set based on source angle": True,
        },
    )
    fdtd.setglobalsource("wavelength start", WAVELENGTH_RANGE_M[0])
    fdtd.setglobalsource("wavelength stop", WAVELENGTH_RANGE_M[1])
    fdtd.setglobalsource("optimize for short pulse", True)
    fdtd.setglobalsource("eliminate dc", False)
    fdtd.setglobalmonitor("use source limits", True)
    fdtd.setglobalmonitor("frequency points", FREQUENCY_POINTS)
    fdtd.setglobalmonitor("use wavelength spacing", False)
    add_object(
        fdtd,
        "addplane",
        "source",
        {
            "injection axis": "z-axis",
            "direction": "Forward",
            "plane wave type": "Bloch/periodic",
            "x": 0,
            "y": 0,
            "z": -300e-9,
            "x span": 1.5 * pitch,
            "y span": 1.5 * pitch,
            "angle theta": 0,
            "angle phi": 0,
            "polarization angle": 0,
            "amplitude": 1,
            "phase": 0,
            "override global source settings": True,
            "wavelength start": WAVELENGTH_RANGE_M[0],
            "wavelength stop": WAVELENGTH_RANGE_M[1],
            "optimize for short pulse": True,
            "eliminate dc": False,
        },
    )
    add_object(
        fdtd,
        "addrect",
        "metasurface",
        {
            "x": 0,
            "y": 0,
            "z": 20e-9,
            "x span": pitch / 2,
            "y span": pitch / 2,
            "z span": 40e-9,
            "material": ALUMINUM_MATERIAL,
        },
    )
    add_object(
        fdtd,
        "addrect",
        "substrate",
        {
            "x": 0,
            "y": 0,
            "z": -500e-9,
            "x span": 1e-6,
            "y span": 1e-6,
            "z span": 1e-6,
            "material": SUBSTRATE_MATERIAL,
        },
    )
    add_object(
        fdtd,
        "addpower",
        "T",
        {
            "monitor type": "2D Z-normal",
            "x": 0,
            "y": 0,
            "z": 300e-9,
            "x span": 3 * pitch,
            "y span": 3 * pitch,
            "override global monitor settings": False,
            "spatial interpolation": "nearest mesh cell",
        },
    )
    fdtd.setnamed("::model", "setup script", MODEL_SETUP_SCRIPT)
    fdtd.runsetup()


# -

# ### Configure period and illumination
#
# The transmitted spectrum and resulting color are tuned by varying the period and the incident angle.
# This function sets the pitch, switches the x boundaries to Bloch for oblique incidence,
# re-applies the source and monitor spectral settings, and clears any existing sweeps.


def configure_model(fdtd, pitch, angle=0.0, angle_sweep=False):
    """Set period and source angle for the newly built project."""
    if not fdtd.layoutmode():
        fdtd.switchtolayout()
    fdtd.setnamed("::model", "pitch", float(pitch))
    fdtd.runsetup()
    for axis in ("x", "y"):
        boundary = "Bloch" if axis == "x" and (angle_sweep or angle != 0) else "Periodic"
        for side in ("min", "max"):
            fdtd.setnamed("FDTD", f"{axis} {side} bc", boundary)
    if angle_sweep or angle != 0:
        fdtd.setnamed("FDTD", "set based on source angle", True)
    for name, value in (("angle theta", angle), ("angle phi", 0), ("polarization angle", 0)):
        fdtd.setnamed("source", name, value)
    fdtd.setglobalsource("wavelength start", WAVELENGTH_RANGE_M[0])
    fdtd.setglobalsource("wavelength stop", WAVELENGTH_RANGE_M[1])
    fdtd.setnamed("source", "wavelength start", WAVELENGTH_RANGE_M[0])
    fdtd.setnamed("source", "wavelength stop", WAVELENGTH_RANGE_M[1])
    fdtd.setglobalmonitor("frequency points", FREQUENCY_POINTS)
    fdtd.setnamed("T", "override global monitor settings", False)
    existing = set(fdtd.getsweepdata().splitlines()) | {"sweep", "sweep1", PARENT_SWEEP, ANGLE_SWEEP}
    for name in sorted(existing):
        if fdtd.getsweep(name):
            fdtd.deletesweep(name)


# ### Spectral analysis
#
# Convert the transmission spectra into:
# - Attenuation spectra, computed as $-\ln(T)$
# - Predicted structural colors as CIE 1931 XYZ values, calculated with the Lumerical ``colormatch`` command


def analyze_spectra(fdtd, wavelength, transmission):
    """Calculate XYZ and attenuation for each spectrum in the native map."""
    wavelength = np.asarray(wavelength, dtype=float).reshape(-1)
    transmission = np.asarray(transmission, dtype=float)
    if wavelength.shape != (FREQUENCY_POINTS,) or transmission.shape[0] != FREQUENCY_POINTS:
        raise ValueError(f"Expected {FREQUENCY_POINTS} frequency samples; got {wavelength.shape}, {transmission.shape}.")
    if not np.all(np.isfinite(wavelength)) or not np.all(np.isfinite(transmission)):
        raise ValueError("Non-finite wavelengths or transmission.")
    if np.any(wavelength <= 0) or not (np.all(np.diff(wavelength) > 0) or np.all(np.diff(wavelength) < 0)):
        raise ValueError("Wavelengths must be positive and strictly monotonic.")
    xyz = np.empty((*transmission.shape[1:], 3))
    for index in np.ndindex(transmission.shape[1:]):
        xyz[index] = np.asarray(
            fdtd.colormatch(
                transmission[(slice(None), *index)].reshape(-1, 1),
                wavelength.reshape(-1, 1),
                "CIE 1931",
            ),
            dtype=float,
        ).reshape(3)
    attenuation = np.full(transmission.shape, np.nan)
    positive = transmission > 0
    np.log(transmission, out=attenuation, where=positive)
    attenuation *= -1
    return dict(wavelength_m=wavelength, transmission=transmission, minus_ln_T=attenuation, xyz=xyz)


# ### Quick preview
#
# Run GPU-accelerated simulations at normal incidence for three representative periods.
# The resulting transmission spectra and structural colors are plotted and exported as PNG, CSV, and NPZ files.
# This provides a rapid assessment of the color-generation behavior of the device before launching a larger sweep.


def preview_period_colors(fdtd, output_dir):
    """Run normal-incidence GPU previews and export their CIE colors and XYZ."""
    preview_results = []
    for period in PREVIEW_PERIODS_M:
        configure_model(fdtd, period)
        print(f"Running color preview at {period * 1e9:.0f} nm on GPU.", flush=True)
        fdtd.run("FDTD", "GPU")
        dataset = fdtd.getresult("::model::T", "T")
        result = analyze_spectra(fdtd, dataset["lambda"], np.asarray(dataset["T"], dtype=float).reshape(-1))
        rgb = np.rint(xyz_to_srgb(result["xyz"]) * 255).astype(np.uint8)
        preview_results.append({"period_m": period, **result, "rgb": rgb})

    with (output_dir / "period_color_results.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream)
        writer.writerow(["period_nm", "X", "Y", "Z", "sRGB_R_8bit", "sRGB_G_8bit", "sRGB_B_8bit"])
        for result in preview_results:
            writer.writerow([result["period_m"] * 1e9, *result["xyz"], *result["rgb"]])
    np.savez_compressed(
        output_dir / "period_color_results.npz",
        periods_m=np.array([result["period_m"] for result in preview_results]),
        xyz=np.stack([result["xyz"] for result in preview_results]),
        rgb=np.stack([result["rgb"] for result in preview_results]),
        wavelength_m=preview_results[0]["wavelength_m"],
        transmission=np.column_stack([result["transmission"] for result in preview_results]),
    )

    figure, axes = plt.subplots(1, len(preview_results), figsize=(9, 3), squeeze=False, layout="constrained")
    for axis, result in zip(axes.flat, preview_results):
        swatch = np.broadcast_to(result["rgb"] / 255, (16, 16, 3))
        axis.imshow(swatch, interpolation="nearest")
        axis.set_title(f"{result['period_m'] * 1e9:.0f} nm\nXYZ = {', '.join(f'{value:.3f}' for value in result['xyz'])}")
        axis.set_axis_off()
    figure.suptitle("Metasurface color previews at normal incidence")
    figure.savefig(output_dir / "period_color_results.png", dpi=180)

    spectrum_figure, spectrum_axis = plt.subplots(figsize=(8, 5), layout="constrained")
    for result in preview_results:
        order = np.argsort(result["wavelength_m"])
        spectrum_axis.plot(
            result["wavelength_m"][order] * 1e9,
            result["transmission"][order],
            label=f"{result['period_m'] * 1e9:.0f} nm",
        )
    spectrum_axis.set(xlabel="Wavelength (nm)", ylabel="Transmission", title="Normal-incidence transmission previews")
    spectrum_axis.legend(title="Period")
    spectrum_axis.grid(alpha=0.25)
    spectrum_figure.savefig(output_dir / "preview_transmission.png", dpi=180)
    return (figure, spectrum_figure), preview_results


# ### Parameter sweep setup
#
# Set up a nested sweep over the period and incident-angle ranges.
# The angle sweep is created first and is then nested inside the period (pitch) sweep.


def create_parameter_sweep(fdtd):
    """Create the angle sweep, then nest it inside the pitch sweep."""
    created = fdtd.addsweep(0)
    fdtd.setsweep(created, "name", ANGLE_SWEEP)
    fdtd.setsweep(ANGLE_SWEEP, "type", "Values")
    fdtd.setsweep(ANGLE_SWEEP, "number of points", len(MAP_ANGLES_DEG))
    parameter = {"Name": "angle", "Parameter": "::model::source::angle theta", "Type": "Number"}
    parameter.update({f"Value_{i}": float(v) for i, v in enumerate(MAP_ANGLES_DEG, 1)})
    fdtd.addsweepparameter(ANGLE_SWEEP, parameter)
    fdtd.addsweepresult(ANGLE_SWEEP, {"Name": RESULT_NAME, "Result": "::model::T::T"})
    parent = fdtd.insertsweep(ANGLE_SWEEP)
    fdtd.setsweep(parent, "name", PARENT_SWEEP)
    fdtd.setsweep(PARENT_SWEEP, "type", "Values")
    fdtd.setsweep(PARENT_SWEEP, "number of points", len(MAP_PERIODS_M))
    parameter = {"Name": "pitch", "Parameter": "::model::pitch", "Type": "Length"}
    parameter.update({f"Value_{i}": float(v) for i, v in enumerate(MAP_PERIODS_M, 1)})
    fdtd.addsweepparameter(PARENT_SWEEP, parameter)
    fdtd.addsweepresult(PARENT_SWEEP, {"Name": RESULT_NAME, "Result": RESULT_NAME})


# ### Sweep results
#
# Generate a two-dimensional color map along with the transmission and attenuation spectra at ``SPECTRUM_ANGLE_DEG``.
# These results show how the metasurface color and spectral response evolve across the design space,
# making it easy to evaluate period-dependent color tuning and angular sensitivity.


def export_results(fdtd, output_dir, dataset):
    """Export and plot the configured period/angle sweep results."""
    expected = (FREQUENCY_POINTS, len(MAP_ANGLES_DEG), len(MAP_PERIODS_M))
    axes = dataset.get("Lumerical_dataset", {}).get("parameters")
    if axes is None:
        raise ValueError("Native sweep returned no spectral dataset; inspect sweep jobs and solver logs.")
    transmission = np.asarray(dataset["T"], dtype=float)
    periods = np.asarray(dataset["pitch"], dtype=float).reshape(-1)
    angles = np.asarray(dataset["angle"], dtype=float).reshape(-1)
    if axes != [["lambda", "f"], ["angle"], ["pitch"]] or transmission.shape != expected:
        raise ValueError(f"Unexpected map axes/shape: {axes}, {transmission.shape}; expected {expected}.")
    if (
        periods.shape != MAP_PERIODS_M.shape
        or angles.shape != MAP_ANGLES_DEG.shape
        or not np.allclose(periods, MAP_PERIODS_M, rtol=1e-12, atol=0)
        or not np.allclose(angles, MAP_ANGLES_DEG, rtol=1e-12, atol=0)
    ):
        raise ValueError("Map coordinates do not match the requested period/angle grid.")
    result = analyze_spectra(fdtd, dataset["lambda"], transmission)
    rgb = np.empty((*result["xyz"].shape[:2], 3), dtype=np.uint8)
    rows = []
    for pi, pitch in enumerate(periods):
        for ai, angle in enumerate(angles):
            xyz = result["xyz"][ai, pi]
            rgb[ai, pi] = np.rint(xyz_to_srgb(xyz) * 255).astype(np.uint8)
            rows.append([pitch * 1e9, angle, *xyz, *rgb[ai, pi]])
    np.savez_compressed(output_dir / "map_results.npz", periods_m=periods, angles_deg=angles, rgb=rgb, **result)
    with (output_dir / "color_map.csv").open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream)
        writer.writerow(["period_nm", "angle_deg", "X", "Y", "Z", "sRGB_R_8bit", "sRGB_G_8bit", "sRGB_B_8bit"])
        writer.writerows(rows)

    color_figure, color_axis = plt.subplots(figsize=(8, 6), layout="constrained")
    color_axis.imshow(rgb, origin="lower", interpolation="nearest", aspect="auto")
    color_axis.set_xticks(np.arange(len(periods)), [f"{p * 1e9:.1f}" for p in periods])
    color_axis.set_yticks(np.arange(len(angles)), [f"{a:.1f}" for a in angles])
    color_axis.set(xlabel="Period (nm)", ylabel="Source angle at center frequency (deg)", title="Plasmonic metasurface color map")
    color_figure.savefig(output_dir / "color_map.png", dpi=180)

    angle_index = int(np.argmin(np.abs(angles - SPECTRUM_ANGLE_DEG)))
    spectrum_angle = angles[angle_index]
    order = np.argsort(result["wavelength_m"])
    spectrum_figure, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for pi, pitch in enumerate(periods):
        label = f"{pitch * 1e9:.1f} nm"
        transmission_at_angle = result["transmission"][:, angle_index, pi]
        attenuation_at_angle = result["minus_ln_T"][:, angle_index, pi]
        axes[0].plot(result["wavelength_m"][order] * 1e9, transmission_at_angle[order], label=label)
        axes[1].plot(result["wavelength_m"][order] * 1e9, attenuation_at_angle[order], label=label)
    for axis, ylabel in zip(axes, ("Transmission", "Attenuation")):
        axis.set(xlabel="Wavelength (nm)", ylabel=ylabel)
        axis.legend(title=f"Period at {spectrum_angle:g} deg")
        axis.grid(alpha=0.25)
    spectrum_figure.savefig(output_dir / "transmission_and_attenuation.png", dpi=180)
    return color_figure, spectrum_figure


# ### Output directory
#
# A fresh results directory is used for every run so previous results are never overwritten.
# If the default directory is not empty, a numbered directory (``_2``, ``_3``, ...) is created instead.


def available_output_path(path):
    """Return the first unused numbered results directory."""
    candidate = path
    index = 2
    while candidate.exists() and any(candidate.iterdir()):
        candidate = path.with_name(f"{path.name}_{index}")
        index += 1
    return candidate


# ## Main workflow
#
# The ``main()`` function runs the complete workflow:
# 1. Prepare the results directory, open an FDTD session, build the metasurface model, and save a fresh project file.
# 2. Run the normal-incidence GPU simulations for the periods in ``PREVIEW_PERIODS_M`` and plot the results.
#    Review and close the plot windows to continue.
# 3. Choose whether to continue with the full parameter sweep.
# 4. If selected, run the ``len(MAP_ANGLES_DEG) x len(MAP_PERIODS_M)`` GPU sweep and export the color map
#    and the transmission and attenuation spectra.
# 5. Save the simulation settings and preview colors to ``settings.json`` for reproducibility.
#
# Use the ``--output-dir`` argument to write the results to a specific empty directory.


# +
def main():
    """Run the preview simulations and, optionally, the full period and angle sweep."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    # --- Prepare the results directory and open an FDTD session --------------
    output = available_output_path(RESULTS) if args.output_dir is None else args.output_dir.resolve()
    if args.output_dir is not None and output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite nonempty results directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    project_path = output / GENERATED_PROJECT_NAME
    fdtd = lumapi.FDTD(hide=False)
    try:
        # --- Step 1: build the model and save a fresh FSP file ---------------
        build_model(fdtd, INITIAL_PITCH_M)
        fdtd.save(str(project_path))

        # --- Step 2: GPU preview for three representative periods ------------
        preview_figures, preview_results = preview_period_colors(fdtd, output)
        print("Review and close the color and transmission previews.", flush=True)
        plt.show(block=True)
        for figure in preview_figures:
            plt.close(figure)

        # --- Step 3: ask the user whether to continue with the full sweep ----
        proceed = input("Continue with the period/angle parameter sweep? [y/N]: ").strip().lower()
        if proceed not in {"y", "yes"}:
            print(f"Preview results saved to {output}; parameter sweep skipped.", flush=True)
            return

        # --- Step 4: full period x angle sweep on GPU -------------------------
        configure_model(fdtd, MAP_PERIODS_M[0], angle_sweep=True)
        create_parameter_sweep(fdtd)
        fdtd.save(str(project_path))
        print(f"Built {project_path.name}; running {len(MAP_ANGLES_DEG)}x{len(MAP_PERIODS_M)} metasurface sweep on GPU.", flush=True)
        fdtd.runsweep(PARENT_SWEEP, "GPU")
        dataset = fdtd.getsweepresult(PARENT_SWEEP, RESULT_NAME)
        export_results(fdtd, output, dataset)
        fdtd.save(str(project_path))

        # --- Step 5: save run settings for reproducibility --------------------
        metadata = dict(
            generated_project=str(project_path),
            preview_periods_m=PREVIEW_PERIODS_M.tolist(),
            preview_xyz=[result["xyz"].tolist() for result in preview_results],
            map_periods_m=MAP_PERIODS_M.tolist(),
            map_angles_deg=MAP_ANGLES_DEG.tolist(),
            map_shape=[len(MAP_ANGLES_DEG), len(MAP_PERIODS_M)],
            wavelength_range_m=list(WAVELENGTH_RANGE_M),
            frequency_points=FREQUENCY_POINTS,
            spectrum_angle_deg=SPECTRUM_ANGLE_DEG,
            polarization_angle_deg=0,
            color_space="sRGB",
        )
        (output / "settings.json").write_text(json.dumps(metadata, indent=2), encoding="ascii")
        print(f"Generated project and results exported to {output}.", flush=True)
        plt.show()
    finally:
        # --- Always close the Lumerical session and figures -------------------
        fdtd.close()
        plt.close("all")


if __name__ == "__main__":
    main()
# -

# ## Results
#
# The predicted structural colors and the transmission spectra for the three preview periods are shown below.
# As the period increases, the transmission dip red-shifts and the transmitted color changes from orange to purple to teal.

# <img src="images/period_color_results.png" width="75%">

# <img src="images/preview_transmission.png" width="75%">

# The color map below shows the predicted structural color for each combination of period and incident angle.

# <img src="images/metasurface_map.png" width="75%">

# The transmission and attenuation spectra at normal incidence are shown below.
# The attenuation peak, which corresponds to the plasmonic resonance, red-shifts as the period increases.

# <img src="images/transmission_and_attenuation.png" width="100%">
