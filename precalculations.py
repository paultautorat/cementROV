# FILE: precalculations.py
# PROJECT: DECARBIN
# AUTHOR: PAUL TAUTORAT
# MODULE DESCRIPTION: MODULE TO CALCULATE VALUES IN main.py, precalculations.py, AND functions.py

# region 1. Import packages and scripts used in this script

import numpy as np
import pandas as pd
import input as io
import re
import copy

# endregion

# region 2. Define variables used in this script

global yearly_cost_dict
yearly_cost_dict = {}
excess_energy_consumption_CCS = {}

# Import variables from input.py
industries, uncertainties, specific_options, sensitivity_options, sensitivity_steps, pipeline_flag, last_period_flag\
    = io.set_user_choices()

inputs = io.get_input(industries,
                      uncertainties,
                      specific_options,
                      sensitivity_options,
                      sensitivity_steps,
                      pipeline_flag,
                      last_period_flag)

run_type = inputs["run_type"]
df_data = inputs["df_data"]
p = inputs["p"]
# Make a deep copy of p to avoid changing the original values
p_original = copy.deepcopy(p)
pp = inputs["pp"]
calcs = inputs["calcs"]
df_pp = inputs["df_pp"]
type_of_model = inputs["type_of_model"]
sensitivity_levels = inputs["sensitivity_levels"]
pipeline_flag = inputs["pipeline_flag"]
last_period_flag = inputs["last_period_flag"]
sensitivity_type = inputs["sensitivity"]
uncertainty_type = inputs["uncertainty"]
industry = inputs["industry"]
plant_type = inputs["type"]
if last_period_flag == "1":
    p[f'q1_5'] = 0
    p[f'q2_5'] = 0
    p[f'q3_5'] = 0
else:
    pass

start_year = p['Ts']
end_year = p['T_calc_end']

n_scenarios = p["sc"]

# Indicates if pricefloor and/or CCfD is enabled
pricefloor = p['PriceFloor']
ccfd = p['CCfD']

# Collect CCfD variables
ccfd_start = p['CCfD_start']
ccfd_type = p['CCfD_type']
ccfd_duration = p['CCfD_duration']

# Collect pricefloor variables
pricefloor_start = p['PriceFloor_start']
pricefloor_duration = p['PriceFloor_duration']

# Type of model fla
if type_of_model == "y":
    # Runs both ROV(1) and non-ROV model(0)
    model_types = ["ROV", "Non-ROV", "Myopic II", "Myopic I"]
else:
    # Runs only ROV model(1)
    model_types = ["ROV"]

# Decides whether policy sensitivity is run or not
if sensitivity_type == "CCfD" or sensitivity_type == "PriceFloor":
    policy_sensitivity_run = 1
else:
    policy_sensitivity_run = 0

pp = df_pp.iloc[:, 0].to_dict()
# Calculate number of plants based on size of pp
numberOfPlants = df_pp.shape[1]

# Calculate full duration between first possible investment year and end of calculations
T = int(p['t_CCS_life'] * 2 + p['t_CCS_inst'])

# Conversion factor to scale plants and convert production volume to energy consumed (e.g. tons of clinker to MJ)
conversion_factors = {"chemical": "gwh_to_mj", "cement": "t_cli_to_mj", "food": "gwh_to_mj", "steel": "kt_crude_to_mj"}
conversion_factor = conversion_factors[industry]

# endregion

# region 3. Define functions used in main.py


def get_energy_mixes(df_data, pp):
    """
    Creates and returns fuelmix_dict based on globally defined p but df_data is now passed by main.
    """
    # Populate fuelmix price data from the sensitivity specific sheet.
    # Patterns to search
    pattern_efficiency = r"^EFFICIENCY_FUEL_"
    pattern_fuelmix_net = r"^emisFac_fuelmix_net_FUEL"
    pattern_fuelmix_gr = r"^emisFac_fuelmix_gr_FUEL"
    pattern_fuelmix_EF = r"^EF_pr_"
    pattern_fuels = re.compile(r'fuel_.*', re.IGNORECASE)
    fuels = list(filter(pattern_fuels.match, p.keys()))  # Returns a list of fuel mixes by searching through all entries in p for "fuel_*"
    fuels = [fuel.split('_', 1)[1] for fuel in fuels]
    fuel_names = [f'FUELMIX_{fuel}' for fuel in fuels]
    price_df = pd.DataFrame(columns=fuel_names, index=range(p['Ts'], p['T_calc_end'] + 1))  # Initializes empty df for yearly prices per fuelmix

    # take the first two letters from the euets_id to get the country code
    country_code = pp['euets_id'][:2]
    print(country_code)

    # Get the country-specific biomass price column from df_data
    biomass_column_name = f'{country_code}_biomass_Med'

    # Check if the column exists in df_data before assignment
    if biomass_column_name in df_data.columns:
        price_df['FUELMIX_CEMENT_BIO'] = df_data[biomass_column_name].values
    else:
        raise KeyError(f"Column '{biomass_column_name}' not found in df_data")


    for fuel in fuels:
        mix = np.array(calcs[fuel]).T
        # Select all columns from df_data starting from "Cost electricity alt \n [EUR/MJ] to "Cost hydrogen \n [EUR/MJ]"
        if fuel.split('_')[-1] != "ALT":
            prices = df_data.loc[:, "Cost electricity ref\n[EUR/MJ]":"Cost hydrogen\n[EUR/MJ]"]  # gets energy prices with ref elec price
            prices = prices.drop(columns="Cost electricity alt\n[EUR/MJ]")
        else:
            prices = df_data.loc[:, "Cost electricity alt\n[EUR/MJ]":"Cost hydrogen\n[EUR/MJ]"]  # gets energy prices with alt elec price
        # We also replace the biomass costs here before we calculate the product
        if fuel == "CEMENT_BIO" and biomass_column_name in df_data.columns:
            prices["Cost biomass\n[EUR/MJ]"] = df_data[biomass_column_name].values

        # Dot product to get fuel cost by year and composition of fuel
        price_mat = np.dot(prices, mix)  # The order of fuels in "calcs" has to be the same as in "data" (i.e., "prices")
        # Add this array to the dataframe
        price_df[f'FUELMIX_{fuel}'] = price_mat

    keys = p.keys()
    # Obtain relevant dictionaries and price list.
    p_fuelmix = price_df.to_numpy()
    efficiency_fuelmix = [p[key] for key in keys if re.match(pattern_efficiency, key, flags=re.IGNORECASE)]
    emisFac_fuelmix_net = [p[key] for key in keys if re.match(pattern_fuelmix_net, key, flags=re.IGNORECASE)]
    emisFac_fuelmix_gr = [p[key] for key in keys if re.match(pattern_fuelmix_gr, key, flags=re.IGNORECASE)]
    EF_pr = [p[key] for key in keys if re.match(pattern_fuelmix_EF, key, flags=re.IGNORECASE)]

    fuelmix_dict = {
        "efficiency": efficiency_fuelmix,
        "emisFac_net": emisFac_fuelmix_net,
        "emisFac_gr": emisFac_fuelmix_gr,
        "EF_pr": EF_pr,
        "price": p_fuelmix,
        "price_df": price_df
    }
    # Print the difference between price_df and price_df_2
    return fuelmix_dict


def get_fs_cost(pp, fuelmix_dict, fuel, uncertainty, uncertainty_value):
    """
    Function to calculate costs of fuel switch
    """

    # Get fuelmix indices
    base, fs = fuelmix_indices(industry, fuel, uncertainty, uncertainty_value)

    I_total = np.full(T, pp[f'i_{fuel}'])
    I_once = [0] * T
    I = [0] * p['numberOfSteps']

    # adapt for inflation and learning rate
    for i in range(T):
        I_total[i] = I_total[i] * (1 + p['IR'] - p[f'lr_{fuel}']) ** i

    if p["SubsidyFS"] == 1:
        for i in range(T):
            if i + p['Ts'] >= p['subsidy_fs_start'] and i + p['Ts'] <= p['subsidy_fs_start'] + p['subsidy_fs_duration']:
                I_total[i] = I_total[i] * (1 - p['subsidy_fs_percentage'])

    # divide installation costs over the installation time (i.e., first p['t_ELEC_inst'] years)
    for i in range(T):  # loop over the X potential investment times (incl. re-invests after Te)
        for t in range(p[f't_inst_{fuel}']):  # loop over the Y years of installation time
            I_once[i] += I_total[i] / p[f't_inst_{fuel}'] / ((1 + pp['r']) ** t)

    for i in range(p['numberOfSteps']):
        # create array with length p['numberOfSteps'] where each possible fuel switch year has inflated costs (IR)
        # discounted to the year of fuel switch

        # installation time is split by installation years and discounted by discount rate
        # For all time steps calculate the reinvestment times
        t_invest = (T - (i * p['lengthOfSteps'])) / p[f't_life_{fuel}']

        # Add all full investments
        for t in range(int(t_invest)):
            I[i] += I_once[i * p['lengthOfSteps'] + t * p[f't_life_{fuel}']] / (1 + pp['r']) ** (
                        t * p[f't_life_{fuel}'])
        # Add all last part of investment with regard to left time
        I[i] += (t_invest - int(t_invest)) * I_once[
            i * p['lengthOfSteps'] + int(t_invest) * p[f't_life_{fuel}'] - 1] / (1 + pp['r']) ** (
                            int(t_invest) * p[f't_life_{fuel}'])

        t_invest = (int(25) - (i * p['lengthOfSteps'])) / p[f't_life_{fuel}']

        # until end of timeline, starting at i+t_FS_inst
        # for t in range(p['T_calc_end'] - (p['Ts'] + p['lengthOfSteps'] * i + p['t_FS_inst'])):
        #     cDelta_fuel_fs[i] += [np.subtract(TH2, TH1)[p['lengthOfSteps'] * i + p['t_FS_inst'] + t] /
        #                        ((1 + pp['r']) ** (t + p['t_FS_inst']))]

    if industry != "steel":
        # yearly fuel cost with mix 1 and 2 in MEUR/y - not yet discounted. MEUR/year = MJ/y * EUR/MJ * 0.000001 MEUR/EUR
        TH1 = pp['capacity'] * p[conversion_factor] / fuelmix_dict["efficiency"][base] * fuelmix_dict["price"][:, base] * p['eur_to_meur']
        TH2 = pp['capacity'] * p[conversion_factor] / fuelmix_dict["efficiency"][fs] * fuelmix_dict["price"][:, fs] * p['eur_to_meur']
        EN = np.subtract(TH2, TH1)

        energy_consumption_1 = pp['capacity'] / fuelmix_dict["efficiency"][base]
        energy_consumption_2 = pp['capacity'] / fuelmix_dict["efficiency"][fs]
        excess_consumption = np.subtract(energy_consumption_2, energy_consumption_1)

    else:
        TH1 = pp['capacity'] * p[conversion_factor] * fuelmix_dict["price"][:, base] * p['eur_to_meur']
        if fuel == "bio":
            TH2 = pp['capacity'] * p['kt_crude_to_mj_ng'] * fuelmix_dict["price"][:, fs] * p['eur_to_meur']
        if fuel == "h2":
            TH2 = pp['capacity'] * p['kt_crude_to_mj_h2'] * fuelmix_dict["price"][:, fs] * p['eur_to_meur']

        EN = np.subtract(TH2, TH1)
        excess_consumption = pp[f"add_heat_{fuel}"]

    OM = np.full(T, pp[f'o_{fuel}'])  # FS opex costs
    for i in range(T):
        OM[i] = OM[i] * (1 + p['IR']) ** i

    # EN and OM are yearly costs, I is the investment cost which occurs per time step only.
    # Fuel refers to h2 or bio 
    excess_energy_consumption_CCS[f"{fuel}"] = excess_consumption
    yearly_cost_dict[f'fs_cost_EN_{fuel}_{uncertainty_value}'] = EN
    yearly_cost_dict[f'fs_cost_OM_{fuel}_{uncertainty_value}'] = OM
    yearly_cost_dict[f'fs_cost_I_{fuel}_{uncertainty_value}'] = I

    OM_summed = cumulate_cost_certain(pp, OM, fuel)

    # Add up cost components to get total cost of installing CCS in a given year
    TC = I + OM_summed  # + EN_summed

    if uncertainty == "Electricity Price":
        EN_summed = cumulate_cost_uncertain(pp, EN, fuel)
        c_fs_dict = {
            "tot": TC,
            "inst": I,
            "om": OM_summed
        }

        c_fs_dict_en = {
            "en": EN_summed
        }

    if uncertainty == "Pipeline":
        EN_summed = cumulate_cost_certain(pp, EN, fuel)
        c_fs_dict = {
            "tot": TC,
            "inst": I,
            "om": OM_summed,
            "en": EN_summed
        }

        # Create empty dictionary for EN
        c_fs_dict_en = {
            "en": 0
        }

    return c_fs_dict, c_fs_dict_en


def get_ccs_cost(pp, CCS_scenario, third_scenario, fuelmix_dict, uncertainty):
    """
    Function to extract ccs cost values from input_ROV.xlsx and to add up costs over years
    """
    # Uncertainty is now passed by main as uncertainties are included in the loops.
    if uncertainty == "Electricity Price":
        elec_scenario = third_scenario
        # in the case of electricity price uncertainty, choose which pipeline scenario to assume
        if pipeline_flag == 'Pipeline not available':
            pipeline_scenario = "ref"
        elif pipeline_flag == 'Pipeline available':
            pipeline_scenario = "alt"
        else:
            print("Error: pipeline_flag not defined correctly")
    else:
        pipeline_scenario = third_scenario
        elec_scenario = "ref"

    # region Create I
    if CCS_scenario == "ref":
        I_total = np.full(T, pp['i_ccs_ref'])
    else:
        I_total = np.full(T, pp['i_ccs_alt'])
    # adapt for inflation
    for i in range(T):
        I_total[i] = I_total[i] * (1 + p['IR'] - p['lr_CCS']) ** i

    I_once = [0] * T
    I = [0] * p['numberOfSteps']

    if p["SubsidyCCS"] == 1:
        for i in range(T):
            if i + p['Ts'] >= p['subsidy_ccs_start'] and i + p['Ts'] <= p['subsidy_ccs_start'] + p[
                'subsidy_ccs_duration']:
                I_total[i] = I_total[i] * (1 - p['subsidy_ccs_percentage'])

    # divide installation costs over the installation time (i.e., first p['t_CCS_inst'] years)

    for i in range(T):  # loop over the X potential investment times (incl. re-invests after Te)
        for t in range(p['t_CCS_inst']):  # loop over the Y years of installation time
            I_once[i] += I_total[i] / p['t_CCS_inst'] / ((1 + pp['r']) ** t)


    # Calculate the sum of all investment cost depending on the timing of invest (i) and discount them to the base year
    # I[i] is the sum of the initial and re-investment. The timing of re-investment is determined by p['t_CCS_life']
    # (p['numberOfSteps'] - 1 - i) * p['lengthOfSteps'] / p['t_CCS_life'] adjusts the re-investment cost for the
    # remaining lifetime of the installation

    for i in range(p['numberOfSteps']):
        # For all time steps calculate the reinvestment times
        t_invest = (T - (i * p['lengthOfSteps'])) / p['t_CCS_life']
        # Add all full investments
        for t in range(int(t_invest)):
            I[i] += I_once[i * p['lengthOfSteps'] + t * p['t_CCS_life']] / (1 + pp['r']) ** (t * p['t_CCS_life'])
        # Add all last part of investment with regard to left time
        I[i] += (t_invest - int(t_invest)) * I_once[i * p['lengthOfSteps'] + int(t_invest) * p['t_CCS_life'] - 1] / (
                1 + pp['r']) ** (int(t_invest) * p['t_CCS_life'])

        t_invest = (25 - (i * p['lengthOfSteps'])) / p['t_CCS_life']

    # endregion

    # region Create OM, EN and ST
    # OM = df_data.loc[:, 'Cost CCS operations cost\n[MEUR/y/capacity]'].to_numpy()
    OM = np.full(T, pp['o_ccs'])  # CCS opex costs
    for i in range(T):
        OM[i] = OM[i] * (1 + p['IR']) ** i
    Qelccs = pp['ccs_add_elec']  # additional electricity needed
    add_elec_ccs = Qelccs * 1 / p['gwh_to_mj']
    Pel = df_data[f'Cost electricity {elec_scenario}\n[EUR/MJ]'].to_numpy()  # electricity price
    Qthccs = pp['ccs_add_heat']
    add_heat_ccs = Qthccs * 1 / p['gwh_to_mj']
    # Calculating energy cost of CCS installation assuming current fuel mix. MEUR/y = (MJ(add_elec) /y * EUR(elec) /MJ + M(add_heat) /y * EUR(heat) /MJ) * MEUR/EUR
    EN = (Qelccs * Pel + Qthccs * fuelmix_dict["price"][:, 0] / fuelmix_dict["efficiency"][0]) * p["eur_to_meur"]
    # storage and transport cost: MEUR/y = (EUR/tco2 * 0.9 * MJ/y GJ/MJ* tco2/GJ) * MEUR/EUR

    # Cost variation depending on pipeline scenario.
    ST_costs_short_term_ref = pp['ccs_storage_cost_no_pipeline_short_term']
    ST_costs_long_term_ref = pp['ccs_storage_cost_no_pipeline_long_term']
    ST_costs_short_term_alt = pp['ccs_storage_cost_pipeline_short_term']
    ST_costs_long_term_alt = pp['ccs_storage_cost_pipeline_long_term']

    # Computes range of costs for each year and then multiplies by appropriated factors to compute ST.
    st_ref = np.zeros(T)
    st_alt = np.zeros(T)
    # Costs are linearly interpolated between short-term and long-term costs
    st_ref[0:p['Te'] - p['Ts']] = np.linspace(ST_costs_short_term_ref, ST_costs_long_term_ref, p['Te'] - p['Ts'])
    st_ref[p['Te'] - p['Ts']:T] = ST_costs_long_term_ref  # Costs are constant after Te
    # Costs are linearly interpolated between short-term and long-term costs
    st_alt[0:p['Te'] - p['Ts']] = np.linspace(ST_costs_short_term_alt, ST_costs_long_term_alt, p['Te'] - p['Ts'])
    st_alt[p['Te'] - p['Ts']:T] = ST_costs_long_term_alt  # Costs are constant after Te

    # Account for inflation
    for i in range(T):
        st_ref[i] = st_ref[i] * (1 + p['IR']) ** i
        st_alt[i] = st_alt[i] * (1 + p['IR']) ** i

    if pipeline_scenario == 'ref':
        ST = st_ref * p['eta_CCS'] * (pp['capacity'] * p[conversion_factor] + Qthccs) * p['mj_to_gj'] * \
             fuelmix_dict["emisFac_gr"][0] * p["eur_to_meur"]
    else:
        ST = st_alt * p['eta_CCS'] * (pp['capacity'] * p[conversion_factor] + Qthccs) * p['mj_to_gj'] * \
             fuelmix_dict["emisFac_gr"][0] * p["eur_to_meur"]

    # Encodes CCS cost with CCS scenario (ref or alt) and third scenario (Electricity Price or Pipeline)
    yearly_cost_dict[f'ccs_cost_EN_{CCS_scenario}_{third_scenario}'] = EN
    yearly_cost_dict[f'ccs_cost_OM_{CCS_scenario}_{third_scenario}'] = OM
    yearly_cost_dict[f'ccs_cost_I_{CCS_scenario}_{third_scenario}'] = I
    yearly_cost_dict[f'ccs_cost_ST_{CCS_scenario}_{third_scenario}'] = ST

    excess_energy_consumption_CCS["ccs_electricity"] = add_elec_ccs
    excess_energy_consumption_CCS["ccs_heat"] = add_heat_ccs

    OM_summed = cumulate_cost_certain(pp, OM, 'ccs')

    # Cumulate cost over time
    if uncertainty == "Pipeline":
        EN_summed = cumulate_cost_certain(pp, EN, 'ccs')
        ST_summed = cumulate_cost_uncertain(pp, ST, 'ccs')
        TC = I + OM_summed + EN_summed  # + ST_summed
        c_ccs_dict = {
            "tot": TC,
            "inst": I,
            "om": OM_summed,
            "en": EN_summed
        }

        c_ccs_dict_trst = {
            "trst": ST_summed
        }

        # Create empty dictionary for EN
        c_ccs_dict_en = {
            "en": 0
        }
    else:
        EN_summed = cumulate_cost_uncertain(pp, EN, 'ccs')
        ST_summed = cumulate_cost_certain(pp, ST, 'ccs')
        TC = I + OM_summed + ST_summed  # + EN_summed
        c_ccs_dict = {
            "tot": TC,
            "inst": I,
            "om": OM_summed,
            "trst": ST_summed
        }

        # Create empty dictionary for ST
        c_ccs_dict_trst = {
            "trst": 0
        }

        c_ccs_dict_en = {
            "en": EN_summed
        }

    # endregion

    return c_ccs_dict, c_ccs_dict_trst, c_ccs_dict_en, st_ref, st_alt


def get_elec_cost(pp, elec_scenario, fuelmix_dict, uncertainty):
    """
    Function to extract electrification cost values from input_ROV.xlsx and to add up costs over years
    """
    # Uncertainty obtained from main. If pipeline uncertainty is chosen, electricity price is always set to ref,
    # overriding the input.
    if uncertainty != "Electricity Price":
        elec_scenario = "ref"

    if pp['ELEC'] == 1:
        # region Create I
        I_total = np.full(T, pp['i_elec'])
        I_once = [0] * T
        I = [0] * p['numberOfSteps']

        # adapt for inflation and learning rate
        for i in range(T):
            I_total[i] = I_total[i] * (1 + p['IR'] - p['lr_ELEC']) ** i

        if p["SubsidyHP"] == 1:
            for i in range(T):
                if i + p['Ts'] >= p['subsidy_hp_start'] and i + p['Ts'] <= p['subsidy_hp_start'] + p['subsidy_hp_duration']:
                    I_total[i] = I_total[i] * (1 - p['subsidy_hp_percentage'])
        # divide installation costs over the installation time (i.e., first p['t_ELEC_inst'] years)
        for i in range(T):  # loop over the X potential investment times (incl. re-invests after Te)
            for t in range(p['t_ELEC_inst']):  # loop over the Y years of installation time
                I_once[i] += I_total[i] / p['t_ELEC_inst'] / ((1 + pp['r']) ** t)

        # Calculate the sum of all investment cost depending on the timing of invest (i) and discount to the base year
        # I[i] is the sum of the initial and re-investment. The timing of re-investment is determined by p['t_CCS_life']
        # (p['numberOfSteps'] - 1 - i) * p['lengthOfSteps'] / p['t_ELEC_life'] adjusts the re-investment cost for the
        # remaining lifetime of the installation
        for i in range(p['numberOfSteps']):
            # For all time steps calculate the reinvestment times
            t_invest = (T - (i * p['lengthOfSteps'])) / p['t_ELEC_life']
            # Add all full investments
            for t in range(int(t_invest)):
                I[i] += I_once[i * p['lengthOfSteps'] + t * p['t_ELEC_life']] / (1 + pp['r']) ** (t * p['t_ELEC_life'])
            # Add all last part of investment with regard to left time
            I[i] += (t_invest - int(t_invest)) * I_once[
                i * p['lengthOfSteps'] + int(t_invest) * p['t_ELEC_life'] - 1] / (1 + pp['r']) ** (
                            int(t_invest) * p['t_ELEC_life'])

            t_invest = (25 - (i * p['lengthOfSteps'])) / p['t_ELEC_life']

        # endregion

        # region Create OM, EN and ST
        # OM = df_data.loc[:, 'Cost CCS operations cost\n[MEUR/y/capacity]'].to_numpy()
        OM = np.full(T, pp['o_elec'])  # CCS opex costs

        for i in range(T):
            OM[i] = OM[i] * (1 + p['IR']) ** i

        Pel = df_data[f'Cost electricity {elec_scenario}\n[EUR/MJ]'].to_numpy()  # electricity price
        COP = pp['cop']
        # Calculating energy cost of elec installation assuming current fuel mix. MEUR/y =
        # (MJheat * (EUR/MJelec * MJelec/MJheat - EUR/MJheat)) *MEUR/EUR
        EN = (pp['capacity'] * p[conversion_factor] * (
                Pel * (1 / COP) - fuelmix_dict["price"][:, 0] / fuelmix_dict["efficiency"][0])) * p["eur_to_meur"]

        # Elec Scenario refers to electricity scenario (always ref if uncertainty is pipeline)
        # and uncertainty is either Electricity Price or Pipeline
        yearly_cost_dict[f'elec_cost_EN_{elec_scenario}_{uncertainty}'] = EN
        yearly_cost_dict[f'elec_cost_OM_{elec_scenario}_{uncertainty}'] = OM
        yearly_cost_dict[f'elec_cost_I_{elec_scenario}_{uncertainty}'] = I

        # Cumulate cost over time
        OM_summed = cumulate_cost_certain(pp, OM, 'elec')
        if uncertainty == "Electricity Price":
            EN_summed = cumulate_cost_uncertain(pp, EN, 'elec')
            TC = I + OM_summed  # + EN_summed
            c_elec_dict = {
                "tot": TC,
                "inst": I,
                "om": OM_summed
            }

            c_elec_dict_en = {
                "en": EN_summed
            }
        else:
            EN_summed = cumulate_cost_certain(pp, EN, 'elec')
            TC = I + OM_summed + EN_summed
            c_elec_dict = {
                "tot": TC,
                "inst": I,
                "om": OM_summed,
                "en": EN_summed
            }
            # Create empty dictionary for EN
            c_elec_dict_en = {
                "en": 0
            }
        # endregion

    else:
        c_elec_dict = {
            "tot": [0] * p['numberOfSteps'],
            "inst": [0] * p['numberOfSteps'],
            "om": [0] * p['numberOfSteps'],
            "en": [0] * p['numberOfSteps']
        }

        # Create empty dictionary for EN
        c_elec_dict_en = {
            "en": 0
        }

    return c_elec_dict, c_elec_dict_en
    # endregion


def get_emissions_cost(pp, ETS_scenario, fuelmix_dict, vector):
    """
    Function to extract emissions costs
    """

    # Get fuelmix indices (NOTE: Defaults for Uncertainty and Uncertainty value are used, because there is no influence
    base, fs_bio = fuelmix_indices(industry, "bio")
    base, fs_h2 = fuelmix_indices(industry, "h2")

    df_co2_cost = df_data.loc[:, f'Cost CO2 {ETS_scenario}\n[EUR/tCO2]']
    energy_demand = pp['capacity'] * p[conversion_factor] * p['mj_to_gj']  # Energy demand in GJ
    additionalEnergy_demand_ccs = pp['ccs_add_heat']  # Demand in MJ

    emis_dict = {
        "fuel": energy_demand * np.array(fuelmix_dict["emisFac_gr"]) / fuelmix_dict["efficiency"],
        # tco2/year = GJ/year * tco2/GJ
        "fos": energy_demand * np.array(fuelmix_dict["emisFac_net"]) / fuelmix_dict["efficiency"],
        "bio": energy_demand * np.subtract(fuelmix_dict["emisFac_gr"], fuelmix_dict["emisFac_net"]) / fuelmix_dict[
            "efficiency"],
        "process": pp['capacity'] * np.array(fuelmix_dict['EF_pr']),
        "addEnergy_ccs_fos": additionalEnergy_demand_ccs * p['mj_to_gj'] *  np.array(fuelmix_dict["emisFac_net"]) /fuelmix_dict["efficiency"],
        "addEnergy_ccs_bio": additionalEnergy_demand_ccs * p['mj_to_gj'] * (np.subtract(fuelmix_dict["emisFac_gr"], fuelmix_dict["emisFac_net"])) / fuelmix_dict["efficiency"]
    }

    # Total emissions are a sum of fuel and process emissions
    emis_dict["tot"] = emis_dict["fuel"] + emis_dict["process"]

    c_emis_dict = {
        "fuel": np.outer(df_co2_cost, emis_dict["fuel"]) * p['eur_to_meur'],
        # MEUR/year = EUR/tco2 * tco2/year * MEUR/EUR
        "fos": np.outer(df_co2_cost, emis_dict["fos"]) * p['eur_to_meur'],
        "bio": np.outer(df_co2_cost, emis_dict["bio"]) * p['eur_to_meur'],
        "process": np.outer(df_co2_cost, emis_dict["process"]) * p['eur_to_meur'],
        "tot": np.outer(df_co2_cost, emis_dict["tot"]) * p['eur_to_meur'],
        "addEnergy_ccs_fos": np.outer(df_co2_cost, emis_dict["addEnergy_ccs_fos"]) * p['eur_to_meur'],
        "addEnergy_ccs_bio": np.outer(df_co2_cost, emis_dict["addEnergy_ccs_bio"]) * p['eur_to_meur']
    }

    c_emissions_ccs_yearly = np.array(p['eta_CCS'] * c_emis_dict["tot"][:, base])
    c_emissions_ccs_addEnergy_yearly = (1 - np.array(p['eta_CCS'])) * np.array(c_emis_dict["addEnergy_ccs_fos"][:, base]) \
                                      -     np.array(p['eta_CCS'])  * np.array(c_emis_dict["addEnergy_ccs_bio"][:, base])
    c_emissions_fs_bio_yearly = np.subtract(c_emis_dict["fos"][:, base], c_emis_dict["fos"][:, fs_bio])
    c_emissions_fs_h2_yearly  = np.subtract(c_emis_dict["fos"][:, base], c_emis_dict["fos"][:, fs_h2 ])
    c_emissions_ccs_fs_bio_yearly = np.array(c_emis_dict["tot"][:, fs_bio] * p['eta_CCS'] + (c_emis_dict["fos"][:, base] - c_emis_dict["fos"][:, fs_bio]) * (1 - p['eta_CCS']))
    c_emissions_ccs_fs_h2_yearly  = np.array(c_emis_dict["tot"][:, fs_h2 ] * p['eta_CCS'] + (c_emis_dict["fos"][:, base] - c_emis_dict["fos"][:, fs_h2 ]) * (1 - p['eta_CCS']))
    c_emissions_ccs_fs_bio_addEnergy_yearly = (1 - np.array(p['eta_CCS'])) * np.array(c_emis_dict["addEnergy_ccs_fos"][:, fs_bio]) \
                                             -     np.array(p['eta_CCS'])  * np.array(c_emis_dict["addEnergy_ccs_bio"][:, fs_bio])
    c_emissions_ccs_fs_h2_addEnergy_yearly = (1 - np.array(p['eta_CCS'])) * np.array(c_emis_dict["addEnergy_ccs_fos"][:, fs_h2]) \
                                             -     np.array(p['eta_CCS'])  * np.array(c_emis_dict["addEnergy_ccs_bio"][:, fs_h2])
    c_emissions_elec_yearly = np.array(c_emis_dict["tot"][:, base])

    # Extract yearly costs to the dictionary
    # Emission benefit depends only on the ETS scenario.
    yearly_cost_dict[f'emissions_cost_ccs_{ETS_scenario}'] = c_emissions_ccs_yearly
    yearly_cost_dict[f'emissions_cost_ccs_addEnergy_{ETS_scenario}'] = c_emissions_ccs_addEnergy_yearly
    yearly_cost_dict[f'emissions_cost_fs_bio_{ETS_scenario}'] = c_emissions_fs_bio_yearly
    yearly_cost_dict[f'emissions_cost_fs_h2_{ETS_scenario}'] = c_emissions_fs_h2_yearly
    yearly_cost_dict[f'emissions_cost_ccs_fs_bio_{ETS_scenario}'] = c_emissions_ccs_fs_bio_yearly
    yearly_cost_dict[f'emissions_cost_ccs_fs_h2_{ETS_scenario}'] = c_emissions_ccs_fs_h2_yearly
    yearly_cost_dict[f'emissions_cost_ccs_fs_bio_addEnergy_{ETS_scenario}'] = c_emissions_ccs_fs_bio_addEnergy_yearly
    yearly_cost_dict[f'emissions_cost_ccs_fs_h2_addEnergy_{ETS_scenario}'] = c_emissions_ccs_fs_h2_addEnergy_yearly
    yearly_cost_dict[f'emissions_cost_elec_{ETS_scenario}'] = c_emissions_elec_yearly

    if vector == "certain":
        c_emissions_ccs = cumulate_cost_certain(pp, c_emissions_ccs_yearly, 'ccs')
        c_emissions_ccs_addEnergy = cumulate_cost_certain(pp, c_emissions_ccs_addEnergy_yearly, 'ccs')

        c_emissions_fs_bio = cumulate_cost_certain(pp, c_emissions_fs_bio_yearly, 'bio')
        c_emissions_ccsFs_bio = cumulate_cost_certain(pp, c_emissions_ccs_fs_bio_yearly, 'ccs')
        c_emissions_ccsFs_bio_addEnergy = cumulate_cost_certain(pp, c_emissions_ccs_fs_bio_addEnergy_yearly, 'ccs')

        c_emissions_fs_h2 = cumulate_cost_certain(pp, c_emissions_fs_h2_yearly, 'h2')
        c_emissions_ccsFs_h2 = cumulate_cost_certain(pp, c_emissions_ccs_fs_h2_yearly, 'ccs')
        c_emissions_ccsFs_h2_addEnergy = cumulate_cost_certain(pp, c_emissions_ccs_fs_h2_addEnergy_yearly, 'ccs')

        c_emissions_elec = cumulate_cost_certain(pp, c_emissions_elec_yearly, 'elec')

    else:  # elif vector == "uncertain":
        c_emissions_ccs = cumulate_cost_uncertain(pp, c_emissions_ccs_yearly, 'ccs')
        c_emissions_ccs_addEnergy = cumulate_cost_uncertain(pp, c_emissions_ccs_addEnergy_yearly, 'ccs')

        c_emissions_fs_bio = cumulate_cost_uncertain(pp, c_emissions_fs_bio_yearly, 'bio')
        c_emissions_ccsFs_bio = cumulate_cost_uncertain(pp, c_emissions_ccs_fs_bio_yearly, 'ccs')
        c_emissions_ccsFs_bio_addEnergy = cumulate_cost_uncertain(pp, c_emissions_ccs_fs_bio_addEnergy_yearly, 'ccs')

        c_emissions_fs_h2 = cumulate_cost_uncertain(pp, c_emissions_fs_h2_yearly, 'h2')
        c_emissions_ccsFs_h2 = cumulate_cost_uncertain(pp, c_emissions_ccs_fs_h2_yearly, 'ccs')
        c_emissions_ccsFs_h2_addEnergy = cumulate_cost_uncertain(pp, c_emissions_ccs_fs_h2_addEnergy_yearly, 'ccs')

        c_emissions_elec = cumulate_cost_uncertain(pp, c_emissions_elec_yearly, 'elec')

    # Set values to zero in case elec options is deactivated
    if pp['ELEC'] == 0:
        c_emissions_elec = np.zeros(c_emissions_elec.shape)

    # Set values of staggered options to zero in case of steel
    if industry == "steel":
        c_emissions_ccsFs_bio = np.zeros(c_emissions_ccsFs_bio.shape)
        c_emissions_ccsFs_h2 = np.zeros(c_emissions_ccsFs_h2.shape)
        c_emissions_ccsFs_bio_addEnergy = np.zeros(c_emissions_ccsFs_bio_addEnergy.shape)
        c_emissions_ccsFs_h2_addEnergy = np.zeros(c_emissions_ccsFs_h2_addEnergy.shape)

    c_emis_cumulated_dict = {
        "ccs": c_emissions_ccs,
        "fs_bio": c_emissions_fs_bio,
        "fs_h2": c_emissions_fs_h2,
        "ccsFs_bio": c_emissions_ccsFs_bio,
        "ccsFs_h2": c_emissions_ccsFs_h2,
        "ccs_addEnergy": c_emissions_ccs_addEnergy,
        "ccsFs_bio_addEnergy": c_emissions_ccsFs_bio_addEnergy,
        "ccsFs_h2_addEnergy": c_emissions_ccsFs_h2_addEnergy,
        "elec": c_emissions_elec
    }


    return c_emis_cumulated_dict


def get_prices(fuelmix_dict):
    pd.set_option('mode.chained_assignment', None)
    return_df = fuelmix_dict['price_df']
    return_df.loc[:, 'Cost CO2 ref\n[EUR/tCO2]'] = df_data.loc[:, 'Cost CO2 ref\n[EUR/tCO2]']
    return_df.loc[:, 'Cost CO2 alt\n[EUR/tCO2]'] = df_data.loc[:, 'Cost CO2 alt\n[EUR/tCO2]']

    return return_df


def probability_mix(sensitivity_level):
    """Generates a probability mix matrix and a results matrix for each run"""

    matrix, matrix_rov, matrix_original = create_probability_matrices(sensitivity_level, "ROV")
    pathway_dicts, pathway_dicts_nonzero = create_pathways(matrix)
    state_probs_matrix = np.zeros((p['numberOfSteps'], 8))
    state_probs_matrix[0][-1] = 1

    for i in range(1, p['numberOfSteps']):
        state_probs_matrix[i] = np.dot(matrix[i-1], state_probs_matrix[i-1])

    return matrix, state_probs_matrix, pathway_dicts, pathway_dicts_nonzero


def aggregated_deployment_fuel(option_exerc, p, excess_energy_consumption, calcs, plant):
    def fill_nonzero(row):
        nonzero_value = None  # Variable to store the value of the first non-zero value in the row
        decision = False  # Flag to indicate whether an investment has been done up until now

        for i, value in enumerate(row[0:6]):
            # If no decisions taken yet, continue to next iteration
            if value == 0 and decision == False:
                continue

            # If decision has not been taken yet and a decision is made in the current time step,
            # set nonzero_value to the value and set decision to True
            elif value != 0 and not pd.isna(value) and decision == False:
                nonzero_value = value
                decision = True

            # If decision has been taken and the value is 0, then set the value to the nonzero_value
            elif value == 0 and decision:
                row[i] = nonzero_value

            # If decision has been taken, and timestep value is non-zero, then:
            # 1. If the value is 1 and CCS is still allowed, set the nonzero value to 21 or 31 for BIO + CCS or H2 + CCS
            # 2. If the value is not 1, then just replace the value with the nonzero value
            elif value != 0 and not pd.isna(value) and decision:
                if value == 1 and nonzero_value == 2:
                    nonzero_value = 192
                    row[i] = nonzero_value
                elif value == 1 and nonzero_value == 3:
                    nonzero_value = 193
                    row[i] = nonzero_value
                elif value == 2 and nonzero_value == 1:
                    nonzero_value = 192
                    row[i] = nonzero_value
                elif value == 3 and nonzero_value == 1:
                    nonzero_value = 193
                    row[i] = nonzero_value
                else:
                    nonzero_value = value

        return row

    # Apply function to DataFrame
    # If plant == 0 add a dummy row to the DataFrame to make it a DataFrame
    # Capacity = 0
    # Plant = "dummy"
    # Temp = ""
    # 0,1,2,3,4,5 = 0
    if plant == 0:
        dummy_row = pd.Series({0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 'plant': 'dummy', 'capacity': 0, 'temp': '-'})
        dummy_row.name = "RRR"
        option_exerc_updated = pd.concat([option_exerc.to_frame().transpose(), dummy_row.to_frame().transpose()], ignore_index=True)
    else:
        option_exerc_updated = option_exerc.apply(fill_nonzero, axis=1)

    if industry == "cement":
        option_exerc_updated['capacity'] = option_exerc_updated['capacity'] * p['t_cli_to_mj'] / p['gwh_to_mj']
    elif industry == "chemical":
        option_exerc_updated['capacity'] = option_exerc_updated['capacity']

    def get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag):
        fuelmix_base = industry_fuelmix_map[industry]['base']
        fuelmix = industry_fuelmix_map[industry][technology]
        fuelmix_array = calcs[fuelmix]
        capacity = capacity * p[f'EFFICIENCY_FUEL_{fuelmix_base}'] / p[f'EFFICIENCY_FUEL_{fuelmix}']
        if technology == "electricity":
            capacity = capacity / p[f'COP_{temp}']
        if ccs_flag:
            capacity += excess_energy_consumption['ccs_heat']
        fuelmix_array = fuelmix_array * capacity
        if ccs_flag:
            fuelmix_array["electricity"] = excess_energy_consumption['ccs_electricity']

        return fuelmix_array

    numberOfSteps = p['numberOfSteps']

    cols = np.arange(0, numberOfSteps+1)

    data_index = ['natural gas', 'electricity', 'coal', 'fuel oil', 'biomass', 'other fossil waste', 'hydrogen']

    result_df = pd.DataFrame(columns=cols, index = data_index)

    result_df = result_df.fillna(0)

    #initial_capacity = option_exerc['capacity'].sum()

    industry_fuelmix_map = {
        "cement": {"base": "CEMENT_BASE", "biomass": "CEMENT_BIO", "hydrogen": "CEMENT_H2"},
        "steel": {"base": "STEEL_BASE", "biomass": "STEEL_DRI_NG", "hydrogen": "STEEL_DRI_H2"},
        "chemical": {"base": "GAS", "biomass": "BIO95", "hydrogen": "H2", "electricity": "ELEC"},
        "food": {"base": "GAS", "biomass": "BIO95", "hydrogen": "H2", "electricity": "ELEC"},
    }

    fuelmix_base = industry_fuelmix_map[industry]['base']
    fuelmix_array = calcs[fuelmix_base]

    # Rename columns of option exerc updated to start from 1 but leave other columns as they are

    option_exerc_updated.rename(columns=lambda x: x + 1 if isinstance(x, int) else x, inplace=True)

    # Add a column of zeros to all rows of option exerc updated, this is the initial capacity
    option_exerc_updated.insert(0, 0, 0)

    if industry == "chemical":
        scale_factor = {
            'PLANT 1': 56 * 0.4,
            'PLANT 2': 56 * 0.4,
            'PLANT 3': 56 * 0.2,
            'PLANT 4': 8 * 0.4,
            'PLANT 5': 8 * 0.4,
            'PLANT 6': 8 * 0.2,
            'PLANT 7': 4 * 0.4,
            'PLANT 8': 4 * 0.4,
            'PLANT 9': 4 * 0.2
        }

    for idx, row in option_exerc_updated.iterrows():
        if industry == "chemical":
            capacity = row['capacity'] * scale_factor[row['plant']]
        else:
            capacity = row['capacity']
        temp = row['temp']

        for i in range(0, numberOfSteps+1):
            ccs_flag = False
            timestep_value = int(row[i])

            if timestep_value == 0:
                technology = "base"
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value == 1:
                technology = "base"
                ccs_flag = True
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value == 2:
                technology = "biomass"
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value == 3:
                technology = "hydrogen"
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value == 4:
                technology = "electricity"
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value in [12, 192, 291]:
                technology = "biomass"
                ccs_flag = True
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

            elif timestep_value in [13, 193, 391]:
                technology = "hydrogen"
                ccs_flag = True
                fuelmix_array = get_fuelmix_array(industry_fuelmix_map, industry, technology, capacity, ccs_flag)
                result_df.iloc[:, i] += fuelmix_array

    return result_df


def apply_sensitivity(data_sheet, pp_new, sensitivity_selected, sensitivity_level):
    """Updates data sheet or pp with the sensitivity values based on the sensitivity selected"""

    if sensitivity_selected == "WACC":
        pp_new.loc['r'] = pp_new.loc['r'] * (1 + sensitivity_level)
    elif sensitivity_selected == "Uncertainties":
        pass  # Sensitivity is applied when the probability matrix is assembled
    # Reset index of data sheet
    data_sheet.reset_index(drop=False, inplace=True)
    for idx, row in data_sheet.iterrows():
        data_sheet.loc[idx, "Cost CO2 ref\n[EUR/tCO2]"] = get_cost_policy(data_sheet, idx, sensitivity_selected, sensitivity_level, scenario="ref")
        data_sheet.loc[idx, "Cost CO2 alt\n[EUR/tCO2]"] = get_cost_policy(data_sheet, idx, sensitivity_selected, sensitivity_level, scenario="alt")
        # Add the sensitivity level to the respective column in the data sheet
        if sensitivity_selected == "Gas":
            data_sheet.loc[idx, "Cost natural gas\n[EUR/MJ]"] = row["Cost natural gas\n[EUR/MJ]"] * (1 + sensitivity_level)
        elif sensitivity_selected == "Electricity":
            data_sheet.loc[idx, "Cost electricity ref\n[EUR/MJ]"] = row["Cost electricity ref\n[EUR/MJ]"] * (1 + sensitivity_level)
            data_sheet.loc[idx, "Cost electricity alt\n[EUR/MJ]"] = row["Cost electricity alt\n[EUR/MJ]"] * (1 + sensitivity_level)
        elif sensitivity_selected == "Biomass":
            data_sheet.loc[idx, "Cost biomass\n[EUR/MJ]"] = row["Cost biomass\n[EUR/MJ]"] * (1 + sensitivity_level)
        # else simply continue without changing either data_sheet or pp_new
        else:
            continue

    return data_sheet, pp_new


def assemble_payback_values(input_yearly_cost_dict, pp):
    """
    Assembles the payback values for the different scenarios.
    """

    yearly_cost_dict = compute_emissions_values(input_yearly_cost_dict, p)

    # FS costs do not vary by scenario
    fs_pattern = r'^fs_cost_'

    # sc1 patterns where all are on alternative path
    sc1_pattern_ccs = r'^ccs_cost_(?=.*alt_alt).*'
    sc1_pattern_elec = r'^elec_cost_(?=.*alt).*'
    sc1_pattern_emissions = r'^emissions_cost_.*_alt'

    # sc2 patterns where elec is on reference path
    sc2_pattern_ccs = r'^ccs_cost_(?=.*alt_ref).*'
    sc2_pattern_elec = r'^elec_cost_(?=.*ref).*'
    sc2_pattern_emissions = r'^emissions_cost_.*_alt'

    # sc3 patterns where ets is on reference path
    sc3_pattern_ccs = r'^ccs_cost_(?=.*alt_alt).*'
    sc3_pattern_elec = r'^elec_cost_(?=.*alt).*'
    sc3_pattern_emissions = r'^emissions_cost.*weighted$'

    # sc4 patterns where ets and elec is on reference path
    sc4_pattern_ccs = r'^ccs_cost_(?=.*alt_ref).*'
    sc4_pattern_elec = r'^elec_cost_(?=.*ref).*'
    sc4_pattern_emissions = r'^emissions_cost.*weighted$'

    # sc5 patterns where ccs is on reference path
    sc5_pattern_ccs = r'^ccs_cost_(?=.*ref_alt).*'
    sc5_pattern_elec = r'^elec_cost_(?=.*alt).*'
    sc5_pattern_emissions = r'^emissions_cost_.*_alt'

    # sc6 patterns where ccs and elec is on reference path
    sc6_pattern_ccs = r'^ccs_cost_(?=.*ref_ref).*'
    sc6_pattern_elec = r'^elec_cost_(?=.*ref).*'
    sc6_pattern_emissions = r'^emissions_cost_.*_alt'

    # sc7 patterns where ccs and ets is on reference path
    sc7_pattern_ccs = r'^ccs_cost_(?=.*ref_alt).*'
    sc7_pattern_elec = r'^elec_cost_(?=.*alt).*'
    sc7_pattern_emissions = r'^emissions_cost.*weighted$'

    # sc8 patterns where all are on reference path
    sc8_pattern_ccs = r'^ccs_cost_(?=.*ref_ref).*'
    sc8_pattern_elec = r'^elec_cost_(?=.*ref).*'
    sc8_pattern_emissions = r'^emissions_cost.*weighted$'

    keys = yearly_cost_dict.keys()

    # sc1_keys are ones where the pattern matches any of the three above
    sc1_keys = [k for k in keys if re.match(sc1_pattern_ccs, k) or re.match(sc1_pattern_elec, k) or re.match(sc1_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc2_keys are ones where the pattern matches any of the three above
    sc2_keys = [k for k in keys if re.match(sc2_pattern_ccs, k) or re.match(sc2_pattern_elec, k) or re.match(sc2_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc3_keys are ones where the pattern matches any of the three above
    sc3_keys = [k for k in keys if re.match(sc3_pattern_ccs, k) or re.match(sc3_pattern_elec, k) or re.match(sc3_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc4_keys are ones where the pattern matches any of the three above
    sc4_keys = [k for k in keys if re.match(sc4_pattern_ccs, k) or re.match(sc4_pattern_elec, k) or re.match(sc4_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc5_keys are ones where the pattern matches any of the three above
    sc5_keys = [k for k in keys if re.match(sc5_pattern_ccs, k) or re.match(sc5_pattern_elec, k) or re.match(sc5_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc6_keys are ones where the pattern matches any of the three above
    sc6_keys = [k for k in keys if re.match(sc6_pattern_ccs, k) or re.match(sc6_pattern_elec, k) or re.match(sc6_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc7_keys are ones where the pattern matches any of the three above
    sc7_keys = [k for k in keys if re.match(sc7_pattern_ccs, k) or re.match(sc7_pattern_elec, k) or re.match(sc7_pattern_emissions, k) or re.match(fs_pattern, k)]
    # sc8_keys are ones where the pattern matches any of the three above
    sc8_keys = [k for k in keys if re.match(sc8_pattern_ccs, k) or re.match(sc8_pattern_elec, k) or re.match(sc8_pattern_emissions, k) or re.match(fs_pattern, k)]

    # Place the lists in a dictionary called scenario keys
    scenario_keys = {'sc1': sc1_keys, 'sc2': sc2_keys, 'sc3': sc3_keys, 'sc4': sc4_keys, 'sc5': sc5_keys, 'sc6': sc6_keys, 'sc7': sc7_keys, 'sc8': sc8_keys}

    Payback_1000_em_ccs = r"emissions_cost_ccs(?!_(ref|alt))"
    Payback_1000_em_ccs_addEnergy = r"emissions_cost_ccs_addEnergy"
    Payback_1000_ccs = r"ccs_cost_.+_(alt|ref)_(alt|ref)"

    Payback_0100_em_fs_bio = r"emissions_cost_fs_bio(?!_(ref|alt))"
    Payback_0100_fs_bio = r"fs_cost_.+_bio"

    Payback_0010_em_fs_h2 = r"emissions_cost_fs_h2(?!_(ref|alt))"
    Payback_0010_fs_h2 = r"fs_cost_.+_h2"

    Payback_1100_em_ccsfs_bio = r"emissions_cost_ccs_fs_bio(?!_(ref|alt))"
    Payback_1100_em_ccsfs_bio_addEnergy = r"emissions_cost_ccs_fs_bio_addEnergy(?!_(ref|alt))"
    Payback_1100_ccs = r"ccs_cost_.+_(alt|ref)_(alt|ref)"
    Payback_1100_fs_bio = r"fs_cost_.+_bio"

    Payback_1010_em_ccsfs_h2 = r"emissions_cost_ccs_fs_h2(?!_(ref|alt))"
    Payback_1010_em_ccsfs_h2_addEnergy = r"emissions_cost_ccs_fs_h2_addEnergy(?!_(ref|alt))"
    Payback_1010_ccs = r"ccs_cost_.+_(alt|ref)_(alt|ref)"
    Payback_1010_fs_h2 = r"fs_cost_.+_h2"

    Payback_0001_elec_cost = r"elec_cost_.+(ref|alt)_.+"
    Payback_0001_em_elec = r"emissions_cost_elec(?!_(ref|alt))"

    Payback_1x00_em_ccsfs_bio = r"emissions_cost_ccs_fs_bio(?!_(ref|alt))"
    Payback_1x00_em_fs_bio = r"emissions_cost_fs_bio"
    Payback_1x00_em_ccsfs_bio_addEnergy = r"emissions_cost_ccs_fs_bio_addEnergy(?!_(ref|alt))"
    Payback_1x00_ccs = r"ccs_cost_.+_(alt|ref)_(alt|ref)"

    Payback_10x0_em_ccsfs_h2 = r"emissions_cost_ccs_fs_h2(?!_(ref|alt))"
    Payback_10x0_em_fs_h2 = r"emissions_cost_fs_h2(?!_(ref|alt))"
    Payback_10x0_em_ccsfs_h2_addEnergy = r"emissions_cost_ccs_fs_h2_addEnergy(?!_(ref|alt))"
    Payback_10x0_ccs = r"ccs_cost_.+_(alt|ref)_(alt|ref)"

    Payback_x100_em_ccsfs_bio = r"emissions_cost_ccs_fs_bio(?!_(ref|alt))"
    Payback_x100_em_ccs = r"emissions_cost_ccs(?!_(ref|alt))"
    Payback_x100_fs_bio = r"fs_cost_.+_bio"

    Payback_x010_em_ccsfs_h2 = r"emissions_cost_ccs_fs_h2(?!_(ref|alt))"
    Payback_x010_em_ccs = r"emissions_cost_ccs"
    Payback_x010_fs_h2 = r"fs_cost_.+_h2"

    # Assemble lists of keys for all above patterns
    Payback_1000_keys = [k for k in keys if re.match(Payback_1000_em_ccs, k) or re.match(Payback_1000_em_ccs_addEnergy, k) or re.match(Payback_1000_ccs, k)]
    Payback_0100_keys = [k for k in keys if re.match(Payback_0100_em_fs_bio, k) or re.match(Payback_0100_fs_bio, k)]
    Payback_0010_keys = [k for k in keys if re.match(Payback_0010_em_fs_h2, k) or re.match(Payback_0010_fs_h2, k)]
    Payback_1100_keys = [k for k in keys if re.match(Payback_1100_em_ccsfs_bio, k) or re.match(Payback_1100_em_ccsfs_bio_addEnergy, k) or re.match(Payback_1100_ccs, k) or re.match(Payback_1100_fs_bio, k)]
    Payback_1010_keys = [k for k in keys if re.match(Payback_1010_em_ccsfs_h2, k) or re.match(Payback_1010_em_ccsfs_h2_addEnergy, k) or re.match(Payback_1010_ccs, k) or re.match(Payback_1010_fs_h2, k)]
    Payback_0001_keys = [k for k in keys if re.match(Payback_0001_elec_cost, k) or re.match(Payback_0001_em_elec, k)]
    Payback_1x00_keys = [k for k in keys if re.match(Payback_1x00_em_ccsfs_bio, k) or re.match(Payback_1x00_em_fs_bio, k) or re.match(Payback_1x00_em_ccsfs_bio_addEnergy, k) or re.match(Payback_1x00_ccs, k)]
    Payback_10x0_keys = [k for k in keys if re.match(Payback_10x0_em_ccsfs_h2, k) or re.match(Payback_10x0_em_fs_h2, k) or re.match(Payback_10x0_em_ccsfs_h2_addEnergy, k) or re.match(Payback_10x0_ccs, k)]
    Payback_x100_keys = [k for k in keys if re.match(Payback_x100_em_ccsfs_bio, k) or re.match(Payback_x100_em_ccs, k) or re.match(Payback_x100_fs_bio, k)]
    Payback_x010_keys = [k for k in keys if re.match(Payback_x010_em_ccsfs_h2, k) or re.match(Payback_x010_em_ccs, k) or re.match(Payback_x010_fs_h2, k)]

    options = {
        "P_0000",
        "P_1000",
        "P_0100",
        "P_0010",
        "P_1100",
        "P_1010",
        "P_0001",
        "P_0x00",
        "P_00x0",
        "P_x000",
        "P_1x00",
        "P_10x0",
        "P_x100",
        "P_x010"
    }

    # Place the lists in a dictionary called P_keys with the keys as options
    P_keys = {"P_1000": Payback_1000_keys, "P_0100": Payback_0100_keys,
              "P_0010": Payback_0010_keys, "P_1100": Payback_1100_keys, "P_1010": Payback_1010_keys,
              "P_0001": Payback_0001_keys, "P_1x00": Payback_1x00_keys, "P_10x0": Payback_10x0_keys,
              "P_x100": Payback_x100_keys, "P_x010": Payback_x010_keys}

    options_to_ignore = {"P_0000", "P_0x00", "P_00x0", "P_x000"}

    payback_check_dict = {}
    payback_matrix_dict = {}
    for option in options:
        # payback_matrix is an 8 x 6 matrix of zeros
        payback_matrix = np.zeros((8, 6))
        if option not in options_to_ignore:
            for timestep in range(0, p['numberOfSteps']):
                for scenario in range(0, n_scenarios):
                    # Scenario +1 because scenario 0 is the first scenario but the scenario dictionary goes from 1 to 8
                    sc = f"sc{scenario + 1}"
                    payback_period = payback_calculator(P_keys, scenario_keys, option, sc, yearly_cost_dict, timestep)
                    payback_matrix[scenario, timestep] = payback_period
            payback_check = compare_payback(pp["payback"], payback_matrix)
            payback_matrix_dict[option] = payback_matrix
            payback_check_dict[option] = payback_check
        else:
            payback_check_dict[option] = np.ones((8, 6))
            payback_matrix_dict[option] = np.zeros((8, 6))

    return payback_check_dict, payback_matrix_dict, yearly_cost_dict


def weighted_results(df):

    # Create an empty DataFrame to store cumulative results
    cumulative_results = pd.DataFrame()

    # Loop through all plants
    for plant in df["plant"].unique():
        # Create an DataFrame of size 11x7 to store the cumulative results for the current plant

        cumulative_results_plant = pd.DataFrame(np.zeros((11, 7)), columns=range(0, 7)) # 11 options, 6 time steps
        # Filter the DataFrame for the current plant
        plant_df = df[df["plant"] == plant]
        # Loop through all options
        for n, options in enumerate([0, 1, 2, 3, 4, 12, 13, 192, 193, 291, 391]):
            # Loop through all time steps
            for col in range(0, 6):
                # Calculate the sum of the product of the probabilities and the options
                cumulative_results_plant.iloc[n, col+1] = np.sum((options == plant_df[col]) * plant_df["probabilities"])
                cumulative_results_plant.iloc[n, 0] = options

                cumulative_results_plant["plant"] = plant


        # Append the results to the cumulative_results DataFrame
        cumulative_results = pd.concat([cumulative_results, cumulative_results_plant], ignore_index=True)

    return cumulative_results
# endregion

# region 4. Define functions used in precalculations.py


def fuelmix_indices(industry, fuel, uncertainty="Electricity Price", uncertainty_value="ref"):
    if industry in ["chemical", "food"]:
        base = p['FUEL_GAS']
        if fuel == "bio":
            fs = p['FUEL_BIO95']
        else:
            fs = p['FUEL_H2']

    elif industry == "cement":
        base = p['FUEL_CEMENT_BASE']
        if fuel == "bio":
            fs = p['FUEL_CEMENT_BIO']
        else:
            fs = p['FUEL_CEMENT_H2']

    elif industry == "steel":
        if uncertainty == "Electricity Price" and uncertainty_value == "alt":
            base = p["FUEL_STEEL_BASE_ALT"]
            if fuel == "bio":
                fs = p['FUEL_STEEL_DRI_NG_ALT']
            else:
                fs = p['FUEL_STEEL_DRI_H2_ALT']
        else:
            base = p['FUEL_STEEL_BASE']
            if fuel == "bio":
                fs = p['FUEL_STEEL_DRI_NG']
            else:
                fs = p['FUEL_STEEL_DRI_H2']

    return base, fs


def cumulate_cost_certain(pp, X, option):
    """
    cumulate_cost_certain used for OM, EN, ST as they are not subject to uncertainty
    cumulate_cost_uncertain used for c_emissions_XXX as future ETS costs are subject to uncertainty

    Function sums up future values until T_calc_end per year of installation. Yearly values are discounted to the year
    of installation (no inflation, this is implicit in discounting or done in ROV_master.xlsx).
    """

    X_summed = np.zeros(p['numberOfSteps'])
    inst_time = p[f't_inst_{option}'] if option in ["bio", "h2"] else p['t_CCS_inst'] if option == "ccs" else p[
        't_ELEC_inst']

    for i in range(p['numberOfSteps']):  # loop over possible installation years.
        # loop over remaining years until end of calculations (as specified by p['T_calc_end']
        for t in range(p['T_calc_end'] - (p['Ts'] + p['lengthOfSteps'] * i + inst_time)):
            # Discount values to time of investment and sum up
            X_summed[i] += X[p['lengthOfSteps'] * i + t + inst_time] / (1 + pp['r']) ** (t + inst_time)

    return X_summed


def cumulate_cost_uncertain(pp, X, option):
    """
    see .PPTX for detailed explanation

    cumulate_cost_certain used for OM, EN, ST as they are not subject to uncertainty
    cumulate_cost_uncertain used for c_emissions_XXX as future ETS costs are subject to uncertainty

    Function sums up future values until next period (until T_calc_end in case of the last year of
    installation). Yearly values are discounted to the year of installation (no inflation, this is implicit
    in discounting or done in ROV_master.xlsx).
    """

    X_summed = np.zeros([p['numberOfSteps'], p[
        'numberOfSteps']])  # first index: installation year, second index: period with possible different costs/revenues
    inst_time = p[f't_inst_{option}'] if option in ["bio", "h2"] else p['t_CCS_inst'] if option == "ccs" else p['t_ELEC_inst']

    for i in range(p['numberOfSteps']):  # loop over possible installation years.
        for per in range(p['numberOfSteps']):  # loop over all possible periods in which decisions can be taken
            if per < i:
                X_summed[i, per] = 0
            else:
                [a, b] = [inst_time, p['T_calc_end'] - p['Te']] if per == i and per == p['numberOfSteps'] - 1 \
                    else [0, p['T_calc_end'] - p['Te']] if per > i and per == p['numberOfSteps'] - 1 \
                    else [inst_time, p['lengthOfSteps']] if per == i \
                    else [0, p['lengthOfSteps']]
                for t in range(a, b):
                    # Discount values to time of investment and sum up
                    X_summed[i, per] += X[p['lengthOfSteps'] * per + t] / (1 + pp['r']) ** (
                                t + p['lengthOfSteps'] * (per - i))

    return X_summed


def get_factor_prob(probabilities, index, factor):
    """This function obtains the probability matrix for the given timestamp and
    returns a probability based on the kind of scenario jump that occurs."""
    # Alternative must stay on alternate path
    if factor == ("1", "1"):
        return 1
        # Reference --> Alternative probability as input in spreadsheet
    elif factor == ("0", "1"):
        return probabilities[index]
    # If Reference --> Reference, probability is 1-p(Reference-->Alternate)
    else:
        return 1 - probabilities[index]


def check_possibility(comparison_list):
    """Implements the possibility checker for jumping between scenarios.
    The condition is that switching from alternate scenario to reference scenario
    is not possible. Returns a True or False value."""

    # Alternative --> Reference not possible
    if ('1', '0') in comparison_list:
        return False
    return True


def create_probs_matrix(probabilities, n_uncertainties):
    """
    This function accepts the probabilities at a given time step and returns a
    matrix of probabilities values for each possible path.
    """

    dim = p['sc']
    new_mat = np.zeros((dim, dim))

    # Generates a list of scenarios where:
    # 1 = Alternate scenario, 0 = Reference Scenario
    # The scenarios are encoded in the following order:
    # 0th index --> CCS CAPEX
    # 1st index --> ETS
    # 2nd index --> ELEC/PIPELINE
    # Sample Output for 3 scenarios: ["111","110","101"....] i.e. 0-7 in binary.
    list_of_scenarios = [str(np.binary_repr(i, width=n_uncertainties)) for i in range(dim - 1, -1, -1)]

    # Loop over the columns and the rows to evaluate probability for each jump pairwise.
    for ind_from, scenario_from in enumerate(list_of_scenarios):
        for ind_to, scenario_to in enumerate(list_of_scenarios):
            # Set initial p_jump to 1 as it is updated for each pair
            p_jump = 1

            # Break down scenario_from and scenario_to in to constituent parts
            # i.e. get individual states for each uncertainty.
            scenario_from_list = [scenario_from[i] for i in range(len(scenario_from))]
            scenario_to_list = [scenario_to[i] for i in range(len(scenario_to))]

            # Create a tuple where the scenarios are compared to each other
            # e.g. if scenarios are 111 and 110, the tuples are (1,1),(1,1),(1,0)
            # ALL SCENARIO ENCODINGS ARE STRINGS!
            comparison_list = list(zip(scenario_from_list, scenario_to_list))

            # Check is scenario possible (jump from alternate to reference not permitted for any uncertainty)
            if not check_possibility(comparison_list):
                p_jump = 0

            # Depending on the index, the uncertainty changes.
            # Get the correct probability for the uncertainty and multiply it.
            for index, factor in enumerate(comparison_list):
                # print(get_factor_prob(p,index,factor))
                p_jump = p_jump * get_factor_prob(probabilities, index, factor)

            # Add the computed probability to the matrix in the right place.
            new_mat[ind_to, ind_from] = p_jump

    return new_mat


def get_cost_policy(data_sheet, idx, sensitivity_selected, sensitivity_level, scenario):
    """Computes the CO2 costs based on activated policies and conditions"""
    year = data_sheet.loc[idx, "Year"]
    # Check if the year is within the policy duration
    apply_ccfd = (ccfd == 1 and ccfd_start <= year and ccfd_start + ccfd_duration >= year)
    apply_pricefloor = (pricefloor == 1 and pricefloor_start <= year and pricefloor_start + pricefloor_duration >= year)
    if apply_ccfd:
        # Apply sensitivity and inflation
        new_val = p['CCfD_strike price'] * ((1 + p['ccfd_IR']) ** (year - ccfd_start))
        if sensitivity_selected == "CCfD":
            new_val = new_val * (1 + sensitivity_level)
    elif apply_pricefloor:
        # Apply sensitivity and inflation
        next_val = data_sheet.loc[idx, f"Cost CO2 {scenario} Calculation"]
        new_val = max(next_val, p['PriceFloor_low'] * ((1 + p['pricefloor_IR']) ** (year - pricefloor_start)))
        if sensitivity_selected == "PriceFloor":
            new_val = new_val * (1 + sensitivity_level)
    else:
        new_val = data_sheet.loc[idx, f"Cost CO2 {scenario} Calculation"]

    return new_val


def compute_emissions_values(yearly_cost_dict, p):
    """ Takes yearly Emissions values for ref and alt ETS scenarios and returns a weighted yearly emission cost."""

    yearly_cost_dict_copy = copy.deepcopy(yearly_cost_dict)

    inflation_rate = p["IR"]

    EM_pattern = r"emissions_cost.+"

    pattern = r"emissions_cost_(.*?)_(ref|alt)(?!=weighted)"

    pattern_alt = r".*?_alt$"

    emissions_cost_keys = [k for k in yearly_cost_dict_copy.keys() if re.match(EM_pattern, k)]

    key_pairs_dict = {}

    # Splits the costs into groups based on type of cost. For e.g. emissions_cost_ccs, emissions_cost_elec and so on.
    for key in emissions_cost_keys:
        match = re.search(pattern, key)
        if match == None:
            continue
        cost_type = match.group(1)
        key_pairs_dict[cost_type] = key_pairs_dict.get(cost_type, [])
        key_pairs_dict[cost_type].append(key)

    for key, value in key_pairs_dict.items():
        for cost_key in value:
            if re.match(pattern_alt, cost_key) != None:
                for idx, cost in enumerate(yearly_cost_dict_copy[cost_key]):
                    if idx // 5 + 1 <= 5:  # While the cost is before or at the last time step. (idx --> year of simulation)
                        # qa --> Probability of switching to alt path
                        qa = p[f"q2_{int(idx // 5 + 1)}"]
                        yearly_cost_dict_copy[cost_key][idx] = cost * qa
                    else:
                        # If the cost goes beyond the last time step, simply look at the last time step and take the cost and adjust for inflation.
                        yearly_cost_dict_copy[cost_key][idx] = yearly_cost_dict_copy[cost_key][idx - 1] * (
                                    1 + inflation_rate)
            else:
                for idx, cost in enumerate(yearly_cost_dict[cost_key]):
                    if idx // 5 + 1 <= 5:  # While the cost is before or at the last time step. (idx --> year of simulation)
                        # qr --> Probability of staying on reference path
                        qr = 1 - p[f"q2_{int(idx // 5 + 1)}"]
                        yearly_cost_dict_copy[cost_key][idx] = cost * qr
                    else:
                        # If the cost goes beyond the last time step, simply look at the last time step and take the cost and adjust for inflation.
                        yearly_cost_dict_copy[cost_key][idx] = yearly_cost_dict_copy[cost_key][idx - 1] * (
                                    1 + inflation_rate)

                        # Sum up the two values in the list

        key_name = f"emissions_cost_{key}_weighted"
        yearly_cost_dict[key_name] = np.add(yearly_cost_dict_copy[value[0]], yearly_cost_dict_copy[value[1]])

    return yearly_cost_dict


def payback_calculator(P_keys, scenario_keys, option, scenario, yearly_cost_dict, timestep):
    # Pattern that selects all keys which have I in them:
    I_pattern = r".+_I_?.*"
    # Pattern that selects all keys that have EM but not addEnergy
    EM_pattern = r"^(?!.*addEnergy).*emissions_cost.+"
    # Pattern to exclude emission costs with ccs and addEnergy
    EM_no_ccs_pattern = r"(?=.*emissions_cost)(?!.*ccs)(?!.*addEnergy).*"
    # Pattern to only select CCS emissions costs
    EM_only_ccs_pattern = r"(?=.*emissions_cost)(?=.*ccs)(?!.*addEnergy)(?!.*fs).*"
    # Pattern that selects keys containing addEnergy
    addEnergy_pattern = r".*addEnergy.*"
    # Pattern for keys with OM/ST/EN in them
    Other_pattern = r".+(OM|ST|EN).+"
    # Select the keys that are in both the P_keys and scenario_keys
    selected_keys = [k for k in P_keys[option] if k in scenario_keys[scenario]]
    # Select the keys with "I" in it
    I_keys = [k for k in selected_keys if re.match(I_pattern, k)]
    # Select the keys with the EM in it
    EM_keys = [k for k in selected_keys if re.match(EM_pattern, k)]
    # Select the keys with the EM but not ccs in it
    EM_no_ccs_keys = [k for k in selected_keys if re.match(EM_no_ccs_pattern, k)]
    # Select the keys with the EM but only ccs in it
    EM_only_ccs_keys = [k for k in selected_keys if re.match(EM_only_ccs_pattern, k)]
    # Select the keys with the addEnergy in it
    addEnergy_keys = [k for k in selected_keys if re.match(addEnergy_pattern, k)]
    # Select the keys with the OM/ST/EN in it
    Other_keys = [k for k in selected_keys if re.match(Other_pattern, k)]

    payback_period = 0
    investment_costs = np.zeros(6)
    # CAPEX is considered to occur in the year of decision and not split over 2 or more years
    for key in I_keys:
        investment_costs = np.add(investment_costs, yearly_cost_dict[key])
    investment_cost = investment_costs[timestep]

    yearly_costs = np.zeros(55)
    for key in Other_keys:
        # Element wise addition of the yearly costs
        yearly_costs = np.add(yearly_costs, yearly_cost_dict[key])
    # Consider only the costs after the timestep
    yearly_costs = yearly_costs[timestep * 5:]

    yearly_benefits = np.zeros(55)
    for key in EM_keys:
        yearly_benefits = np.add(yearly_benefits, yearly_cost_dict[key])

    for key in addEnergy_keys:
        yearly_benefits = np.subtract(yearly_benefits, yearly_cost_dict[key])

    if option[3] == "x" or option[4] == "x":
        # Remove keys from EM_keys that are in EM_no_ccs_keys
        EM_keys = [k for k in EM_keys if k not in EM_no_ccs_keys]
        for key in EM_no_ccs_keys:
            yearly_benefits = np.subtract(yearly_benefits, yearly_cost_dict[key])

    elif option[2] == "x":
        # Remove keys from EM_keys that are in EM_only_ccs_keys
        EM_keys = [k for k in EM_keys if k not in EM_only_ccs_keys]
        for key in EM_only_ccs_keys:
            yearly_benefits = np.subtract(yearly_benefits, yearly_cost_dict[key])

    # Consider only the costs after the timestep
    yearly_benefits = yearly_benefits[timestep * 5:]

    NPV = -investment_cost
    while NPV < 0:
        if payback_period == len(yearly_costs):
            return payback_period
        r = pp["r"]
        NPV = NPV - yearly_costs[payback_period] / ((1 + r) ** payback_period) + yearly_benefits[payback_period] / (
                    (1 + r) ** payback_period)
        payback_period += 1
    return payback_period


def compare_payback(payback, payback_matrix):
    # Compare each element of payback_matrix with the pp["payback"] values:
    payback_check = payback_matrix <= payback
    return payback_check


def create_pathways(matrix):

    # Vector of state probabilities before first transition, i.e., the model starts at RRR
    # Note: This allows to change the start conditions afterwards

    # List of transition matrices
    transition_matrices = matrix

    # Initialize the probabilities with the initial state vector
    current_probabilities = np.array([0, 0, 0, 0, 0, 0, 0, 1])

    # Initialize the pathway names
    current_pathways = [str(i + 1) for i in range(8)]

    # To store the pathway probabilities and pathway names in dictionaries after each transition
    pathway_dicts = [{current_pathways[i]: current_probabilities[i] for i in range(8)}]

    # Calculate the probabilities of all pathways
    for B in transition_matrices:
        # Create new dict for the next probabilities and pathways
        next_pathway_dict = {}

        for pathway, probability in pathway_dicts[-1].items():
            current_state = int(pathway[-1]) - 1  # Get the current state index from the last character of the pathway
            for j in range(8):
                next_pathway = pathway + str(j + 1)
                next_probability = probability * B.T[current_state, j]
                next_pathway_dict[next_pathway] = next_probability

        pathway_dicts.append(next_pathway_dict)

        # Create a version of the previous dict that does not contain zero probabilities
        pathway_dicts_nonzero = [{k: v for k, v in pathway_dict.items() if v != 0} for pathway_dict in pathway_dicts]


    return pathway_dicts, pathway_dicts_nonzero

# endregion

def create_probability_matrices(sensitivity_level, model_name):
    """This function runs over N time steps and returns a list of
    probability matrices, one for each time step."""
    multiplier = 1 + sensitivity_level
    list_probs = []
    list_probs_non_ROV = []
    list_probs_original = []
    N = p['numberOfSteps']
    for i in range(1, N):
        # Get probabilities from the sheet. Works for N time steps.
        # Sheet must be updated for each time step being considered.
        probabilities_original = [p_original[f'q1_{i}'], p_original[f'q2_{i}'], p_original[f'q3_{i}']]
        probabilities = [p[f'q1_{i}'], p[f'q2_{i}'], p[f'q3_{i}']]
        # Multiply each element of list by the multiplier
        probabilities_original = [probability * multiplier for probability in probabilities_original]
        probabilities = [probability * multiplier for probability in probabilities]
        list_probs.append(create_probs_matrix(probabilities, p['numberOfUncertainties']))
        list_probs_original.append(create_probs_matrix(probabilities_original, p['numberOfUncertainties']))
        # Create list_probs_ROV by duplicating only the diagonal of list_probs. Set all other values to zero.
        list_probs_non_ROV.append(np.diag(np.diag(list_probs[i-1])))


    if model_name != "Non-ROV":
        # For all but the "Non-ROV" model, overwrite list_probs_ROV with list_probs
        list_probs_non_ROV = list_probs

    return list_probs, list_probs_non_ROV, list_probs_original
