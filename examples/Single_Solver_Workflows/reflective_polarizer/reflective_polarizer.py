# # Reflective Polarizer Film (STACK)
#
# This example uses the Lumerical STACK solver to model a multilayer birefringent reflective polarizer with varying layer thicknesses.
# The reflectance of both p- and s-polarized light is calculated over a range of wavelengths, incidence angles (θ), and azimuthal angles (φ).
# For non-zero φ, the permittivity tensors of the anisotropic layers are rotated to account for the change in optical axis
# orientation relative to the plane of incidence.
# Based on: https://optics.synopsys.com/hc/en-us/articles/49650017736083-Reflective-polarizer-film-in-OLED-display
#
# Prerequisites:
# Valid FDTD license is required.

# Perform required imports

# +
import math

import matplotlib.pyplot as plt
import numpy as np
from scipy.constants import c

import ansys.lumerical.core as lumapi

pi = math.pi

fdtd = lumapi.FDTD(hide=True)
# -

# ## Part 1: Set up reflective polarizer stack

# +
# Define parameters
lambda_b = 0.55e-6
periods = 150

N_layers = 2 * periods + 2
Nfreqs = 500
theta = np.linspace(0, 50, 25)  # angles in air
phi = np.linspace(0, 40, 2)

lambda1 = np.linspace(350e-9, 1000e-9, Nfreqs)
f = c / lambda1

A1 = 1.5519
B1 = 0.0036
C1 = 0.00049
A2 = 1.74775
B2 = 0.01184
C2 = 0.00303

dn = 0.25
n_iso = 1.57
ne = n_iso + dn
no = n_iso

eps2_diag = np.zeros((Nfreqs, 3, 3))

n1 = np.array([A1 + B1 / (i * 1e6) ** 2 + C1 / (i * 1e6) ** 4 for i in lambda1])
n2 = np.array([A2 + B2 / (i * 1e6) ** 2 + C2 / (i * 1e6) ** 4 for i in lambda1])

# Derive refractive indices
n = np.zeros((N_layers, Nfreqs, 9))
d = np.zeros((N_layers))
d[[0, -1]] = 0
n_rot = np.zeros((N_layers, Nfreqs, 9), dtype=complex)
eps_tmp = np.zeros((N_layers, Nfreqs, 3, 3))

for i in range(Nfreqs):
    eps_tmp[0, i, :, :] = np.array([[1**2, 0, 0], [0, 1**2, 0], [0, 0, 1**2]])  # Incidence Medium, must be isotropic and loss-less
    eps_tmp[-1, i, :, :] = np.array([[1**2, 0, 0], [0, 1**2, 0], [0, 0, 1**2]])  # Outgoing material can be lossy

for j in range(2, N_layers):
    if j % 2 == 0:
        d[j - 1] = 1e-6 * (0.38 + ((j) / (N_layers - 2)) * 0.48) / (4 * n_iso)
        eps_tmp[j - 1, :, 0, 0] = n1[:] ** 2
        eps_tmp[j - 1, :, 1, 1] = n1[:] ** 2
        eps_tmp[j - 1, :, 2, 2] = n1[:] ** 2
    else:
        d[j - 1] = 1e-6 * (0.38 + ((j) / (N_layers - 2)) * 0.48) / (4 * ne)
        eps_tmp[j - 1, :, 0, 0] = n2[:] ** 2
        eps_tmp[j - 1, :, 1, 1] = n1[:] ** 2
        eps_tmp[j - 1, :, 2, 2] = n1[:] ** 2

phi_temp = phi * pi / 180
eps_diag = np.zeros((Nfreqs, 3, 3), dtype=complex)

RT_all = {"Rp": np.zeros((len(phi), len(theta), Nfreqs)), "Rs": np.zeros((len(phi), len(theta), Nfreqs))}
# -

# ## Part 2: Run simulation for all incident angles

# +
# Run simulation
for ii in range(len(phi)):
    for jj in range(N_layers):
        for kk in range(Nfreqs):
            rotation_matrix = np.array(
                [[math.cos(-phi_temp[ii]), -math.sin(-phi_temp[ii]), 0], [math.sin(-phi_temp[ii]), math.cos(-phi_temp[ii]), 0], [0, 0, 1]]
            )  # rotate around z axis
            eps_diag[kk, :, :] = np.dot(rotation_matrix.T, np.dot(np.squeeze(eps_tmp[jj, kk, :, :]), rotation_matrix))

            n_rot[jj, :, 0] = np.emath.sqrt(eps_diag[:, 0, 0])
            n_rot[jj, :, 1] = np.emath.sqrt(eps_diag[:, 0, 1])
            n_rot[jj, :, 2] = np.emath.sqrt(eps_diag[:, 0, 2])
            n_rot[jj, :, 3] = np.emath.sqrt(eps_diag[:, 1, 0])
            n_rot[jj, :, 4] = np.emath.sqrt(eps_diag[:, 1, 1])
            n_rot[jj, :, 5] = np.emath.sqrt(eps_diag[:, 1, 2])
            n_rot[jj, :, 6] = np.emath.sqrt(eps_diag[:, 2, 0])
            n_rot[jj, :, 7] = np.emath.sqrt(eps_diag[:, 2, 1])
            n_rot[jj, :, 8] = np.emath.sqrt(eps_diag[:, 2, 2])

    RT = fdtd.stackrt(n_rot, d, f, theta)
    RT_all["Rp"][ii, :, :] = RT["Rp"].T
    RT_all["Rs"][ii, :, :] = RT["Rs"].T

# Visualize using matplotlib
phi_target = 0  # phi angle to be visualized
phi_idx = np.argmin(np.abs(phi - phi_target))

print("Max Rs =", np.max(RT_all["Rs"][phi_idx, :, :]))
print("Max Rp =", np.max(RT_all["Rp"][phi_idx, :, :]))

A, B = np.meshgrid(lambda1 * 1e9, theta, indexing="xy")

fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)

im1 = axes[0].pcolormesh(A, B, RT_all["Rp"][phi_idx, :, :], shading="auto", vmin=0, vmax=1)

im2 = axes[1].pcolormesh(A, B, RT_all["Rs"][phi_idx, :, :], shading="auto", vmin=0, vmax=1)

axes[0].set_title(f"Rp (φ = {phi[phi_idx]:.0f}°)")
axes[1].set_title(f"Rs (φ = {phi[phi_idx]:.0f}°)")

axes[0].set_xlabel("Wavelength [nm]")
axes[1].set_xlabel("Wavelength [nm]")
axes[0].set_ylabel("Theta [°]")

# Leave room for colorbar on the far right
fig.subplots_adjust(right=0.88)

# Dedicated colorbar axis
cbar_ax = fig.add_axes([0.90, 0.15, 0.02, 0.7])
fig.colorbar(im1, cax=cbar_ax)

plt.show()
# <img src="images/reflection_reflective_polarizer.png" width="900">
# -
