# FILE: input.py
# PROJECT: DECARBIN
# AUTHOR: PAUL TAUTORAT
# MODULE: MODULE TO IMPORT DATA FROM ROV_master.xlsx FOR main.py and precalculations.py

import pandas as pd

# region 1. Set user choices for the model.


def set_user_choices():
    """Sets run choices globally"""

    industry_choices = {
            '0': 'chemical',
            '1': 'cement',
            '2': 'steel',
            '3': 'food'
        }

    uncertainty_choices = {
            '0': 'Electricity Price',
            '1': 'Pipeline'
        }

    plant_type_choices = {
            '0': 'generic',
            '1': 'specific',
            '2': 'other'
        }

    sensitivity_choices = {
            '0': 'None',
            '1': 'Gas',
            '2': 'Electricity',
            '3': 'Biomass',
            '4': 'WACC',
            '5': 'CCfD',
            '6': 'Pricefloor',
            '7': 'Uncertainties'
        }
    
    sensitivity_level_choices = {
            '0': "+/- 10%",
            '1': "+/- 20%",
            '2': "- 10%, -20%, -30%, ..., -100%",
            '3': "- 50%, -100%"
        }

    pipeline_choices = {
            '0': 'Pipeline not available',
            '1': 'Pipeline available'
        }

    last_period_choices = {
            '0': '2050-2080 uncertain',
            '1': '2050-2080 certain'
        }
        
    return (industry_choices, uncertainty_choices, plant_type_choices, sensitivity_choices,
            sensitivity_level_choices, pipeline_choices, last_period_choices)

# endregion

# region 2. Read in inputs from user for model type and configuration.


def get_input(industry_choices, uncertainty_choices, plant_type_choices, sensitivity_choices,
              sensitivity_level_choices, pipeline_choices, last_period_choices):

    type_of_model = input("Do you want to run a myopic and non-ROV configuration of the model?(Y/N): ")
    run_config = input("Do you want a full run?(Y/N): ")

    def get_sensitivity_levels_selected():
        """Get the sensitivity levels selected by the user in case of a sensitivity run"""
        sensitivity_level_selected_key = input(f"Select the sensitivity level: {sensitivity_level_choices}: ")
        if sensitivity_level_selected_key == "0":
            sensitivity_levels_selected = [-0.1, 0, 0.1]
        elif sensitivity_level_selected_key == "1":
            sensitivity_levels_selected = [-0.2, 0, 0.2]
        elif sensitivity_level_selected_key == "2":
            sensitivity_levels_selected = [-0.1, -0.2, -0.3, -0.4, -0.5, -0.6, -0.7, -0.8, -0.9, -1]
        elif sensitivity_level_selected_key == "3":
            sensitivity_levels_selected = [-0.5, -1]
        else:
            print("Error. There seems to be an issue with the input. Please try again.")
            sensitivity_levels_selected = [0]
        return sensitivity_levels_selected

    # Choose the master input file and print the file name
    input_file = f"input_files/ROV_master.xlsx"
    print(f"Loading data from {input_file}")

    # Load data after taking all inputs
    data, p, df_pp, calcs = load_input_file(input_file)

    # region 3. Full Configuration
    if run_config.lower() == "y":
        # Flags the kind of run. "Full" results in a multitude of runs; "selected" results in a single run.
        run_type = "full"

        # These are needed to ensure consistency with the "selected" run.
        industry_selected = list(industry_choices.values())
        uncertainty_selected = list(uncertainty_choices.keys())
        plant_type_selected = list(plant_type_choices.keys())
        sensitivity_type = list(sensitivity_choices.values())
        sensitivity_selected = list(sensitivity_choices.keys())
        sensitivity_levels_selected = get_sensitivity_levels_selected()
        pipeline_selected = list(pipeline_choices.keys())
        last_period_selected = list(last_period_choices.keys())

    # endregion

    # region 4. Selected Configuration
    else:
        run_type = "selected"

        industry_key = input(f"Select industry {industry_choices}: ")
        industry_selected = industry_choices.get(industry_key)
        uncertainty_key = input(f"Select the third uncertainty: {uncertainty_choices}: ")
        uncertainty_selected = uncertainty_choices.get(uncertainty_key)
        plant_type_key = input(f'Choose {plant_type_choices}: ')
        plant_type_selected = plant_type_choices.get(plant_type_key)
        sensitivity_key = input(f'Enter number to choose sensitivity {sensitivity_choices}: ')
        sensitivity_selected = sensitivity_choices.get(sensitivity_key)
        if sensitivity_selected != "None":
            sensitivity_levels_selected = get_sensitivity_levels_selected()
        else:
            sensitivity_levels_selected = [0]
        pipeline_key = input(f"Select the pipeline flag: {pipeline_choices}: ")
        pipeline_selected = pipeline_choices.get(pipeline_key)
        last_period_key = input(f"Select the last period flag: {last_period_choices}: ")
        last_period_selected = last_period_choices.get(last_period_key)


        # Load plant data from pp sheet for selected industry
        df_pp = df_pp.loc[df_pp['industry'] == industry_selected]
        # Filter by plant type
        df_pp = df_pp.loc[df_pp['type'] == plant_type_selected.lower()]

        # Load data sheet
        df_data = data["data"]
        # Set year as index and filter data from Ts to T_calc_end
        df_data = df_data.set_index('Year').loc[p['Ts']:p['T_calc_end']]

    # endregion

    # region 5. Create dictionary "return_dict" to be returned by get_input()
    # Drop the last two columns which simply provide documentation.
    df_pp.iloc[:, :-2]
    df_pp = df_pp.T
    pp = df_pp.iloc[:, 0].to_dict()

    # The return dict is used to pull values in ROV_precalculations for preprocessing.
    return_dict = {
        "p": p,  # Global parameters
        "pp": pp,  # Plant parameters
        "df_pp": df_pp,  # Plant parameters dataframe
        "df_data": df_data,  # Data (time series) dataframe
        "sensitivity": sensitivity_selected,  # Sensitivity type
        "sensitivity_levels": sensitivity_levels_selected,  # Sensitivity levels selected
        "type": plant_type_selected,  # Plant type as specified on the plant sheet in the Excel (e.g. generic)
        "industry": industry_selected,  # Industry type as specified on the plant sheet in the Excel (e.g. chemical)
        "uncertainty": uncertainty_selected,  # Uncertainty type (either electricity price or pipeline)
        "run_type": run_type,  # Type of run (either full or selected)
        "type_of_model": type_of_model,  # Type of model (either ROV or non-ROV)
        "calcs": calcs,  # Fuel mix matrix from the calcs sheet in the Excel
        "pipeline_flag": pipeline_selected,  # Pipeline flag (either available or not available)
        "last_period_flag": last_period_selected  # Last period flag (either certain or uncertain)
    }
    # endregion

    return return_dict


def load_input_file(input_file):
    """Loads the input file and returns the data, global parameters, plant parameters and fuel mixes as dataframes"""

    # Load selected sheets from the input file
    data = pd.read_excel(input_file, sheet_name=["calcs", "p", "pp", "data"])

    # df_p is the dataframe with globally set parameters
    p = data['p'].set_index('NAME').to_dict()[f'VALUE']

    # df_pp is the dataframe with plant parameters
    df_pp = data['pp'].set_index('NAME')

    # Transpose to filter or remove unnecessary columns
    df_pp = df_pp.T

    # Get calcs sheet and preprocess
    calcs = data['calcs']

    # Take only the fuel mix matrix from the calcs sheet
    # Return the indices of the cell that contains the string "FUEL MIXES"
    startrow = calcs[calcs.iloc[:, 1] == "FUEL MIXES"].index.values[0]
    endrow = calcs[calcs.iloc[:, 2] == "specific energy demand"].index.values[0]
    calcs = calcs.iloc[startrow+1:endrow, :]

    # set the first row as column names
    calcs.columns = calcs.iloc[0]

    # drop the first row and first two columns
    calcs = calcs.iloc[1:, 2:]

    # set input column as index
    calcs = calcs.set_index('INPUT')

    return data, p, df_pp, calcs

# endregion
