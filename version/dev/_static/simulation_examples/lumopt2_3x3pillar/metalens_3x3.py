import os

import numpy as np

import ansys.lumerical.core.lumopt2 as lmpt
# import lumopt2 as lmpt # Uncomment this line and comment the line above for use in Lumerical script editor

# Set working directory to current path
cwd_path = os.path.dirname(__file__)
os.chdir(cwd_path)

## OPTIMIZATION REGION ##
optimization_region = lmpt.Box(x_span=1e-6, y_span=1e-6, z_min=1e-6, z_max=1e-6 + 750e-9, dx=0.025e-6, dy=0.025e-6, dz=0.025e-6)

## PARAMETRIZATION ##
num_cyl = 3 * 3
bounds = [(0.05e-6, 0.1e-6)] * num_cyl


def param_func(params):
    return {f"cyl{idx}::radius": value for idx, value in enumerate(params)}


parametrization = lmpt.Parametrization(func=param_func, bounds=bounds, optimization_region=optimization_region)

## INITIAL PARAMETERS ##
params = np.ones(num_cyl) * 0.075e-6

## FIGURE OF MERIT ##
# Sum of field intensity at 'focus' normalized by sum of field intensity at 'norm'
intensity_focus = lmpt.FieldResults(monitor_name="focus", metric="transmission", wavelengths=940e-9)
intensity_reflect = lmpt.FieldResults(monitor_name="reflect", metric="transmission", wavelengths=940e-9)


def custom_fct(result_list):
    return -result_list[0] / (1+result_list[1])


fom = lmpt.Fom([intensity_focus, intensity_reflect], fct=custom_fct)

## PROJECT CONFIGURATION ##
project = lmpt.Project(
    setup=os.path.join(cwd_path, "metalens_3x3.fsp"),
    parametrization=parametrization,
    fom=fom,
    fdtd_session=lmpt.FdtdSession(show_fdtd_cad=False),
    runner=lmpt.LocalRunner("CPU"),
)

## VALIDATION ##
project.visualize_fom(params=params)  # Test Figure of Merit
## OPTIMIZATION ##
optimizer = lmpt.ScipyOptimizer(bounds=bounds, max_iter=15, gtol=1e-9)
visualizer = lmpt.GraphicalVisualizer()
optimization = lmpt.Optimization(project, optimizer, visualizer)
result = optimization.run(initial_params=params)

# Save final design for further processing
best_params, best_fom = result
project.save_project("metalens_3x3_optimization_final.fsp", params=best_params)