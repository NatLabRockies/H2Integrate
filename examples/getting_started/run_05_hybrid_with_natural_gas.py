"""
Hybrid Electricity Plant
=================

Simulate a renewable system with natural gas to meet unmet demand
"""
# sphinx_gallery_start_ignore
# sphinx_gallery_tags = ["tech: wind", "resource: nlr api", "tech: pv", "software: PySAM", "tech: natural_gas", "tech: feedstock", "tech: transport", "finance: ProFastLCO", "software: ProFAST"]  # noqa: E501
# sphinx_gallery_end_ignore

import openmdao.api as om

from h2integrate import (
    EXAMPLE_DIR,
    H2IntegrateModel,
    load_tech_yaml,
    load_plant_yaml,
    load_driver_yaml,
)


ex_folder = EXAMPLE_DIR / "getting_started" / "05_demand_and_feedstock"

driver_config = load_driver_yaml(ex_folder / "driver_config.yaml")
tech_config = load_tech_yaml(ex_folder / "tech_config.yaml")
plant_config = load_plant_yaml(ex_folder / "plant_config.yaml")

driver_config["general"]["folder_output"] = ex_folder / "outputs_05"

h2i_config = {
    "driver_config": driver_config,
    "technology_config": tech_config,
    "plant_config": plant_config,
}

h2i = H2IntegrateModel(h2i_config)
h2i.setup()
h2i.run()


# %%

# Specify the filepath to the sql file, the folder and filename are in the driver_config
sql_fpath = driver_config["general"]["folder_output"] / driver_config["recorder"]["file"]

# load the cases
cr = om.CaseReader(sql_fpath)

cases = list(cr.get_cases())

# theres only 1 case since we didnt run an optimization or design of experiments
case = cases[0]

# access all inputs and outptus using ``case.get_val()`` (similar to ``h2i.prob.get_val()``)
case.get_val("finance_subgroup_demand.LCOE", units="USD/(MW*h)")
case.get_val("finance_subgroup_demand.LCOE_breakdown")
case.get_val("electrical_load_demand.capacity_factor", units="unitless")
