# cementROV

Repository for publication:
Tautorat, P., Sultani, D., Ljubic, N. et al. Decarbonizing the EU cement industry under technology and policy uncertainty. Nat Commun (2026). https://doi.org/10.1038/s41467-026-76611-3

Python implementation of ROV model used to simulate investment decisions in the European cement industry.



This open-source Python tool is designed to process and analyze techno-economic data from ROV\_master.xlsx. The workflow is automated—run main.py and it will guide you through he program. The NZ2050 results presented in the initial Submission are based on the following initial inputs:



Do you want to run a myopic and non-ROV configuration of the model?(Y/N): n

Do you want a full run?(Y/N): n

Select industry {'0': 'chemical', '1': 'cement', '2': 'steel', '3': 'food'}: 1

Select the third uncertainty: {'0': 'Electricity Price', '1': 'Pipeline'}: 1

Choose {'0': 'generic', '1': 'specific', '2': 'other'}: 1

Enter number to choose sensitivity {'0': 'None', '1': 'Gas', '2': 'Electricity', '3': 'Biomass', '4': 'WACC', '5': 'CCfD', '6': 'Pricefloor', '7': 'Uncertainties'}: 0

Select the pipeline flag: {'0': 'Pipeline not available', '1': 'Pipeline available'}: 0

Select the last period flag: {'0': '2050-2080 uncertain', '1': '2050-2080 certain'}: 0



Requirements:

Python 3.10

matplotlib==3.7.1

matplotlib\_label\_lines==0.7.0

numpy==1.24.3

pandas==1.5.3

pyperclip==1.8.2

seaborn==0.13.2

