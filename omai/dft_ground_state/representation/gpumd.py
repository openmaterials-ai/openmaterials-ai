"""gpumd adapter specs for the held-out fit errors of a fitted potential and its forces.

GPUMD's `nep` executable (https://github.com/brucefan1983/GPUMD, read at v4.7:
src/main_nep/snes.cu, fitness.cu, dataset.cu, structure.cu) evaluates a trained
nep.txt on labelled structures. With a nep.in, and for flexible ZBL a zbl.in,
written from nep.txt and `prediction 1` it reads the nep.txt weights and
writes, for the structures in
train.xyz, energy_train.out (predicted and reference energy per atom),
force_train.out (3 predicted and 3 reference force components per atom) and
virial_train.out (6 predicted and 6 reference virial components per atom).
Putting the held-out set in train.xyz therefore gives the held-out errors. Each
value is the raw RMSE over the predicted/reference pairs: the written energies
carry no offset removal. The predicted forces of the same file are the Forces
of the fitted potential on those structures.

A model is cited by ``conditions.potential_sha256``, the uid of a registered
model record whose only file of role ``model`` is nep.txt. The structure set
is cited by a dataset key (omai.evidence.DATASET_KEYS): ``heldout_set_sha256``
on PotentialForceFitError and ``structure_set_sha256`` on Forces.
"""

from __future__ import annotations

from omai.dft_ground_state.operator.nodes import (
    FORCES,
    POTENTIAL_ENERGY_FIT_ERROR,
    POTENTIAL_FORCE_FIT_ERROR,
    POTENTIAL_VIRIAL_FIT_ERROR,
)
from omai.representation.adapter import SpaceRepresentationSpec

# How the prediction route's nep.in and zbl.in follow from nep.txt at v4.7,
# line by line. GPUMD writes the header at fitness.cu:315-393 and the tail at
# 402-405, and reads nep.in keywords at parameters.cu:591-661.
_PREDICTION_INPUT = (
    "Prediction route inputs, written from nep.txt line by line (header "
    "written at fitness.cu:315-393, nep.in keywords read at "
    "parameters.cu:591-661), as omai/tools/nep_prediction_input.py writes "
    "them. The tool refuses a nep.txt whose count of value lines after the "
    "header differs from the count calculate_parameters derives from it "
    "(parameters.cu:201-234). The nep.in lines come in the order given here, since parse_cutoff "
    "refuses a cutoff line before the type line (parameters.cu:806-808). The "
    "first header line, `<model> <n> <el_1> ... "
    "<el_n>`, gives `version 3` for a nep3 model and `version 4` for nep4, "
    "`model_type 3` for a `_temperature` model and `model_type 0` otherwise, "
    "`charge_mode k` for `nep4_charge<k>` or `nep4_zbl_charge<k>`, with k "
    "from 1 to 3 as parse_charge_mode admits (parameters.cu:1293), and "
    "`type n el_1 ... el_n` with the elements in header order, which sets "
    "each atom's type index (structure.cu:172-177). A dipole or "
    "polarizability nep.txt is not a potential and is refused. A header "
    "`zbl rin rout` gives `zbl rout`, and parse_zbl sets the inner cutoff to "
    "half the outer (parameters.cu:778). nep.in cannot state the inner "
    "cutoff, so a header whose rin is not half its rout in float32 is "
    "refused. `zbl rin rout f` gives `zbl rout` "
    "and `use_typewise_cutoff_zbl f` (parameters.cu:1246-1265). `zbl 0 0` "
    "marks flexible ZBL. It gives `zbl 2`, inside the 1.0 to 2.5 A that "
    "parse_zbl admits and never read by the flexible branch "
    "(main_nep/nep.cu:650-664, main_nep/nep_charge.cu:896), "
    "and a zbl.in holding the 10 n(n+1)/2 values that follow the q-scalers at "
    "the end of nep.txt (fitness.cu:402-405), copied verbatim one per line in "
    "the order read_zbl_in reads them (parameters.cu:161-172). `cutoff rc_r "
    "rc_a [rc_r rc_a of each further type] NN_r NN_a` gives `cutoff` with "
    "every value but the two trailing neighbour counts (fitness.cu:381-387), "
    "so parse_cutoff reads 2 or 2n values as written (parameters.cu:810) and "
    "never takes the counts as a second type's cutoffs. The header prints "
    "the cutoff and ZBL values with %g, six significant digits, and the "
    "prediction evaluates the model at those printed values. `n_max`, "
    "`basis_size` and `l_max` copy their lines. `ANN m 0` gives `neuron m`. "
    "The nep.in ends with `prediction 1` and holds nothing else, and any "
    "other nep.in is refused. A run directory holds a zbl.in only for a "
    "flexible-ZBL model, because read_zbl_in switches any ZBL model to "
    "flexible parameters when the file exists. With the two files written "
    "this way nep.txt fixes the evaluation. zbl_sha256, the sha256 of that "
    "zbl.in, is a condition of a flexible-ZBL evaluation only, a cross-check "
    "that the zbl.in read was the one written. "
)

_ROUTES = (
    "Prediction route: the trained nep.txt, the nep.in and zbl.in written "
    "from it as below, and the held-out set as train.xyz. v4.7 takes the "
    "type order and descriptor hyperparameters from nep.in, not from the "
    "nep.txt header. "
    + _PREDICTION_INPUT +
    "Training-run route, with the held-out set as "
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
    "The model is nep.txt, cited by potential_sha256: nep.txt is the only "
    "file of role model. On the prediction route v4.7 skips the nep.txt "
    "header and reads the descriptor hyperparameters, cutoffs and type order "
    "from nep.in (snes.cu:376-395), so nep.txt alone does not fix the model "
    "unless the nep.in is the one written from its header, as above. The "
    "nep.in a training run read is not a condition. It goes into the model "
    "record's provenance as {kind: training_input, ref: <sha256>}. A GPUMD "
    "Forces record of the same evaluation carries the same potential_sha256, "
    "and the same zbl_sha256 for a flexible-ZBL model."
)

# The force fit error cites its held-out set as a dataset. The energy and
# virial fit errors keep the hash as a plain condition until a plot quotes them.
_FORCE_FIT_CONDITIONS = (
    " Conditions: heldout_set_sha256, the uid of the dataset evaluated, "
    "which a registered dataset record or the record's unregistered list "
    "holds, potential_sha256, and zbl_sha256 for a flexible-ZBL model. The "
    "training set is not a condition. The model record states it as "
    "training_set_sha256."
)

GPUMD_FORCES = SpaceRepresentationSpec(
    space=FORCES,
    representation_name="gpumd",
    observable_units={"F": "eV_per_A"},
    code_api={
        "F": "nep, prediction 1, nep.in and zbl.in written from nep.txt as the notes state: force_train.out (structure set as train.xyz), or force_test.out of a training run (structure set as test.xyz), columns 1-3, the NEP force -dE_NEP/dR, one row per atom in file order, eV/A",
    },
    notes=(
        "Columns 1-3 of force_train.out or force_test.out are the force "
        "evaluated with nep.txt, -dE_NEP/dR in eV/A, one row per atom over "
        "the structures and atoms of the xyz file in its order, printed with "
        "%g (fitness.cu:563-582 at v4.7). The prediction route reads "
        "train.xyz in file order (structure.cu:694-697 reorders only when "
        "prediction is 0) and writes force_train.out once (snes.cu:409, "
        "fitness.cu:628-646). Columns 4-6 copy the force labels of the xyz "
        "file as float32 (dataset.cu:218-220). They echo the labels of the "
        "cited dataset, the reference series of a parity plot. They are not a "
        "GPUMD result, and this spec does not claim them. "
        "Conditions: structure_set_sha256, the uid of the dataset evaluated "
        "(train.xyz on the prediction route, test.xyz on the training route), "
        "potential_sha256, the uid of the model whose only file of role model "
        "is nep.txt, and zbl_sha256 for a flexible-ZBL model. "
        + _PREDICTION_INPUT +
        "The record cites "
        "structure_set_sha256, the fact a parity plot requires of its y "
        "records. The force file is an artifact pointer, outside identity. "
        "The prediction route writes force_train.out, the name a training run "
        "gives its training-set file. The set hash tells the two apart: a "
        "training run's force_train.out covers the training set, whose sha256 "
        "differs from the held-out set's. "
        "On the training route nep.txt and force_test.out are rewritten at "
        "every 100-generation report (fitness.cu:430, 463, 527-531), so a "
        "copied or interrupted run can pair a nep.txt with another report's "
        "force file. The nep.txt sha256 ties them. A training run also "
        "rewrites force_train.out every 1000 generations (fitness.cu:557-558), "
        "and when batch_size is below the number of structures its rows follow "
        "GPUMD's reordered structure order, not train.xyz order "
        "(structure.cu:694-697). It describes the final nep.txt only when "
        "the last report falls on a multiple of 1000 generations."
    ),
)

GPUMD_POTENTIAL_ENERGY_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_ENERGY_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_E": "ev_per_atom"},
    code_api={
        "rmse_E": "nep, prediction 1, nep.in and zbl.in written from nep.txt as the notes state, held-out set as train.xyz: energy_train.out, RMSE of column 1 (predicted) vs column 2 (reference), eV/atom",
    },
    notes=_ROUTES,
)

GPUMD_POTENTIAL_FORCE_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_FORCE_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_F": "eV_per_A"},
    code_api={
        "rmse_F": "nep, prediction 1, nep.in and zbl.in written from nep.txt as the notes state, held-out set as train.xyz: force_train.out, RMSE over the 3 pairs (columns 1-3 predicted vs 4-6 reference) of every row, eV/A",
    },
    notes=_ROUTES + _FORCE_FIT_CONDITIONS,
)

GPUMD_POTENTIAL_VIRIAL_FIT_ERROR = SpaceRepresentationSpec(
    space=POTENTIAL_VIRIAL_FIT_ERROR,
    representation_name="gpumd",
    observable_units={"rmse_W": "ev_per_atom"},
    code_api={
        "rmse_W": "nep, prediction 1, nep.in and zbl.in written from nep.txt as the notes state, held-out set as train.xyz: virial_train.out, RMSE over the 6 pairs (columns 1-6 predicted vs 7-12 reference), skipping rows whose reference is -1e6 (structure without a virial or stress label), eV/atom",
    },
    notes=_ROUTES,
)
