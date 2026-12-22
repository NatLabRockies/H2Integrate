"""
Wind Electrolysis Financing
===========================

This is some text I don't have to think about, but someone else will.
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["wind", "electrolyzer", "hydrogen", "profast", "pysam"]
# sphinx_gallery_end_ignore

import openmdao.api as om

from h2integrate import EXAMPLE_DIR, H2IntegrateModel
from h2integrate.core.file_utils import temp_chdir


top_level_fpath = EXAMPLE_DIR / "getting_started"
data_path = top_level_fpath / "data/wind_electrolyzer"

# Run H2I in the data folder to ensure the output SQL file is saved to the data directory
with temp_chdir(data_path):
    h2i_model = H2IntegrateModel(data_path / "wind_plant_electrolyzer.yaml")
    h2i_model.run()

# Post-process the results, and directly print the input and output tables
h2i_model.post_process()

# %%

# Specify the filepath to the sql file, the folder and filename are in the driver_config
sql_fpath = data_path / "wind_electrolyzer/cases.sql"

# load the cases
cr = om.CaseReader(sql_fpath)

cases = list(cr.get_cases())

# theres only 1 case since we didnt run an optimization or design of experiments
case = cases[0]

# access values from a case similar to how we can access values from h2i_model.model
lcoh_custom = case.get_val("finance_subgroup_hydrogen.LCOH_produced_custom_model", units="USD/kg")
lcoh_profast = case.get_val("finance_subgroup_hydrogen.LCOH_produced_profast_model", units="USD/kg")
lcoe_profast = case.get_val("finance_subgroup_electricity_profast.LCOE", units="USD/MW/h")
lcoe_custom = case.get_val("finance_subgroup_electricity_custom.LCOE", units="USD/MW/h")

print(
    f"LCOH (USD/kg): is {lcoh_custom[0]:.2f} with custom model and "
    f"{lcoh_profast[0]:.2f} with ProFAST model"
)
print(
    f"LCOE (USD/MWh): is {lcoe_custom[0]:.2f} with custom model and "
    f"{lcoe_profast[0]:.2f} with ProFAST model"
)
