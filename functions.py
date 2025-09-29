# FILE: functions.py
# PROJECT: DECARBIN
# AUTHOR: PAUL TAUTORAT
# MODULE DESCRIPTION: MODULE TO CALCULATE OPTION VALUES

# region 1. Import packages, scripts and define global variables
import pandas as pd
import numpy as np
import precalculations as pre
import math

# Number of possible "Year of Installation", taken from input_master.xlsx
N = pre.p["numberOfSteps"]

# endregion


def model(pp, c_ccs_dict, c_ccs_dict_trst, c_ccs_dict_en, c_emis_cumulated_dict, c_fs_dict_bio, c_fs_dict_bio_en,
          c_fs_dict_h2, c_fs_dict_h2_en, c_elec_dict, c_elec_dict_en, rov_flag, sensitivity_level, payback_check_dict,
          uncertainty, model_name):
    """
    3 Options, 3 uncertainties that are multiplied
    N = number of time steps in the tree (N-1 is amount of iterations with underlying uncertainty)
    c_ccs_dict["ref"]["tot"] = total cost of reference price curve CCS
    """

    q, q_non_ROV, q_original = pre.create_probability_matrices(sensitivity_level, model_name)
    # Define event probabilities and create matrix q containing all transition probabilities
    if model_name == "Myopic I":
        pathway_dicts, pathway_dicts_nonzero = pre.create_pathways(q_original)
    else:
        pathway_dicts, pathway_dicts_nonzero = pre.create_pathways(q)



    # region 2.1 Create cost tree from input costs for first uncertainty (CCS)
    CCS = np.zeros([pre.p['sc'], N])  # Create array filled with zeros in the size of sc * N
    # 8 because of the 8 states the model can be in (AAA, AAR, ARA, ARR, RAA, RAR, RRA, RRR)
    # N because of the N time steps that are modelled
    # This basically gives a matrix of yearly CCS costs per state/time step combination

    # Create CCS outside of the loop. Accordingly, it will not be overwritten in the loop.
    if pre.p['sc'] == 8:
        for i in range(N):
            for s in [0, 2]:
                CCS[s, i] = c_ccs_dict["caela"]["tot"][i]  # Fill the 0 and 2 with "caela" values
            for s in [1, 3]:
                CCS[s, i] = c_ccs_dict["caelr"]["tot"][i]  # Fill the 1 and 3 with "caelr" values
            for s in [4, 6]:
                CCS[s, i] = c_ccs_dict["crela"]["tot"][i]  # Fill the 4 and 6 with "crela" values
            for s in [5, 7]:
                CCS[s, i] = c_ccs_dict["crelr"]["tot"][i]  # Fill the 5 and 7 with "caela" values
    else:
        print("Error: Number of scenarios not defined correctly")

    # endregion
    
    # region 2.2 Create cost tree from input costs for third uncertainty (Electricity or Pipeline
    #  (in which case, ref and alt is the same))

    if pp["ELEC"] == 1:
        e_ref_vals = c_elec_dict_en["elr"]["en"]

        if uncertainty == "Electricity Price":
            e_alt_vals = c_elec_dict_en["ela"]["en"]
        else:
            e_alt_vals = c_elec_dict_en["elr"]["en"]

        elec_v = np.array([e_alt_vals, e_ref_vals,
                           e_alt_vals, e_ref_vals,
                           e_alt_vals, e_ref_vals,
                           e_alt_vals, e_ref_vals])

    ccs_en_ref_vals = c_ccs_dict_en["elr"]["en"]

    if uncertainty == "Electricity Price":
        ccs_en_alt_vals = c_ccs_dict_en["ela"]["en"]
    else:
        ccs_en_alt_vals = c_ccs_dict_en["elr"]["en"]

    ccs_en_v = np.array([ccs_en_alt_vals, ccs_en_ref_vals,
                         ccs_en_alt_vals, ccs_en_ref_vals,
                         ccs_en_alt_vals, ccs_en_ref_vals,
                         ccs_en_alt_vals, ccs_en_ref_vals])

    ccs_trst_ref_vals = c_ccs_dict_trst["crelr"]["trst"]
    if uncertainty == "Pipeline":
        trst_alt_vals = c_ccs_dict_trst["crela"]["trst"]
    else:
        trst_alt_vals = c_ccs_dict_trst["crelr"]["trst"]

    ccs_trst_v = np.array([trst_alt_vals, ccs_trst_ref_vals,
                           trst_alt_vals, ccs_trst_ref_vals,
                           trst_alt_vals, ccs_trst_ref_vals,
                           trst_alt_vals, ccs_trst_ref_vals])

    """
    ELEC = np.zeros([pre.p['sc'], N])  # Create array filled with zeros in the size of sc * N
    # 8 because of the 8 states the model can be in (AAA, AAR, ARA, ARR, RAA, RAR, RRA, RRR)
    # N because of the N time steps that are modelled
    # This basically gives a matrix of yearly ELEC costs per state/time step combination
    
    if pre.p['sc'] == 8:
        for i in range(N):
            for s in [0, 2, 4, 6]:
                ELEC[s, i] = c_elec_dict["ela"]["tot"][i]  # Fill the even numbers with "ela" values
            for s in [1, 3, 5, 7]:
                ELEC[s, i] = c_elec_dict["elr"]["tot"][i]  # Fill the uneven numbers with "elr" values

    """
    FS_BIO = np.zeros([pre.p['sc'], N])
    FS_H2 = np.zeros([pre.p['sc'], N])  # Create array filled with zeros in the size of sc * N
    # 8 because of the 8 states the model can be in (AAA, AAR, ARA, ARR, RAA, RAR, RRA, RRR)
    # N because of the N time steps that are modelled
    # This basically gives a matrix of yearly FS costs per state/time step combination

    for i in range(N):
        for s in [0, 2, 4, 6]:
            FS_BIO[s, i] = c_fs_dict_bio["ela"]["tot"][i]  # Fill the even numbers with "ela" values
            FS_H2[s, i] = c_fs_dict_h2["ela"]["tot"][i]  # Fill the even numbers with "ela" values
        for s in [1, 3, 5, 7]:
            FS_BIO[s, i] = c_fs_dict_bio["elr"]["tot"][i]  # Fill the uneven numbers with "elr" values
            FS_H2[s, i] = c_fs_dict_h2["elr"]["tot"][i]  # Fill the uneven numbers with "elr" values

    fs_bio_en_ref_vals = c_fs_dict_bio_en["elr"]["en"]
    if uncertainty == "Electricity Price":
        fs_bio_en_alt_vals = c_fs_dict_bio_en["ela"]["en"]
    else:
        fs_bio_en_alt_vals = c_fs_dict_bio_en["elr"]["en"]

    fs_bio_en_v = np.array([fs_bio_en_alt_vals, fs_bio_en_ref_vals,
                            fs_bio_en_alt_vals, fs_bio_en_ref_vals,
                            fs_bio_en_alt_vals, fs_bio_en_ref_vals,
                            fs_bio_en_alt_vals, fs_bio_en_ref_vals])

    c_fs_h2_en_ref_vals = c_fs_dict_h2_en["elr"]["en"]
    if uncertainty == "Electricity Price":
        c_fs_h2_en_alt_vals = c_fs_dict_h2_en["ela"]["en"]
    else:
        c_fs_h2_en_alt_vals = c_fs_dict_h2_en["elr"]["en"]

    fs_h2_en_v = np.array([c_fs_h2_en_alt_vals, c_fs_h2_en_ref_vals,
                            c_fs_h2_en_alt_vals, c_fs_h2_en_ref_vals,
                            c_fs_h2_en_alt_vals, c_fs_h2_en_ref_vals,
                            c_fs_h2_en_alt_vals, c_fs_h2_en_ref_vals])

    # endregion

    # region 2.3 Create CO2 cost savings price matrix based on decarbonization option and state of the price paths
    """
    1st level (EM_CCS_v vs. EM_fs_v vs. EM_ccsFs_v vs. EM_ccs_addEnergy vs EM_elec_v): differentiating by combination
    of executed options
    
    2nd level (AAA, AAR, ARA, ARR, RAA, RAR, RRA, RRR): differentiating
    by the state of all three price paths

    1: AAA, CCS price on alternative path, CO2 price on alternative path, Electricity price on alternative path
    2: AAR, CCS price on alternative path, CO2 price on alternative path, Electricity price on reference path
    3: ARA, CCS price on alternative path, CO2 price on reference path,   Electricity price on alternative path
    4: ARR, CCS price on alternative path, CO2 price on reference path,   Electricity price on reference path
    5: RAA, CCS price on reference path,   CO2 price on alternative path, Electricity price on alternative path
    6: RAR, CCS price on reference path,   CO2 price on alternative path, Electricity price on reference path
    7: RRA, CCS price on reference path,   CO2 price on reference path,   Electricity price on alternative path
    8: RRR, CCS price on reference path,   CO2 price on reference path,   Electricity price on reference path
    
    3rd level (one column per time step (i.e. 2025, 2030, ...)): differentiating by year
    """

    # contains one array per combination of decarbonization options
    # Reference and alternate scenarios for carbon emissions
    alt_vals = c_emis_cumulated_dict["alt"]
    ref_vals = c_emis_cumulated_dict["ref"]

    if pre.p['numberOfUncertainties'] == 3:

        EM_v = [np.array([alt_vals[key], alt_vals[key],
                          ref_vals[key], ref_vals[key],
                          alt_vals[key], alt_vals[key],
                          ref_vals[key], ref_vals[key]]) for key in ref_vals.keys()]

        if pre.p['CCfD'] == 1 and pre.pp["industry"] in ["cement", "chemical"]:
            EM_v = [np.array([ref_vals[key], ref_vals[key],
                              ref_vals[key], ref_vals[key],
                              ref_vals[key], ref_vals[key],
                              ref_vals[key], ref_vals[key]]) for key in ref_vals.keys()]

            # CCfD does not apply to FS, thus replace selected elements by original "alt" values
            EM_v[1][[0, 1, 4, 5]] = np.array([alt_vals["fs_bio"], alt_vals["fs_bio"],
                                              alt_vals["fs_bio"], alt_vals["fs_bio"]])
            EM_v[2][[0, 1, 4, 5]] = np.array([alt_vals["fs_h2"], alt_vals["fs_h2"],
                                              alt_vals["fs_h2"], alt_vals["fs_h2"]])

            EM_v[8][[0, 1, 4, 5]] = np.array([alt_vals["elec"], alt_vals["elec"],
                                              alt_vals["elec"], alt_vals["elec"]])
    else:
        print("Error: Number of uncertainties not defined correctly")

    # endregion

    # region 2.4 Calculate option values for last time step

    # Define empty arrays and define EM structure equivalent to EM_v
    option = np.zeros([pre.p['sc'], 3, N])
    option_exerc = np.zeros([pre.p['sc'], 3, N], dtype=int)
    df_option_benefit_0 = pd.DataFrame()
    df_option_benefit_1 = pd.DataFrame()
    df_option_benefit_2 = pd.DataFrame()

    # P_1001, P_100x, P_000x, P_x001, \
    P_0000, P_1100, P_1010, P_1000, P_0100, P_0010, P_0001, P_1x00, P_10x0, P_0x00, P_00x0, P_x100, P_x010, P_x000, \
        EM_ccs, EM_fs_bio, EM_fs_h2, EM_ccsFs_bio, EM_ccsFs_h2, EM_ccs_addEnergy, EM_ccsFs_bio_addEnergy, EM_ccsFs_h2_addEnergy, EM_elec \
        = (np.zeros([pre.p['sc'], N]) for i in range(23))
    EM = [EM_ccs, EM_fs_bio, EM_fs_h2, EM_ccsFs_bio, EM_ccsFs_h2, EM_ccs_addEnergy, EM_ccsFs_bio_addEnergy, EM_ccsFs_h2_addEnergy, EM_elec]
    ELEC_elec = np.zeros([pre.p['sc'], N])
    ELEC = ELEC_elec
    CCS_ccs = np.zeros([pre.p['sc'], N])
    CCS_en = np.zeros([pre.p['sc'], N])
    CCS = CCS_ccs

    # "option" has three dimensions:
    # 1st: Either for 4 or 8 scenarios defined based on uncertainties
    # 2nd: 0 = all options still open, 1 = option 1 still open, 2 = option 2 still open, 3 = option 3 still open
    # 3rd: N timestep
    # option 1 = CCS; options 2 = FS_BIO; options 3 = FS_H2; option 4 = ELEC

    all_options = {
        "P_0000": P_0000,  # do nothing
        "P_1100": P_1100,  # install CCS and FS_BIO
        "P_1010": P_1010,  # install CCS and FS_H2
        # "P_1001": P_1001,  # install CCS and ELEC
        "P_1000": P_1000,  # install CCS
        "P_0100": P_0100,  # install FS_BIO
        "P_0010": P_0010,  # install FS_H2
        "P_0001": P_0001,  # install ELEC
        "P_1x00": P_1x00,  # install CCS if FS_BIO was chosen before
        "P_10x0": P_10x0,  # install CCS if FS_H2 was chosen before
        # "P_100x": P_100x,  # install CCS if ELEC was chosen before
        "P_0x00": P_0x00,  # do not install CCS if FS_BIO was chosen before
        "P_00x0": P_00x0,  # do not install CCS if FS_H2 was chosen before
        # "P_000x": P_000x,  # do not install CCS if ELEC was chosen before
        "P_x100": P_x100,  # install FS_BIO if CCS was chosen before
        "P_x010": P_x010,  # install FS_H2 if CCS was chosen before
        # "P_x001": P_x001,  # install ELEC if CCS was chosen before
        "P_x000": P_x000,  # do nothing if CCS was chosen before
    }

    # Fill the last column of EM (and thereby the last columns of EM_ccs, EM_fs, etc.). These values are needed
    # to calculate the options values for the last timestep in the following
    # if it has length N, the last column (i.e. the last timestep) has the index N-1 because we start counting at 0

    for EM_sum, vector in zip(EM, EM_v):  # if installed in last time period, it is simply the last entry.
        EM_sum[[0, 1, 4, 5], N - 1] = vector[0, N - 1, N - 1]  # 1st: scenario, 2nd: installation year, 3rd: period.
        EM_sum[[2, 3, 6, 7], N - 1] = (1 - pre.p[f'q2_5']) * vector[2, N - 1, N - 1] +\
                                           pre.p[f'q2_5']  * vector[0, N - 1, N - 1]

    if uncertainty == "Electricity Price":
        if pp["ELEC"] == 1:
            ELEC[[0, 2, 4, 6], N - 1] = elec_v[0, N - 1, N - 1]
            ELEC[[1, 3, 5, 7], N - 1] = (1 - pre.p[f'q3_5']) * elec_v[1, N - 1, N - 1] +\
                                             pre.p[f'q3_5']  * elec_v[0, N - 1, N - 1]

        FS_BIO[[0, 2, 4, 6], N - 1] = fs_bio_en_v[0, N - 1, N - 1]
        FS_BIO[[1, 3, 5, 7], N - 1] = (1 - pre.p[f'q3_5']) * fs_bio_en_v[1, N - 1, N - 1] +\
                                           pre.p[f'q3_5']  * fs_bio_en_v[0, N - 1, N - 1]

        FS_H2[[0, 2, 4, 6], N - 1] = fs_h2_en_v[0, N - 1, N - 1]
        FS_H2[[1, 3, 5, 7], N - 1] = (1 - pre.p[f'q3_5']) * fs_h2_en_v[1, N - 1, N - 1] +\
                                          pre.p[f'q3_5']  * fs_h2_en_v[0, N - 1, N - 1]

        CCS_en[[0, 2, 4, 6], N - 1] = ccs_en_v[0, N - 1, N - 1]
        CCS_en[[1, 3, 5, 7], N - 1] = (1 - pre.p[f'q3_5']) * ccs_en_v[1, N - 1, N - 1] +\
                                           pre.p[f'q3_5']  * ccs_en_v[0, N - 1, N - 1]

    elif uncertainty == "Pipeline":
        CCS[[0, 2, 4, 6], N - 1] = ccs_trst_v[0, N - 1, N - 1]
        CCS[[1, 3, 5, 7], N - 1] = (1 - pre.p[f'q3_5']) * ccs_trst_v[1, N - 1, N - 1] +\
                                        pre.p[f'q3_5']  * ccs_trst_v[0, N - 1, N - 1]
    else:
        "Error: Uncertainty not defined"

    if pp["ELEC"] == 1:
        # Join the uncertain part and the certain part together
        # take any of the two ela or elr as they should not differ. Contains only OM and I
        ELEC[:, N - 1] = ELEC[:, N - 1] + c_elec_dict["ela"]["tot"][N-1]

    # Apply caela to the first four scenarios and crela to the last four scenarios
    CCS[[0,2], N - 1] = CCS[[0,2], N - 1] + c_ccs_dict["caela"]["tot"][N - 1] + CCS_en[[0,2], N - 1]
    CCS[[1,3], N - 1] = CCS[[1,3], N - 1] + c_ccs_dict["caela"]["tot"][N - 1] + CCS_en[[1,3], N - 1]
    CCS[[4,6], N - 1] = CCS[[4,6], N - 1] + c_ccs_dict["crela"]["tot"][N - 1] + CCS_en[[4,6], N - 1]
    CCS[[5,7], N - 1] = CCS[[5,7], N - 1] + c_ccs_dict["crela"]["tot"][N - 1] + CCS_en[[5,7], N - 1]

    # Apply ela to the first, third, fifth and seventh scenarios and elr to the second, fourth, sixth and eighth scenarios
    FS_BIO[[0, 2, 4, 6], N - 1] = FS_BIO[[0, 2, 4, 6], N - 1] + c_fs_dict_bio["ela"]["tot"][N - 1]
    FS_BIO[[1, 3, 5, 7], N - 1] = FS_BIO[[1, 3, 5, 7], N - 1] + c_fs_dict_bio["elr"]["tot"][N - 1]
    FS_H2[[0, 2, 4, 6], N - 1] = FS_H2[[0, 2, 4, 6], N - 1] + c_fs_dict_h2["ela"]["tot"][N - 1]
    FS_H2[[1, 3, 5, 7], N - 1] = FS_H2[[1, 3, 5, 7], N - 1] + c_fs_dict_h2["elr"]["tot"][N - 1]

    P_1000[:, N - 1] = (EM_ccs[:, N - 1] - EM_ccs_addEnergy[:, N - 1] - CCS[:, N - 1]) * payback_check_dict["P_1000"][:, N - 1]
    P_0100[:, N - 1] = (EM_fs_bio[:, N - 1] - FS_BIO[:, N - 1]) * payback_check_dict["P_0100"][:, N - 1]  
    P_0010[:, N - 1] = (EM_fs_h2[:, N - 1]  - FS_H2[:, N - 1])  * payback_check_dict["P_0010"][:, N - 1]

    # Set values of staggered options to zero in case of steel
    if pp["industry"] == "steel":
        P_1100[:, N - 1], P_1010[:, N - 1], P_1x00[:, N - 1], P_10x0[:, N - 1], P_x100[:, N - 1], P_x010[:, N - 1] = 0, 0, 0, 0, 0, 0

    else:
        P_1100[:, N - 1] = (EM_ccsFs_bio[:, N - 1] - EM_ccsFs_bio_addEnergy[:, N - 1] - CCS[:, N - 1] - FS_BIO[:, N - 1]) * payback_check_dict["P_1100"][:, N - 1]
        P_1010[:, N - 1] = (EM_ccsFs_h2[:, N - 1]  - EM_ccsFs_h2_addEnergy[:, N - 1]  - CCS[:, N - 1] - FS_H2[:, N - 1])  * payback_check_dict["P_1010"][:, N - 1]
        P_1x00[:, N - 1] = (EM_ccsFs_bio[:, N - 1] - EM_fs_bio[:, N - 1] - EM_ccsFs_bio_addEnergy[:, N - 1] - CCS[:, N - 1]) * payback_check_dict["P_1x00"][:, N - 1]
        P_10x0[:, N - 1] = (EM_ccsFs_h2[:, N - 1]  - EM_fs_h2[:, N - 1]  - EM_ccsFs_h2_addEnergy[:, N - 1]  - CCS[:, N - 1]) * payback_check_dict["P_10x0"][:, N - 1]
        P_x100[:, N - 1] = (EM_ccsFs_bio[:, N - 1] - EM_ccs[:, N - 1] - EM_ccsFs_bio_addEnergy[:, N-1] + EM_ccs_addEnergy[:, N-1] - FS_BIO[:, N - 1]) * payback_check_dict["P_x100"][:, N - 1]
        P_x010[:, N - 1] = (EM_ccsFs_h2[:, N - 1]  - EM_ccs[:, N - 1] - EM_ccsFs_h2_addEnergy[:, N-1]  + EM_ccs_addEnergy[:, N-1] -  FS_H2[:, N - 1]) * payback_check_dict["P_x010"][:, N - 1]

    P_0001[:, N - 1] = (EM_elec[:, N - 1] - ELEC[:, N - 1]) * payback_check_dict["P_0001"][:, N - 1]
    # Determine what options can be chosen based on inputs in the sheet

    options_1, options_2, options_3 = enable_options(pp, all_options, step=N-1)

    option[:, 0, N - 1] = np.maximum.reduce(options_1)  # all options open
    option[:, 1, N - 1] = np.maximum.reduce(options_2)  # only option 1 still open
    option[:, 2, N - 1] = np.maximum.reduce(options_3)  # only option 2 still open

    option_exerc, option_exerc_single = create_option_exerc_array(N - 1, option, option_exerc, P_0000, P_1000,
                                                                  P_0100, P_0010, P_0001, P_1100, P_1010, P_0x00,
                                                                  P_00x0, P_x000, P_1x00, P_10x0, P_x100, P_x010,
                                                                  pathway_dicts_nonzero)

    # endregion

    # region 2.5 Calculate option values for all but last time step
    rev_ind = 1  # reverse index - starting at second to last timestep with 1 and increasing by 1 per iteration
    discFac = 1 / (1 + pp['r']) ** pre.p['lengthOfSteps']
    for i in range(N - 2, -1, -1):  # starting from second to last, going backwards - loop through columns (time steps)

        # Loop through all elements of EM and call the function calc_ets_price_until_end for each element
        for EM_sum, EM_vector in zip(EM, EM_v):
            EM_sum = until_end(i, rev_ind, EM_sum, EM_vector, "ETS")

        if uncertainty == "Electricity Price":
            if pp["ELEC"] == 1:
                ELEC = until_end(i, rev_ind, ELEC, elec_v, "ELEC")
            FS_BIO = until_end(i, rev_ind, FS_BIO, fs_bio_en_v, "FS_BIO")
            FS_H2 = until_end(i, rev_ind, FS_H2, fs_h2_en_v, "FS_H2")

            CCS_en = until_end(i, rev_ind, CCS_en, ccs_en_v, "ELEC")

        else:
            CCS = until_end(i, rev_ind, CCS, ccs_trst_v, "CCS")

        if pp["ELEC"] == 1:
            # Join the uncertain part and the certain part together
            # take any of the two ela or elr as they should not differ. Contains only OM and I
            ELEC[:, i] = ELEC[:, i] + c_elec_dict["ela"]["tot"][i]

        # Apply caela to the first four scenarios and crela to the last four scenarios
        CCS[[0, 2], i] = CCS[[0, 2], i] + c_ccs_dict["caela"]["tot"][i] + CCS_en[[0, 2], i]
        CCS[[1, 3], i] = CCS[[1, 3], i] + c_ccs_dict["caela"]["tot"][i] + CCS_en[[1, 3], i]
        CCS[[4, 6], i] = CCS[[4, 6], i] + c_ccs_dict["crela"]["tot"][i] + CCS_en[[4, 6], i]
        CCS[[5, 7], i] = CCS[[5, 7], i] + c_ccs_dict["crela"]["tot"][i] + CCS_en[[5, 7], i]

        # Apply ela to the first, third, fifth and seventh scenarios and elr to the second, fourth, sixth and eighth scenarios
        FS_BIO[[0, 2, 4, 6], i] = FS_BIO[[0, 2, 4, 6], i] + c_fs_dict_bio["ela"]["tot"][i]
        FS_BIO[[1, 3, 5, 7], i] = FS_BIO[[1, 3, 5, 7], i] + c_fs_dict_bio["elr"]["tot"][i]
        FS_H2[[0, 2, 4, 6], i] = FS_H2[[0, 2, 4, 6], i] + c_fs_dict_h2["ela"]["tot"][i]
        FS_H2[[1, 3, 5, 7], i] = FS_H2[[1, 3, 5, 7], i] + c_fs_dict_h2["elr"]["tot"][i]

        # if 00 is chosen in i, afterwards in i+1 only 11, 01, 10, 00 possible leading to option[...,0,i+1] in i+1
        # if 10 is chosen in i, afterwards in i+1 only x1 or x0 possible leading to option[...,2,i+i] for i+1
        # if 01 is chosen in i, afterwards in i+1 only 1x or 0x possible leading to option[...,1,i+1] for i+1
        # if 11 is chosen in i, afterwards in i+1 no options left
        # As probability can vary by time step, the probability matrix used depends on the time step. (q[i])
        # rov_flag turns options on or off and hence switches between myopic view (non ROV) model and ROV model
        P_0000[:, i] =  discFac * np.dot(option[:, 0, i + 1], q_non_ROV[i]) * rov_flag
        P_1000[:, i] = (discFac * np.dot(option[:, 2, i + 1], q_non_ROV[i]) * rov_flag + EM_ccs[:, i] - EM_ccs_addEnergy[:, i] - CCS[:, i]) * payback_check_dict["P_1000"][:, i]
        P_0100[:, i] = (discFac * np.dot(option[:, 1, i + 1], q_non_ROV[i]) * rov_flag + EM_fs_bio[:, i] - FS_BIO[:, i]) * payback_check_dict["P_0100"][:, i]
        P_0010[:, i] = (discFac * np.dot(option[:, 1, i + 1], q_non_ROV[i]) * rov_flag + EM_fs_h2[:, i]  - FS_H2[:, i])   * payback_check_dict["P_0010"][:, i]

        # Set values of staggered options to zero in case of steel
        if pp["industry"] == "steel":
            P_1100[:, i], P_1010[:, i], P_0x00[:, i], P_00x0[:, i], P_x000[:, i], P_1x00[:, i], P_10x0[:, i], P_x100[:, i], P_x010[:, i] = 0, 0, 0, 0, 0, 0, 0, 0, 0
        else:
            P_1100[:, i] = (EM_ccsFs_bio[:, i] - EM_ccsFs_bio_addEnergy[:, i] - CCS[:, i] - FS_BIO[:, i]) * payback_check_dict["P_1100"][:, i]
            P_1010[:, i] = (EM_ccsFs_h2[:, i]  - EM_ccsFs_h2_addEnergy[:, i]  - CCS[:, i] - FS_H2[:, i])  * payback_check_dict["P_1010"][:, i]
            # if 0x is chosen in i, afterwards in i+1 only 1x or  0x possible leading to option[...,1,i+1]
            # if x0 is chosen in i, afterwards in i+1 only x0 and x1 possible leading to option[...,2,i+1]
            # if 1x is chosen in i, afterwards in i+1 no options left
            # if x1 is chosen in i, afterwards in i+1 no options left
            P_0x00[:, i] = discFac * np.dot(option[:, 1, i + 1], q_non_ROV[i]) * rov_flag
            P_00x0[:, i] = discFac * np.dot(option[:, 1, i + 1], q_non_ROV[i]) * rov_flag
            P_x000[:, i] = discFac * np.dot(option[:, 2, i + 1], q_non_ROV[i]) * rov_flag
            P_1x00[:, i] = (EM_ccsFs_bio[:, i] - EM_fs_bio[:, i] - EM_ccsFs_bio_addEnergy[:, i] - CCS[:, i]) * payback_check_dict["P_1x00"][:, i]
            P_10x0[:, i] = (EM_ccsFs_h2[:, i] - EM_fs_h2[:, i] - EM_ccsFs_h2_addEnergy[:, i] - CCS[:, i])    * payback_check_dict["P_10x0"][:, i]
            P_x100[:, i] = (EM_ccsFs_bio[:, i] - EM_ccs[:, i] - EM_ccsFs_bio_addEnergy[:, i] + EM_ccs_addEnergy[:, i] - FS_BIO[:, i]) * payback_check_dict["P_x100"][:, i]
            P_x010[:, i] = (EM_ccsFs_h2[:, i] - EM_ccs[:, i] - EM_ccsFs_h2_addEnergy[:, i] + EM_ccs_addEnergy[:, i]   - FS_H2[:, i])  * payback_check_dict["P_x010"][:, i]
        P_0001[:, i] = (EM_elec[:, i] - ELEC[:, i]) * payback_check_dict["P_0001"][:, i]

        df_option_benefit_0 = pd.concat([df_option_benefit_0, pd.DataFrame(discFac * np.dot(option[:, 0, i + 1], q_non_ROV[i]) * rov_flag)], axis=1)
        df_option_benefit_1 = pd.concat([df_option_benefit_1, pd.DataFrame(discFac * np.dot(option[:, 1, i + 1], q_non_ROV[i]) * rov_flag)], axis=1)
        df_option_benefit_2 = pd.concat([df_option_benefit_2, pd.DataFrame(discFac * np.dot(option[:, 2, i + 1], q_non_ROV[i]) * rov_flag)], axis=1)

        # Determine what options can be chosen based on inputs in the sheet
        options_1, options_2, options_3 = enable_options(pp, all_options, step=i)

        option[:, 0, i] = np.maximum.reduce(options_1)  # 1st row: all options open
        option[:, 1, i] = np.maximum.reduce(options_2)  # 2nd row: only option 1 still open
        option[:, 2, i] = np.maximum.reduce(options_3)  # 3rd row: only option 2 still open

        if i == 0:
            option_exerc, option_exerc_single, option_exerc_pathway, option_exerc_pathway_single = \
                create_option_exerc_array(i, option, option_exerc, P_0000, P_1000,
                                          P_0100, P_0010, P_0001, P_1100, P_1010, P_0x00,
                                          P_00x0, P_x000, P_1x00, P_10x0, P_x100, P_x010,
                                          pathway_dicts_nonzero)
        else:
            option_exerc, option_exerc_single = \
                create_option_exerc_array(i, option, option_exerc, P_0000, P_1000,
                                          P_0100, P_0010, P_0001, P_1100, P_1010, P_0x00,
                                          P_00x0, P_x000, P_1x00, P_10x0, P_x100, P_x010,
                                          pathway_dicts_nonzero)

        rev_ind += 1
    # endregion

    # region 2.6 Define arrays and dicts to be returned
    # This array stays as is to capture data for plotting and any other purposes.
    P = np.array([P_0000, P_1000, P_0100, P_0010, P_0001,
                  P_1100, P_1010, P_0x00, P_00x0, P_x000,
                  P_1x00, P_10x0, P_x100, P_x010])

    list_of_scenarios = ["AAA", "AAR", "ARA", "ARR", "RAA", "RAR", "RRA", "RRR"]
    # Set index to list of scenarios
    df_option_benefit_0.index = list_of_scenarios
    df_option_benefit_1.index = list_of_scenarios
    df_option_benefit_2.index = list_of_scenarios

    # Since there is no value to "waiting" in the last time step, this is considered to be 0.
    df_option_benefit_0[5] = 0
    df_option_benefit_1[5] = 0
    df_option_benefit_2[5] = 0

    df_option_benefit_0.columns = range(0, pre.p['numberOfSteps'])
    df_option_benefit_1.columns = range(0, pre.p['numberOfSteps'])
    df_option_benefit_2.columns = range(0, pre.p['numberOfSteps'])

    dict_option_benefit = {
                "P_0000": df_option_benefit_0,
                "P_1000": df_option_benefit_2,
                "P_0100": df_option_benefit_1,
                "P_0010": df_option_benefit_1,
                "P_0x00": df_option_benefit_1,
                "P_00x0": df_option_benefit_1,
                "P_x000": df_option_benefit_2
        }

    EM_dict = {
        'ccs': EM_ccs,
        'fs_bio': EM_fs_bio,
        'fs_h2': EM_fs_h2,
        'ccsFs_bio': EM_ccsFs_bio,
        'ccsFs_h2': EM_ccsFs_h2,
        'ccs_addEnergy': EM_ccs_addEnergy,
        'ccsFs_bio_addEnergy': EM_ccsFs_bio_addEnergy,
        'ccsFs_h2_addEnergy': EM_ccsFs_h2_addEnergy,
        'elec': EM_elec
    }
    # endregion

    return (option_exerc, option_exerc_single, option_exerc_pathway, option_exerc_pathway_single, pathway_dicts_nonzero,
            P, dict_option_benefit, CCS, EM_dict, ELEC, FS_BIO, FS_H2)

# region 3. Define functions used in this script


def create_option_exerc_array(i, option, option_exerc, P_0000, P_1000, P_0100, P_0010, P_0001, P_1100,
                              P_1010, P_0x00, P_00x0, P_x000, P_1x00, P_10x0, P_x100, P_x010, pathway_dicts_nonzero):
    """
    Create arrays containing information on executed options
    """
    list_of_scenarios = ["AAA", "AAR", "ARA", "ARR", "RAA", "RAR", "RRA", "RRR"]
    # first dimension: scenario
    # second dimension: row, i.e., all options open, option 1 (CCS) open, option 2/3 (FS) open
    # third dimension: time step


    # region 3.1. Write into option_exerc array

    for s in range(pre.p['sc']):
        # 1st row: all four options and combinations possible

        option_exerc[s, 0, i] = 0 if option[s, 0, i] == P_0000[s, i] \
                           else 1 if option[s, 0, i] == P_1000[s, i] \
                           else 2 if option[s, 0, i] == P_0100[s, i] \
                           else 3 if option[s, 0, i] == P_0010[s, i] \
                           else 4 if option[s, 0, i] == P_0001[s, i] \
                           else 12 if option[s, 0, i] == P_1100[s, i] \
                           else 13 if option[s, 0, i] == P_1010[s, i] \
                           else print("There seems to be an error")

        # 2nd row: option 1 (CCS) still possible
        # -999 is a placeholder for an empty array when none of the options are enabled(specifically: H2 and Bio)
        option_exerc[s, 1, i] = 0 if option[s, 1, i] == P_0x00[s, i] \
                           else 0 if option[s, 1, i] == P_00x0[s, i] \
                           else 1 if option[s, 1, i] == P_1x00[s, i] \
                           else 1 if option[s, 1, i] == P_10x0[s, i] \
                           else 0 if option[s, 1, i] == -999         \
                           else print("There seems to be an error")

        # 3rd row: option 2/3 (FS) still possible
        option_exerc[s, 2, i] = 0 if option[s, 2, i] == P_x000[s, i] \
                           else 2 if option[s, 2, i] == P_x100[s, i] \
                           else 3 if option[s, 2, i] == P_x010[s, i] \
                           else print("There seems to be an error")
    #endregion

    # region 3.2. Per scenario: Create a single array containing exercised option if scenario was to stay the samae

    def collapse(option_exerc):
        option_exerc_single = np.zeros([len(option_exerc), len(option_exerc[0][0])], dtype=int)
        # Choices made per scenario for all 3 lines
        for s in range(len(option_exerc)):
            option_exerc_s = option_exerc[s, :, :].copy()
            # Loop over all 3 lines in order: All Open, CCS Open, FS Open
            for line in range(3):
                if line == 0:
                    current_line = option_exerc_s[line]
                    nonzero_flag = False  # initialize flag
                    for idx, element in enumerate(current_line):
                        if nonzero_flag == True:
                            current_line[idx] = 0
                        # Set the flag. If a decision is taken, in the future, cannot take other decisions as "All Open"
                        # no longer applicable. Move to CCS Open or FS Open line.
                        if element != 0:
                            nonzero_flag = True
                # CCS Open line
                elif line == 1:
                    current_line = option_exerc_s[line]  # CCS Open line
                    reference_line = option_exerc_s[line-1]  # All Open line
                    disable_flag = False  # initialize flag
                    for idx, element in enumerate(current_line):
                        for i in range(idx+1):
                            if disable_flag == True:
                                current_line[idx] = 0
                            # If CCS, CCS+Bio, CCS+H2 or ELEC done before, cannot do CCS in the future.
                            # current_line[max(i-1,0)] == 1 is to ensure that if CCS is done in the previous time step(s),
                            # cannot do CCS in the current time step.
                            if reference_line[i] in [1, 12, 13, 4] or current_line[max(i-1, 0)] == 1:
                                disable_flag = True
                        if disable_flag == True:
                            current_line[idx] = 0
                        # Make sure that either Bio or H2 were chosen before
                        if reference_line[0:idx].sum() != 2 and reference_line[0:idx].sum() != 3:
                            current_line[idx] = 0
                # FS Open line
                elif line == 2:
                    current_line = option_exerc_s[line]  # FS Open line
                    reference_line = option_exerc_s[line-2]  # All Open line
                    disable_flag = False  # initialize flag
                    for idx, element in enumerate(current_line):
                        for i in range(idx+1):
                            if disable_flag == True:
                                current_line[idx] = 0
                            # If FS (2 or 3), CCS+Bio (12), CCS+H2 (13) or ELEC (4), cannot do FS in the future.
                            # current_line[max(i-1,0)] in [2,3] is to ensure that if FS is done in the previous time
                            # step(s), cannot do FS in the current time step. max(i-1,0) is to ensure that this is not
                            # done for the first time step as there are no previous decisions.
                            if reference_line[i] in [2, 3, 12, 13, 4] or current_line[max(i-1, 0)] in [2, 3]:
                                disable_flag = True
                        if disable_flag == True:
                            current_line[idx] = 0
                        # Make sure that either CCS or ELEC were chosen before
                        if reference_line[0:idx].sum() != 1:
                            current_line[idx] = 0

            # Fixing special conditions when investment decisions are taken already in very first time step.
            # If CCS is chosen in the first time step, confirm FS BIO in the second time step.
            # If CCS is chosen in the first time step, confirm FS H2 in the second time step.
            # If FS BIO is chosen in the first time step, confirm CCS in the second time step.


            # Make sure this is not the first iteration as option_exerc[s][2][1] is not defined for the first time step
            if len(option_exerc[s][2]) > 1:
                if option_exerc[s][0][0] == 1 and option_exerc[s][2][1] == 2:
                    option_exerc_s[2][1] = 2
                elif option_exerc[s][0][0] == 1 and option_exerc[s][2][1] == 3:
                    option_exerc_s[s][2][1] = 3
                elif option_exerc[s][0][0] == 2 and option_exerc[s][1][1] == 1:
                    option_exerc_s[1][1] = 1
            else:
                print("Skipped this one as index 1 is out of bounds.")

            # Sum up to get one single "path" per scenario and add a column indicating scenario
            option_exerc_single[s] = option_exerc_s.sum(axis=0)
        return option_exerc, option_exerc_single

    # 1st dimension: scenario
    # 2nd dimension: time step
    option_exerc, option_exerc_single = collapse(option_exerc)

    if i == 0:
        # Create a list of arrays
        option_exerc_pathway_single = []
        option_exerc_pathway = []
        for n in range(N):
            option_exerc_pathway_single.append(np.zeros([len(pathway_dicts_nonzero[n]), n + 1], dtype=int))

            option_exerc_pathway.append(option_exerc_blender(option_exerc, pathway_dicts_nonzero, n))
            option_exerc_pathway[n], option_exerc_pathway_single[n] = collapse(option_exerc_pathway[n])

        return option_exerc, option_exerc_single, option_exerc_pathway, option_exerc_pathway_single
    else:
        return option_exerc, option_exerc_single

    # endregion


def option_exerc_blender(option_exerc, pathway_dicts_nonzero, n):
    """
    This function creates an array of exercised options for each pathway. It takes the option_exerc array that gives so
    far only gives the exercised options per scenario and time step and creates an array that gives the exercised
    options per pathway. It does so by reshuffling the option_exerc columns based on the pathway names. The pathway
    "811", e.g., will include the exercised options for scenario 8 in the first time step and for scenario 1 in the
    second and third time step.
    """
    option_exerc_pathway = np.zeros([len(pathway_dicts_nonzero[n]), 3, n+1], dtype=int)

    # Loop through the pathways
    for k, key in enumerate(pathway_dicts_nonzero[n]):
        # Loop through the time steps
        for i in range(n+1):
            # read the nth digit of the pathway name
            s = int(key[i])
            # Loop through the lines
            for line in range(3):
                option_exerc_pathway[k, line, i] = option_exerc[s-1, line, i]

    return option_exerc_pathway

def until_end(i, rev_ind, SUM, vector, flag):
    """
    This function calculates the sum of all possible future values
    i: current time step for which NPV are calculated
    rev_ind: helper variable to indicate
    SUM: array to store the sum of all possible future values
    vector: array containing the  5-/30-year chunks to be summed up
    flag: either "ETS" or "ELEC" to determine which probabilities to use
    """

    s_options = [0, 2] if flag == "ETS" else [0, 1]
    for s in s_options:
        index = (s, s + 1, s + 4, s + 5) if flag == "ETS" else (s + 0, s + 2, s + 4, s + 6)
        k = 3 if flag != "ETS" else 2
        h = 1
        # This loop calculates the cumulated probability of staying on the reference path until the end
        for hi in range(1, rev_ind + 1):
            h = h * (1-pre.p[f'q{k}_{i+hi}'])

        # 1st term: certain for first period,
        # 2nd term: prob that from next point on stays on alternative path multiplied with the sum of remaining periods,
        # 3rd term: prob to stay on reference path until the end multiplied with the sum of remaining periods
        # vector(0,...) gives the alternative values
        # vector(1,...) gives the reference values
        SUM[index, i] = (vector[s, i, i] + [1, pre.p[f'q{k}_{i+1}']][math.ceil(s/2)] * vector[0, i, i+1:].sum() +
                                               [0, h][math.ceil(s/2)]       * vector[s_options[1], i, i+1:].sum())

        # This loop sums the values for all conceivable future jumps
        for j in range(1, pre.p['numberOfSteps']-1):
            hh = 1
            if rev_ind > j:
                # This loop calculates the cumulated probability of staying on the reference path until j
                for hhi in range(1, j + 1):
                    hh = hh * (1-pre.p[f'q{k}_{i+hhi}'])
                # We take the sum of all vector(1,...) values from i+1 to i+j+1
                # (Note: .sum() works non-inclusive! accordingly we go from i+1 to i+j+1)
                # We take the sum of all vector(0,...) values from i+j+1 to the end
                SUM[index, i] += ([0, hh][math.ceil(s/2)] * [1, pre.p[f'q{k}_{i+j+1}']][math.ceil(s/2)] *
                                      (vector[s_options[1], i, i + 1:i + j + 1].sum() + vector[0, i, i + j + 1:].sum()))
    return SUM


def enable_options(pp, all_options, step):
    """
    This function checks the master data sheet for enabled options and
    returns a list of possible options which are then used to determine which 
    option is exercised.
    """

    final_remove = []
    options_to_remove = []

    # Check values from global input parameters sheet

    if pp['AVAIL_CCS'] == 0:
        remove_ccs = [op for op in all_options if op[2] != "0"]
        final_remove.append(remove_ccs)
    
    if pp['AVAIL_BIO'] == 0:
        remove_fs_bio = [op for op in all_options if op[3] != "0"]
        final_remove.append(remove_fs_bio)

    if pp['AVAIL_H2'] == 0:
        remove_fs_h2 = [op for op in all_options if op[4] != "0"]
        final_remove.append(remove_fs_h2)

    if pp['AVAIL_ELEC'] == 0:
        remove_elec = [op for op in all_options if op[5] != "0"]
        final_remove.append(remove_elec)

    # Creates a composite list of options that are NOT available.
    for list in final_remove:
        for item in list:
            options_to_remove.append(item)

    # Create a list of available options by excluding options that are turned off
    available_options = [op for op in all_options if op not in options_to_remove]

    # Separates into 3 options as required by the option selection
    option_1 = [all_options[op][:, step] for op in available_options if "x" not in op]
    option_2 = [all_options[op][:, step] for op in available_options if (op[3] == "x" or op[4] == "x")]
    option_3 = [all_options[op][:, step] for op in available_options if op[2] == "x"]

    # if any of the option arrays has length zero, use a placeholder array to avoid errors
    for option_array in [option_1, option_2, option_3]:
        if len(option_array) == 0:
            # set option_array to an array of length 1 with value -999 (sed as a placeholder to avoid empty arrays)
            option_array.append(-999)
            
    return option_1, option_2, option_3

# endregion
