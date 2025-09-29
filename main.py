# FILE: main.py
# PROJECT: DECARBIN
# AUTHOR: PAUL TAUTORAT
# MODULE: MODULE TO RUN

# region 1. Import packages and scripts

from datetime import datetime
import numpy as np
import pandas as pd
import functions as fun  # module containing actual ROV model recursively calculating option values
import precalculations as pre  # module to import and calculate values used in ROV_functions module
import os
import time
import shutil
import pyperclip

counter = 0  # Used to make sure file and header are only created once
counter2 = 0  # Used to make sure file and header are only created once
# endregion

# region 2. Define options for user inputs
"""
Define specifications of model runs. Model will later loop over industry, uncertainty, type of plant, sensitivity
"""

industry_types = list(pre.industries.values())
uncertainty_types = list(pre.uncertainties.values())
specificity_types = list(pre.specific_options.values())
sensitivity_types = list(pre.sensitivity_options.values())
# Messy solution to remove "None" type of sensitivity
sensitivity_types = sensitivity_types[1:]
sensitivity_levels = pre.sensitivity_levels

if pre.run_type == "selected":
    # If a "selected" run is conducted, only specific sensitivities are modeled
    sensitivity_type = pre.sensitivity_type

# endregion

# region 3. Run model
folder_name_part0 = "output_files/all_runs/"  # Prefix for all folder names
folder_name_part1 = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}"  # Time stamp for folder names


def run_model(df_pp, df_data, sensitivity_level):
    """
    Run the model for the given parameters and save the results to csv files.
    :param df_pp: # Contains plant parameters
    :param df_data: # Contains data for the years for which simulation is being run
    :param sensitivity_level: Sensitivity level for the chosen sensitivity type
    """
    # region 3.1.0 Define variables
    # Dictionary of dfs for each option in payback_check_dict
    payback_check_dict_dfs = {}
    payback_matrix_dfs = {}
    option_exerc_df = pd.DataFrame()
    option_exerc_pathway_df = []
    df_cost_master = pd.DataFrame()
    df_fs_master = pd.DataFrame()

    """
    The different output file are generated only for specific calculations
    # probabilities.xlsx: Gives the matrix of transition probabilities and the matrix of resulting state probabilities
    # option_values.csv: Gives values for all options per run
    # investment_decision.csv: Gives all investment decision per run
    """
    global counter  # Used to make sure file and header are only created once
    global counter2  # Used to make sure file and header are only created once

    # Create dict for fuelmixes ("prices", "emisFac_net", "emisFac_gr", "efficiency"), before loop as only needed once
    # fuelmix_dict = pre.get_energy_mixes(df_data)
    # endregion

    # region 3.1.1 Define path names
    # Include activated policies in the folder name
    policy_types = ["CCfD", "PriceFloor", "SubsidyHP", "SubsidyCCS", "SubsidyFS"]
    output_name = ""
    policies_activated = [policy for policy in policy_types if pre.p[policy] == 1]
    if len(policies_activated) == 0:
        output_name = "no_policies"
    else:
        for policy in policies_activated:
            output_name += f"_{policy}"

    # Makes sure that the folder name is unique
    time.sleep(1)

    # Include industry, model type, sensitivity type and sensitivity level in the folder name
    folder_name_part2 = f"_{pre.industry}{output_name}_{model_name}_{pre.sensitivity_type}_{sensitivity_level}"
    # Merge all parts of the folder name
    folder_name = f"{folder_name_part0}{folder_name_part1}{folder_name_part2}"
    # Copy folder name to clipboard to use in plots.py
    pyperclip.copy(f"{folder_name_part1}{folder_name_part2}")

    # Create folder if it doesn't exist
    if not os.path.exists(folder_name):
        os.mkdir(folder_name)
    # endregion

    # region 3.1.2 Define output file names
    # Investment decisions for all three "lines": All open, CCS open, FS open
    output_investment_decisions = f"{folder_name}/investment_decision.csv"
    # Values for all decisions; not limited to only the "options" part of the NPV
    output_option_values = f"{folder_name}/option_values.csv"
    output_costs = f"{folder_name}/costs.csv"
    # Yearly prices for all fuelmixes
    output_prices = f"{folder_name}/prices.csv"
    # Transition probabilities and state probabilities
    output_probability = f"{folder_name}/probabilities.csv"
    # endregion

    # Loop over each plant
    for plant in range(0, pre.numberOfPlants):


        # region 3.2 Create inputs for fun.model

        # Creates dictionary with plant-specific parameters
        pp = df_pp.iloc[:, plant].to_dict()

        # Create dict for fuelmixes ("prices", "emisFac_net", "emisFac_gr", "efficiency"),
        # before loop as only needed once
        fuelmix_dict = pre.get_energy_mixes(df_data, pp)

        # region 3.2.1 Create fuelmix dictionary
        # Create dictionary for fs costs ("tot, "inst", delta_fuel") for both third uncertainty being ref and alt
        c_fs_dict_bio = {}
        c_fs_dict_bio_en = {}

        c_fs_dict_bio["elr"], c_fs_dict_bio_en["elr"] = pre.get_fs_cost(pp, fuelmix_dict, "bio", uncertainty, "ref")
        c_fs_dict_bio["ela"], c_fs_dict_bio_en["ela"] = pre.get_fs_cost(pp, fuelmix_dict, "bio", uncertainty, "alt")

        c_fs_dict_h2 = {}
        c_fs_dict_h2_en = {}

        c_fs_dict_h2["elr"], c_fs_dict_h2_en["elr"] = pre.get_fs_cost(pp, fuelmix_dict, "h2", uncertainty, "ref")
        c_fs_dict_h2["ela"], c_fs_dict_h2_en["ela"] = pre.get_fs_cost(pp, fuelmix_dict, "h2", uncertainty, "alt")

        # endregion

        # region 3.2.2 Create CCS dictionary
        # Create dictionary of CCS costs for both reference and alternative scenarios (for CAPEX and third uncertainty)
        # Example: "crelr" = CCS ref, third ref
        # Transport and storage (trst) costs are returned separately as they need to be handled differently
        c_ccs_dict = {}
        c_ccs_dict_trst = {}
        c_ccs_dict_en = {}
        c_ccs_dict["crelr"], c_ccs_dict_trst["crelr"], c_ccs_dict_en["elr"], st_ref, st_alt = (
            pre.get_ccs_cost(pp, "ref", "ref", fuelmix_dict, uncertainty))
        c_ccs_dict["caelr"], c_ccs_dict_trst["crelr"], c_ccs_dict_en["elr"], st_ref, st_alt = (
            pre.get_ccs_cost(pp, "alt", "ref", fuelmix_dict, uncertainty))
        c_ccs_dict["crela"], c_ccs_dict_trst["crela"], c_ccs_dict_en["ela"], st_ref, st_alt = (
            pre.get_ccs_cost(pp, "ref", "alt", fuelmix_dict, uncertainty))
        c_ccs_dict["caela"], c_ccs_dict_trst["crela"], c_ccs_dict_en["ela"], st_ref, st_alt = (
            pre.get_ccs_cost(pp, "alt", "alt", fuelmix_dict, uncertainty))
        # endregion

        # region 3.2.3 Create electrification dictionary
        # Create dictionary for elec costs for both reference and alternative electricity scenarios
        c_elec_dict = {}
        c_elec_dict_en = {}
        c_elec_dict["elr"], c_elec_dict_en["elr"] = pre.get_elec_cost(pp, "ref", fuelmix_dict, uncertainty)
        c_elec_dict["ela"], c_elec_dict_en["ela"] = pre.get_elec_cost(pp, "alt", fuelmix_dict, uncertainty)
        # endregion

        # region 3.2.4 Create emissions dictionary
        # Create dictionary for emission costs for both reference and alternative ETS scenarios
        c_emis_cumulated_dict = {}
        c_emis_cumulated_dict["ref"] = pre.get_emissions_cost(pp, "ref", fuelmix_dict, "uncertain")
        c_emis_cumulated_dict["alt"] = pre.get_emissions_cost(pp, "alt", fuelmix_dict, "uncertain")
        # endregion


        # Import yearly cost dict from precalculations, where it is populated with I, EN, OM, ST and emissions values
        # whenever they are calculated in get_fs_cost, get_ccs_cost, get_elec_cost and get_emissions_cost
        input_yearly_cost_dict = pre.yearly_cost_dict

        # Assemble payback values and add emissions costs to yearly cost dict
        payback_check_dict, payback_matrix_dict, final_yearly_cost_dict = (
            pre.assemble_payback_values(input_yearly_cost_dict, pp))
        excess_energy_consumption_CCS = pre.excess_energy_consumption_CCS

        # endregion

        # region 3.3 Run fun.model
        # Take the generated yearly components (c_css, c_emis, c_fs, c_elec) and run the model for the given plant
        # (i.e., the plant information given in pp). Run the model with the chosen configuration (rov_flag,
        # sensitivity_level, uncertainty). The model will return the cost of each component per timestep, the exercised
        # options and the option values for each timestep.
        # option_exerc: exercised options for each timestep and option space (All open, CCS open, FS open)
        # option_exerc_single: exercised options for each timestep but aggregated over all option spaces
        # P: NPV of each option for each timestep taking into account the option values of future decisions
        # CCS: cost of CCS for each timestep
        # EM_dict: benefits of emissions for each timestep
        # ELEC: cost of electricity for each timestep
        # FS_BIO: cost of biofuel for each timestep
        # FS_H2: cost of hydrogen for each timestep
        [option_exerc, option_exerc_single, option_exerc_pathway, option_exerc_pathway_single,
         pathway_dicts_nonzero, P, dict_option_benefit, CCS, EM_dict, ELEC, FS_BIO, FS_H2] = (
            fun.model(pp,
                      c_ccs_dict,
                      c_ccs_dict_trst,
                      c_ccs_dict_en,
                      c_emis_cumulated_dict,
                      c_fs_dict_bio,
                      c_fs_dict_bio_en,
                      c_fs_dict_h2,
                      c_fs_dict_h2_en,
                      c_elec_dict,
                      c_elec_dict_en,
                      rov_flag,
                      sensitivity_level,
                      payback_check_dict,
                      uncertainty,
                      model_name))

        # endregion

        # region 3.4 Create dataframes based on output from fun.model and save them to csv
        def process_dataframe(data, key, list_of_scenarios, plant_index):
            """
            Function to set scenario as index and add plant and key as columns to the dataframe
            :param data: Data to be processed
            :param key: Key to be added as column
            :param list_of_scenarios: List of scenarios to be used as index
            :param plant_index: Plant number
            """
            df = pd.DataFrame(data)
            # Use the list of scenarios to replace the index
            df = df.set_index([list_of_scenarios])
            df['plant'] = df_pp.T.index[plant_index]
            df['key'] = key
            return df

        def add_columns(df, i):
            df_T = df.T
            df_T['plant'] = df_pp.T.index[plant]
            df_T['capacity'] = pp['capacity']
            df_T['temp'] = pp['temp']
            df_T['industry'] = pre.industry
            df_T['policies'] = ''.join(policies_activated)
            df_T['run type'] = pre.plant_type
            df_T['rov'] = model_name
            df_T['type'] = 'No sensitivity' if pre.sensitivity_type == 'None' else pre.sensitivity_type
            df_T['scenario'] = list_of_scenarios[i]
            return df_T

        # region 3.4.1 Create cost master dataframe (to be later written to costs_master.csv)
        df_cost_master = pd.DataFrame()
        list_of_scenarios = ["AAA", "AAR", "ARA", "ARR", "RAA", "RAR", "RRA", "RRR"]
        list_of_paths = ["All open", "CCS open", "FS open"]
        list_of_options = ["P_0000", "P_1000", "P_0100", "P_0010", "P_0001", "P_1100", "P_1010", "P_0x00", "P_00x0",
                           "P_x000", "P_1x00", "P_10x0", "P_x100", "P_x010"]

        # Process EM data
        for key, data in EM_dict.items():
            df_em = process_dataframe(data, f"em_{key}", list_of_scenarios, plant)
            df_cost_master = pd.concat([df_cost_master, df_em], axis=0)

        # Process CCS, ELEC, FS data
        dataframes = [
            (CCS, "ccs_cost"),
            (ELEC, "elec_cost"),
            (FS_BIO, "fs_bio_cost"),
            (FS_H2, "fs_h2_cost")
        ]

        for data, key in dataframes:
            df = process_dataframe(data, key, list_of_scenarios, plant)
            df_cost_master = pd.concat([df_cost_master, df], axis=0)

        # Process option benefit frame
        for key, data in dict_option_benefit.items():
            df = process_dataframe(data, key, list_of_scenarios, plant)
            df_cost_master = pd.concat([df_cost_master, df], axis=0)
        # endregion

        # region 3.4.2 Create exercised options dataframe (to be later written to option_exerc.csv)
        df_option_exerc_single = pd.DataFrame(option_exerc_single).set_index([list_of_scenarios])
        df_option_exerc_single['plant'] = df_pp.T.index[plant]
        df_option_exerc_single['capacity'] = float(df_pp.T['capacity'].iloc[plant])
        df_option_exerc_single['temp'] = df_pp.T['temp'].iloc[plant]
        # Stack horizontally to add data for one plant per iteration
        option_exerc_df = pd.concat([option_exerc_df, df_option_exerc_single], axis=0)

        # Repeat the same for the pathway version
        df_option_exerc_pathway_single = []
        for i in range(len(option_exerc_pathway_single)):
            df_option_exerc_pathway_single.append(pd.DataFrame(option_exerc_pathway_single[i]))
            df_option_exerc_pathway_single[i].set_index([list(pathway_dicts_nonzero[i].keys())], inplace=True)

            df_option_exerc_pathway_single[i]['plant'] = df_pp.T.index[plant]
            df_option_exerc_pathway_single[i]['ETS ID'] = df_pp.T['euets_id'].iloc[plant]
            df_option_exerc_pathway_single[i]['financing costs'] = df_pp.T['r'].iloc[plant]
            df_option_exerc_pathway_single[i]['capacity'] = float(df_pp.T['capacity'].iloc[plant])
            df_option_exerc_pathway_single[i]['temp'] = df_pp.T['temp'].iloc[plant]
            df_option_exerc_pathway_single[i]['probabilities'] = list(pathway_dicts_nonzero[i].values())
            # Add i as column to keep track of the time step
            df_option_exerc_pathway_single[i]['time step'] = i

            # Initialize option_exerc_pathway_df with empty lists if necessary
            if len(option_exerc_pathway_df) <= i:
                option_exerc_pathway_df.append(pd.DataFrame())

            # Per entry of option_exerc_pathway_df stack the results horizontally to add data for one plant per
            # iteration
            option_exerc_pathway_df[i] = pd.concat([option_exerc_pathway_df[i], df_option_exerc_pathway_single[i]],
                                                   axis=0)


        # endregion

        # region 3.4.3. Create payback check matrix (to be later written to payback_check.xlsx)
        # As payback of waiting (i.e., P_0000, P_0x00, P_00x0, P_x000) is always met, we ignore these options
        options_to_ignore = {"P_0000", "P_0x00", "P_00x0", "P_x000"}
        # payback_check contains just 0 and 1 depending on whether the payback condition is met
        # payback_matrix contains the actual payback times

        # For each key in payback check dict, create a dataframe
        for key in payback_check_dict.keys():
            if key in options_to_ignore:
                continue

            df = pd.DataFrame(payback_check_dict[key])
            df['plant'] = df_pp.T.index[plant]
            # Check if the key exists in the dictionary of dfs
            if key in payback_check_dict_dfs.keys():
                # Concatenate the new df to the existing df
                payback_check_dict_dfs[key] = pd.concat([payback_check_dict_dfs[key], df])
            else:
                # Create new df
                payback_check_dict_dfs[key] = df
        # endregion

        # region 3.4.4 Create payback matrix (to be later written to payback_matrix.xlsx)
        for key in payback_matrix_dict.keys():
            if key in options_to_ignore:
                continue

            df = pd.DataFrame(payback_matrix_dict[key])
            df['plant'] = df_pp.T.index[plant]
            df['payback'] = pp['payback']
            # Check if the key exists in the dictionary of dfs
            if key in payback_matrix_dfs.keys():
                # Concatenate the new df to the existing df
                payback_matrix_dfs[key] = pd.concat([payback_matrix_dfs[key], df])
            else:
                # Create new df
                payback_matrix_dfs[key] = df
        # endregion

        # region 3.4.5 Write yearly costs to yearly_costs.csv
        # First filter out all values with "I" since these are per time step and not yearly.
        yearly_cost_dict = {key: value for key, value in final_yearly_cost_dict.items() if "I" not in key}

        # Then create dataframe
        df = pd.DataFrame.from_dict(yearly_cost_dict)

        df['run'] = folder_name_part1
        df['plant'] = df_pp.T.index[plant]
        df['capacity'] = pp['capacity']
        df['temp'] = pp['temp']
        # Linear time steps (in terms of years) taken from p['Ts'] to p['T_calc_end']
        df['year'] = np.arange(pre.p['Ts'], pre.p['T_calc_end']+1)

        # Set year as index
        df = df.set_index('year')

        output_yearly_costs = f"{folder_name}/yearly_costs.csv"
        df.to_csv(output_yearly_costs, mode='a')
        # endregion

        # region 3.4.6 Write excess energy consumption to excess_energy_consumption_CCS.csv
        # Create a dataframe for excess energy consumption
        df = pd.DataFrame.from_dict(excess_energy_consumption_CCS, orient='index')
        df['plant'] = df_pp.T.index[plant]
        df.rename(columns={0: "excess_energy_consumption_CCS"}, inplace=True)

        # If excess energy consumption csv does not exist
        if not os.path.exists(f"{folder_name}/excess_energy_consumption_CCS.csv"):
            df.to_csv(f"{folder_name}/excess_energy_consumption_CCS.csv")
        else:
            df.to_csv(f"{folder_name}/excess_energy_consumption_CCS.csv", mode='a', header=False)
        # endregion

        # region 3.4.7 Write investment decisions to output_investment_decisions.csv
        for i in range(pre.p['sc']):
            for j in range(3):  # number of different paths
                df = pd.DataFrame(option_exerc[i, j])
                df_T = add_columns(df, i)
                df_T['run'] = folder_name_part1
                df_T['path'] = list_of_paths[j]

                if counter == 0:
                    df_T.to_csv(output_investment_decisions, index=False)
                    counter += 1
                else:
                    df_T.to_csv(output_investment_decisions, mode='a', header=False, index=False)
        # endregion

        # region 3.4.8 Write option values to output_option_values.csv
        for i in range(len(P)):  # number of different options (P_100, etc.)
            for j in range(pre.p['sc']):
                df = pd.DataFrame(P[i, j])
                df_T = add_columns(df, j)
                df_T['option'] = list_of_options[i]

                if counter2 == 0:
                    df_T.to_csv(output_option_values, index=False)
                    counter2 += 1
                else:
                    df_T.to_csv(output_option_values, mode='a', header=False, index=False)
        # endregion

        # region 3.4.9 Write costs to output_costs.csv
        # FS bio
        df = pd.DataFrame.from_dict(c_fs_dict_bio, orient='index')
        df.to_csv(output_costs, mode='a', header=False, index=False)

        # FS h2
        df = pd.DataFrame.from_dict(c_fs_dict_h2, orient='index')
        df.to_csv(output_costs, mode='a', header=False, index=False)

        # CCS
        for key in c_ccs_dict.keys():
            df = pd.DataFrame.from_dict(c_ccs_dict[key], orient='index')
            df.to_csv(output_costs, mode='a', header=False, index=False)

        # ELEC
        for key in c_elec_dict.keys():
            df = pd.DataFrame.from_dict(c_elec_dict[key], orient='index')
            df.to_csv(output_costs, mode='a', header=False, index=False)

        # EM
        def write_to_csv(c_emis_cumulated_dict, keys, output_costs, mode='a'):
            for key in keys:
                for key2 in c_emis_cumulated_dict.keys():
                    df = pd.DataFrame(c_emis_cumulated_dict[key2][key][0, :]).transpose()
                    df.to_csv(output_costs, mode=mode, header=False, index=False)

        keys = ["ccs", "fs_bio", "fs_h2", "elec"]
        write_to_csv(c_emis_cumulated_dict, keys, output_costs)
        # endregion
        # endregion

        # region 3.5 Create prices data file and probabilities matrix, that are the same for all plants.

        # Only do this for the first plant (plant = 0)
        if plant == 0:

            # region 3.5.1 Write data to prices.csv and probabilities.csv
            if os.path.exists(output_prices):
                os.remove(output_prices)
            pre.get_prices(fuelmix_dict).to_csv(output_prices)

            if os.path.exists(output_probability):
                os.remove(output_probability)

            # Create matrices and pathways
            probability_matrix, state_probs_matrix, pathway_dicts, pathway_dicts_nonzero =\
                pre.probability_mix(sensitivity_level)

            # This part adapts for the multistep probability matrix and creates a probabilities .xlsx instead
            for index, prob_matrix in enumerate(probability_matrix):
                df = pd.DataFrame(prob_matrix)
                if index == 0:
                    with pd.ExcelWriter(f"{folder_name}/probabilities.xlsx", engine="openpyxl") as writer:
                        df.T.to_excel(writer, sheet_name=f"time_{index+1}")
                else:
                    with pd.ExcelWriter(f"{folder_name}/probabilities.xlsx", engine="openpyxl", mode="a") as writer:
                        df.T.to_excel(writer, sheet_name=f"time_{index+1}")

                df.T.to_csv(output_probability, mode='a', header=False, index=False)
            df = pd.DataFrame(state_probs_matrix)
            with pd.ExcelWriter(f"{folder_name}/probabilities.xlsx", engine="openpyxl", mode="a") as writer:
                df.T.to_excel(writer, sheet_name="results")
            df.T.to_csv(output_probability, mode='a', header=False, index=False)
            # endregion

            # region 3.5.2 Write data to p.csv, pp.csv, data.csv, st_ref.csv, st_alt.csv and update last_run.txt
            pd.DataFrame.from_dict(pre.p, orient='index').to_csv(f"{folder_name}/p.csv")
            pd.DataFrame.from_dict(pre.pp, orient='index').to_csv(f"{folder_name}/pp_pre_sensitivity.csv")
            pre.df_data.to_csv(f"{folder_name}/data_pre_sensitivity.csv")
            if sensitivity_type != "None":
                pd.DataFrame.from_dict(pp, orient='index').to_csv(f"{folder_name}/pp_post_sensitivity.csv")
                df_data.to_csv(f"{folder_name}/data_post_sensitivity.csv")
            pd.DataFrame(st_ref).to_csv(f"{folder_name}/st_ref.csv", header=False)
            pd.DataFrame(st_alt).to_csv(f"{folder_name}/st_alt.csv", header=False)

            # update last_run.txt with the folder name
            with open(f"{folder_name_part0}/last_run.txt", "w") as text_file:
                text_file.write(folder_name_part1)
            # endregion

            # region 3.6 Aggregate plots and data


    # region 3.6.3 Write aggregated fuel demand to aggregated_deployment_fuels.csv
    # Only do this once the last plant has been processed to aggregate the fuel demand of all plants
    if plant == pre.numberOfPlants-1:
        # region 3.6.1 Write payback check to payback_check.xlsx (df was previously populated)
        # Save the dfs in the payback_check_dict_dfs such that each key corresponds to a sheet in Excel
        for key, df in payback_check_dict_dfs.items():
            # If Excel does not exist, create it
            if not os.path.exists(f"{folder_name}/payback_check.xlsx"):
                df.to_excel(f"{folder_name}/payback_check.xlsx", sheet_name=f"{key}")
            # If excel exists, append to it
            else:
                with pd.ExcelWriter(f"{folder_name}/payback_check.xlsx", engine="openpyxl", mode="a") as writer:
                    df.to_excel(writer, sheet_name=f"{key}")
        # endregion

        # region 3.6.2 Write payback matrix to payback_matrix.xlsx (df was previously populated)
        # Save the dfs in the payback_matrix_dfs such that each key corresponds to a sheet in Excel
        for key, df in payback_matrix_dfs.items():
            if not os.path.exists(f"{folder_name}/payback_matrix.xlsx"):
                df.to_excel(f"{folder_name}/payback_matrix.xlsx", sheet_name=f"{key}")
            else:
                with pd.ExcelWriter(f"{folder_name}/payback_matrix.xlsx", engine="openpyxl", mode="a") as writer:
                    df.to_excel(writer, sheet_name=f"{key}")
        # endregion


        aggregated_fuels_df = pre.aggregated_deployment_fuel(option_exerc_df.loc["RRR"], pre.p,
                                                             excess_energy_consumption_CCS,
                                                             pre.calcs, plant)

    # If aggregated fuels csv doesn't exist
    if not os.path.exists(f"{folder_name}/aggregated_deployment_fuels.csv"):
        aggregated_fuels_df.to_csv(f"{folder_name}/aggregated_deployment_fuels.csv", sep=",", mode="w", header=True,
                                   index=True, decimal=".")
    else:
        aggregated_fuels_df.to_csv(f"{folder_name}/aggregated_deployment_fuels.csv", sep=",", mode="a", header=False,
                                   index=True, decimal=".")
    # endregion

    # region 3.6.4. Write data to option_exerc.csv, costs_master.csv, fs_master.csv (df were previously populated)
    option_exerc_df.to_csv(f"{folder_name}/option_exerc.csv", index=True)
    # Save each of the list elements to a separate sheet in the Excel file

    output_file = f"{folder_name}/option_exerc_pathway.xlsx"
    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        for index, df in enumerate(option_exerc_pathway_df):
            df.to_excel(writer, sheet_name=f"time_{index + 1}")

    cumulative_results = pre.weighted_results(option_exerc_pathway_df[5])
    # Save the results to xlsx and csv
    output_file = f"{folder_name}/cumulative_results.xlsx"
    cumulative_results.to_excel(output_file, index=False)
    cumulative_results.to_csv(f"{folder_name}/cumulative_results.csv", index=False)

    df_cost_master.to_csv(f"{folder_name}/costs_master.csv")
    df_fs_master.to_csv(f"{folder_name}/fs_master.csv")
    # endregion
    # endregion

    # region 3.7 Copy output files to last_run folder
    from_directory = folder_name
    to_directory = f"output_files/last_run/{pre.industry}/{model_name}/{policies_activated}/{uncertainty}"
    shutil.copytree(from_directory, to_directory, dirs_exist_ok=True)
    # endregion

    return
# endregion

# region 4.1 Trigger run_model with a "full" configuration


"""
Loop through the different run specifications and run the model for each of them.
1st level: model_types: Non-ROV, ROV
2nd level: industry_types: 0 = Cement, 1 = Steel, 2 = Refinery, 3 = Pulp and Paper
3rd level: specificity_types: specific/general/sensitivity/sensitivity(wacc)
4th level: uncertainty_types: 0 = electricity, 1 = pipeline
"""

if pre.run_type == "full":
    # region 4.1.1 Prepare data for mode run
    # Fetches data from ROV_precalculations
    df_data = pre.df_data
    df_pp_new = pre.df_pp
    # Transposed to filter
    df_pp_new = df_pp_new.T
    # endregion
    for sensitivity_level in sensitivity_levels:
    # region 4.1.2 Loop over all sensitivity levels
    # endregion
        for model_name in pre.model_types:
            # region 4.1.3 Loop over both model types (ROV and non-ROV)
            # Either run only ROV model or ROV, a non-ROV, and a myopic model; both model_name and rov_flag are used
            # outside the loop
            if model_name == "ROV":
                rov_flag = 1
            elif model_name == "Non-ROV":
                rov_flag = 1
            elif model_name == "Myopic I":
                rov_flag = 0
                # Set all transition probabilities in p to zero
                for i in [1, 2, 3]:
                    for j in [1, 2, 3, 4, 5]:
                        pre.p[f"q{i}_{j}"] = 0
            elif model_name == "Myopic II":
                rov_flag = 0
            else:
                # Raise error
                raise ValueError("Model name not recognized")
            # endregion
            for industry in industry_types:
                # region 4.1.4 Loop over all industries
                # Industry types defined at the top level of main.
                # Defined specifically for fuelmix_indices function
                pre.industry = industry
                # Choose industry specific plant parameters sheet
                df_pp_industry = df_pp_new.loc[df_pp_new["industry"] == industry]
                # endregion
                for spec in specificity_types:
                    # region 4.1.5 Loop over all specificity types
                    # Default to None, update when sensitivity is run.
                    policy_sensitivity = "None"
                    # Tries to load data for all specificity/sensitivity types for a given industry. If not available,
                    # exception is raised which moves code to next iteration of specificity/sensitivity
                    # endregion
                    try:
                        # Determine type of sensitivity/specificity
                        df_data_final = df_data["data"]
                        df_pp_selected = df_pp_industry.loc[df_pp_industry['type'] == spec.lower()]
                        # Find which policy is active
                        policy_active = {"ccfd": pre.ccfd, "pricefloor": pre.pricefloor}
                        for policy_sensitivity in ["CCfD", "Pricefloor"]:
                            # region 4.1.6 Loop over all policy sensitivity types
                            # endregion
                            # Check if policy is active
                            if policy_active[policy_sensitivity]:

                            # region 4.1.6.1 Changes prices fed into model based on sensitivity level
                                # Apply policy sensitivity to data sheet and update for each price level
                                df_data_final_copy = df_data_final.copy()
                                df_pp_selected_copy = df_pp_selected.copy()
                                df_data_final, df_pp_new = pre.apply_sensitivity(df_data_final_copy,
                                                                                 df_pp_selected_copy,
                                                                                 sensitivity_type,
                                                                                 sensitivity_level)
                                # Set as index (required by main)
                                df_data_final = df_data_final.set_index('Year').loc[pre.p['Ts']:pre.p['T_calc_end']]
                                # Update df_data in pre to the new one
                                pre.df_data = df_data_final
                                # Return pp to the right format
                                df_pp_new = df_pp_new.T
                                # Updates number of plants per run as this is used to iterate over plants
                                numberOfPlants = df_pp_new.shape[1]
                                pre.numberOfPlants = numberOfPlants
                                # endregion
                                for unc in uncertainty_types:
                                # region 4.1.6.2 Loop over both uncertainty types (elec and pipeline)
                                # Run model for uncertainty types
                                    uncertainty = unc
                                    run_model(df_pp_new, df_data_final, sensitivity_level)
                                    # endregion
                            # If the policy is not active, no need to run sensitivity for it.
                            else:
                                continue
                            # endregion
                        # End of Policy Sensitivity Part
                        else:
                            df_data_final = df_data[spec.lower()]
                            df_pp_selected = df_pp_industry.loc[df_pp_industry['type'] == "sensitivity"]
                    except Exception:
                        continue
                    # region 4.1.7 Prepare data for model run
                    # Select the data for the years for which simulation is being run
                    df_data_final = df_data_final.set_index('Year').loc[pre.p['Ts']:pre.p['T_calc_end']]
                    # Update df_data in pre to the new one
                    pre.df_data = df_data_final
                    # Return pp to the right format
                    df_pp_selected = df_pp_selected.T
                    # Updates number of plants for each run as this is used to iterate over plants
                    numberOfPlants = df_pp_selected.shape[1]
                    pre.numberOfPlants = numberOfPlants
                    # endregion
                    for unc in uncertainty_types:
                        # region 4.1.8 Loop over both uncertainty types (elec and pipeline)
                        # set uncertainty type (elec/pipeline)
                        uncertainty = unc
                        run_model(df_pp_selected, df_data_final, sensitivity_level)
                        # endregion
# endregion

# region 4.2 Trigger run_model with a "selected" configuration
elif pre.run_type == "selected":
    # region 4.2.1 Prepare data for model run
    # All filtering (based on user input) already done in input and pre. Only uncertainty to be updated for main to use.
    df_pp_new = pre.df_pp
    df_data_final = pre.df_data
    uncertainty = pre.uncertainty_type
    # endregion
    for sensitivity_level in sensitivity_levels:
        # region 4.2.2 Loop over all sensitivity levels
        # Loop through the different sensitivity levels and call run_model for each of them
        # endregion
        for model_name in pre.model_types:
            # region 4.2.3 Loop over both model types (ROV and non-ROV)
            # Either run only ROV model or ROV, a non-ROV, and a myopic model;
            # both model_name and rov_flag are used outside the loop
            if model_name == "ROV":
                rov_flag = 1
            elif model_name == "Non-ROV":
                rov_flag = 1
            elif model_name == "Myopic I":
                rov_flag = 0
                # Set all transition probabilities in p to zero
                for i in [1, 2, 3]:
                    for j in [1, 2, 3, 4, 5]:
                        pre.p[f"q{i}_{j}"] = 0
            elif model_name == "Myopic II":
                rov_flag = 0
            else:
                # Raise error
                raise ValueError("Model name not recognized")
            # Take df_data_final and df_pp_new and apply sensitivity based on sensitivity type and level
            df_data_final_copy = df_data_final.copy()
            df_pp_copy = df_pp_new.copy()
            df_data_final_post_sensitivity, df_pp_new_post_sensitivity = pre.apply_sensitivity(df_data_final_copy,
                                                                                               df_pp_copy,
                                                                                               sensitivity_type,
                                                                                               sensitivity_level)
            df_data_final_post_sensitivity = df_data_final_post_sensitivity.set_index('Year').loc[pre.p['Ts']:pre.p['T_calc_end']]
            counter, counter2 = 0, 0  # set counters to 0
            run_model(df_pp_new_post_sensitivity, df_data_final_post_sensitivity, sensitivity_level)
            # endregion

# endregion
