"""gpumd adapter specs for the held-out fit errors of a fitted potential and its forces.

GPUMD's `nep` executable (https://github.com/brucefan1983/GPUMD, read at v4.7:
src/main_nep/snes.cu, fitness.cu, dataset.cu, structure.cu) evaluates a trained
nep.txt on labelled structures. With `prediction 1` added to the nep.in used for
training it reads the nep.txt weights and writes, for the structures in
train.xyz, energy_train.out (predicted and reference energy per atom),
force_train.out (3 predicted and 3 reference force components per atom) and
virial_train.out (6 predicted and 6 reference virial components per atom).
Putting the held-out set in train.xyz therefore gives the held-out errors. Each
value is the raw RMSE over the predicted/reference pairs: the written energies
carry no offset removal. The predicted forces of the same file are the Forces
of the fitted potential on those structures.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import (
    FORCES,
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
)
from omai.representation.adapter import SpaceRepresentationSpec

_ROUTES = (
    "Prediction route: the nep.in used for training with `prediction 1` "
    "added (v4.7 takes the type order and descriptor hyperparameters from "
    "nep.in, not from the nep.txt header), the trained nep.txt, and the "
    "held-out set as train.xyz. Training-run route, with the held-out set as "
    "test.xyz: energy_test.out, force_test.out and virial_test.out from the "
    "last 100-generation report hold the same RMSEs for that report's "
    "nep.txt. Each RMSE is computed at full precision from the rows the "
    "code_api names: every row for energy and force, and for the virial only "
    "the rows of frames with a reference virial, since a frame without one "
    "carries -1e6 (structure.cu:345-349) and GPUMD's own RMSE skips it "
    "(dataset.cu:868). loss.out columns 8-10 of the last row (RMSE-E/F/V-Test, energy "
    "without offset removal, when no test.xyz frame sets energy_weight) print "
    "the same RMSEs to five decimals (%-13.5f, fitness.cu:492) and are a "
    "cross-check, not the value. loss.out columns 5-7 are training-set errors "
    "(energy after removal of the mean per-atom offset) and are not this node. "
    "The held-out-set sha256 is the sha256 of the xyz file evaluated "
    "(train.xyz on the prediction route, test.xyz on the training route). "
    "The model is identified by two sha256, of nep.txt and of the nep.in "
    "used: on the prediction route v4.7 skips the nep.txt header and reads "
    "the descriptor hyperparameters, cutoffs and type order from nep.in "
    "(snes.cu:376-395), so nep.txt alone does not fix the model. A GPUMD "
    "Forces record of the same evaluation carries the same three hashes."
)

GPUMD_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="gpumd",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "nep, prediction 1 added to the training nep.in: force_train.out (structure set as train.xyz), or force_test.out of a training run (structure set as test.xyz), columns 1-3, the NEP force -dE_NEP/dR, one row per atom in file order, eV/A",
    },
    notes=(
        "Columns 1-3 of force_train.out or force_test.out are the force "
        "evaluated with nep.txt, -dE_NEP/dR in eV/A, one row per atom over "
        "the structures and atoms of the xyz file in its order, printed with "
        "%g (fitness.cu:563-582 at v4.7). The prediction route reads "
        "train.xyz in file order (structure.cu:695-698 reorders only when "
        "prediction is 0) and writes force_train.out once (snes.cu:409, "
        "fitness.cu:628-646). Columns 4-6 copy the force labels of the xyz "
        "file as float32 (dataset.cu:218-220). They are the reference lineage "
        "of that file, not a GPUMD result, and this spec does not claim them. "
        "Conditions: the sha256 of the structure set evaluated (train.xyz on "
        "the prediction route, test.xyz on the training route), and the sha256 "
        "of nep.txt and of the nep.in used, which together fix the model. The "
        "record states the structure-set sha256, the fact a parity plot "
        "requires of its y records. The force file is an artifact pointer, "
        "outside identity. "
        "On the training route nep.txt and force_test.out are rewritten at "
        "every 100-generation report (fitness.cu:430, 463, 527-531), so a "
        "copied or interrupted run can pair a nep.txt with another report's "
        "force file. The nep.txt sha256 ties them. A training run also "
        "rewrites force_train.out every 1000 generations (fitness.cu:557-558), "
        "and when batch_size is below the number of structures its rows follow "
        "GPUMD's reordered structure order, not train.xyz order "
        "(structure.cu:695-698). It describes the final nep.txt only when "
        "the last report falls on a multiple of 1000 generations."
    ),
)

GPUMD_POTENTIAL_ENERGY_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_ENERGY_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_E": "ev_per_atom"},
    code_api={
        "rmse_E": "nep, prediction 1 added to the training nep.in, held-out set as train.xyz: energy_train.out, RMSE of column 1 (predicted) vs column 2 (reference), eV/atom",
    },
    notes=_ROUTES,
)

GPUMD_POTENTIAL_FORCE_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_FORCE_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_F": "eV_per_A"},
    code_api={
        "rmse_F": "nep, prediction 1 added to the training nep.in, held-out set as train.xyz: force_train.out, RMSE over the 3 pairs (columns 1-3 predicted vs 4-6 reference) of every row, eV/A",
    },
    notes=_ROUTES,
)

GPUMD_POTENTIAL_VIRIAL_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_VIRIAL_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_W": "ev_per_atom"},
    code_api={
        "rmse_W": "nep, prediction 1 added to the training nep.in, held-out set as train.xyz: virial_train.out, RMSE over the 6 pairs (columns 1-6 predicted vs 7-12 reference), skipping rows whose reference is -1e6 (structure without a virial or stress label), eV/atom",
    },
    notes=_ROUTES,
)
